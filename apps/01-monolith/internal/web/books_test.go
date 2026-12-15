package web_test

import (
	"net/http"
	"net/url"
	"strings"
	"testing"
)

/*
HTTP 経由の蔵書 CRUD、読取専用利用者の拒否、貸出履歴の保持を検証する。

拒否された操作の後は DB の件数・内容も確認し、画面上の制御だけでなく副作用がないことを確かめる。

app_test.go と同じ一時 DB / browser helper を使い、form → handler → library → store の経路を通す。
蔵書情報の共有と貸出情報の本人限定を混同しないよう、別の利用者からの結果も読む。
*/

// bookForm はCSRF tokenと蔵書変更項目を持つform fixtureを返す。
func bookForm(token string) url.Values {
	return url.Values{"csrf": {token}, "title": {"追加した本"}, "author": {"架空 著者"}, "confirm": {"yes"}}
}

// TestBookCRUDThroughHTTP は蔵書作成・読取・更新・削除を実HTTP handler経由で検証する。
func TestBookCRUDThroughHTTP(t *testing.T) {
	handler, _ := newApp(t, 300)
	member := browser{handler: handler}
	member.choose(t, "alice")
	created := member.request(t, http.MethodPost, "/books", bookForm(member.token))
	if created.Code != http.StatusSeeOther {
		t.Fatalf("create: %d %s", created.Code, created.Body.String())
	}
	path := created.Header().Get("Location")
	detail := member.request(t, http.MethodGet, path, nil)
	if detail.Code != 200 || !strings.Contains(detail.Body.String(), "追加した本") {
		t.Fatalf("created detail: %d %s", detail.Code, detail.Body.String())
	}
	member.choose(t, "bob")
	form := bookForm(member.token)
	form.Set("title", "書名を変更")
	updated := member.request(t, http.MethodPost, path, form)
	if updated.Code != http.StatusSeeOther {
		t.Fatalf("update: %d %s", updated.Code, updated.Body.String())
	}
	detail = member.request(t, http.MethodGet, path, nil)
	if !strings.Contains(detail.Body.String(), "書名を変更") {
		t.Fatal("updated title missing")
	}
	deleted := member.request(t, http.MethodPost, path+"/delete", bookForm(member.token))
	if deleted.Code != http.StatusSeeOther || deleted.Header().Get("Location") != "/" {
		t.Fatalf("delete: %d %s", deleted.Code, deleted.Body.String())
	}
	if response := member.request(t, http.MethodGet, path, nil); response.Code != 404 {
		t.Fatalf("deleted detail: %d", response.Code)
	}
}

// TestBookReadIsPublicButWritesRequireMember は未認証・read-only利用者の変更拒否とDB不変性を確認する。
func TestBookReadIsPublicButWritesRequireMember(t *testing.T) {
	handler, db := newApp(t, 300)
	for _, fixture := range []string{"", "viewer"} {
		b := browser{handler: handler}
		b.request(t, http.MethodGet, "/", nil)
		want := 401
		if fixture != "" {
			b.choose(t, fixture)
			want = 403
		}
		assertReadOnlyBookAccess(t, &b, want)
	}
	books, active, err := db.Counts(t.Context())
	if err != nil || books != 3 || active != 0 {
		t.Fatalf("denied mutations changed DB: %d %d %v", books, active, err)
	}
	booksList, err := db.Books(t.Context(), "")
	if err != nil || booksList[0].Title != "小さな図書館の設計" {
		t.Fatalf("denied update changed title: %#v %v", booksList, err)
	}
}

// assertReadOnlyBookAccess は読取画面を許可し、全蔵書変更routeを拒否することを確かめる。
func assertReadOnlyBookAccess(t *testing.T, b *browser, want int) {
	t.Helper()
	response := b.request(t, http.MethodGet, "/books/1", nil)
	if response.Code != 200 || strings.Contains(response.Body.String(), `action="/books/1/delete"`) {
		t.Fatalf("read-only detail: %d %s", response.Code, response.Body.String())
	}
	for _, path := range []string{"/books", "/books/1", "/books/1/delete"} {
		form := bookForm(b.token)
		form.Set("CanManageBooks", "true")
		form.Set("member_id", "alice")
		response := b.request(t, http.MethodPost, path, form)
		if response.Code != want {
			t.Errorf("read-only %s: %d; want %d", path, response.Code, want)
		}
	}
}

// TestBookCRUDRefusesCSRFInvalidInputAndMissingBooks はCRUD境界のCSRF・入力・ID拒否を検証する。
func TestBookCRUDRefusesCSRFInvalidInputAndMissingBooks(t *testing.T) {
	handler, _ := newApp(t, 300)
	b := browser{handler: handler}
	b.choose(t, "alice")
	for _, tc := range []struct {
		path, field, value string
		status             int
	}{
		{"/books", "csrf", "wrong", 403},
		{"/books/1", "csrf", "wrong", 403},
		{"/books/1/delete", "csrf", "wrong", 403},
		{"/books", "title", " ", 400},
		{"/books/1", "author", strings.Repeat("著", 101), 400},
		{"/books/1/delete", "confirm", "", 400},
		{"/books/invalid", "title", "本", 400},
		{"/books/999", "title", "本", 404},
		{"/books/999/delete", "confirm", "yes", 404},
	} {
		form := bookForm(b.token)
		form.Set(tc.field, tc.value)
		response := b.request(t, http.MethodPost, tc.path, form)
		if response.Code != tc.status {
			t.Errorf("%s %s: %d; want %d", tc.path, tc.field, response.Code, tc.status)
		}
	}
}

// TestBookDeletionPreservesLoanHistoryThroughHTTP は貸出中・返却済み履歴がHTTP削除でも残ることを確認する。
func TestBookDeletionPreservesLoanHistoryThroughHTTP(t *testing.T) {
	handler, _ := newApp(t, 300)
	b := browser{handler: handler}
	b.choose(t, "alice")
	borrowed := b.request(t, http.MethodPost, "/books/1/borrow", url.Values{"csrf": {b.token}})
	if borrowed.Code != http.StatusSeeOther {
		t.Fatalf("borrow setup: %d", borrowed.Code)
	}
	loanPath := borrowed.Header().Get("Location")
	for _, state := range []string{"active", "returned"} {
		if state == "returned" {
			b.request(t, http.MethodPost, loanPath+"/return", url.Values{"csrf": {b.token}})
		}
		deleted := b.request(t, http.MethodPost, "/books/1/delete", bookForm(b.token))
		if deleted.Code != 409 || !strings.Contains(deleted.Body.String(), "貸出履歴") {
			t.Fatalf("delete %s history: %d %s", state, deleted.Code, deleted.Body.String())
		}
		if detail := b.request(t, http.MethodGet, loanPath, nil); detail.Code != 200 {
			t.Fatalf("lost %s loan: %d", state, detail.Code)
		}
	}
}

// TestBookReadInvalidIDMissingAndGetCannotDelete はID不正とGETによる削除を拒否しDB不変性を確認する。
func TestBookReadInvalidIDMissingAndGetCannotDelete(t *testing.T) {
	handler, db := newApp(t, 300)
	b := browser{handler: handler}
	b.choose(t, "alice")
	for path, want := range map[string]int{"/books/no": 400, "/books/0": 400, "/books/999": 404, "/books/1/delete": 405} {
		if response := b.request(t, http.MethodGet, path, nil); response.Code != want {
			t.Errorf("%s: %d; want %d", path, response.Code, want)
		}
	}
	books, _, err := db.Counts(t.Context())
	if err != nil || books != 3 {
		t.Fatalf("GET changed books: %d %v", books, err)
	}
}
