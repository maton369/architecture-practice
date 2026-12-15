package web_test

import (
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"net/url"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
	"architecture-practice/01-monolith/internal/web"
)

/*
HTTP 境界の主要な貸出導線、拒否応答、入力上限、host/origin 制限を検証する。

各テストは一時 DB と in-process handler を使い、Compose の学習データを変更しない。

newApp が web・library・store を組み立て、browser helper が Cookie と form の CSRF を引き継ぐ。
応答 status だけでなく保存状態と拒否後の情報露出を確認する。実 browser の描画を確認する試験ではない。
*/

// browser はHTTP testでcookieと画面から得たCSRF tokenを再利用するclientである。
type browser struct {
	cookie  *http.Cookie
	token   string
	handler http.Handler
}

// newApp は一時DBを使うHTTP handlerを構築し、DBをtest終了時に閉じる。
func newApp(t *testing.T, limit int) (http.Handler, *store.Store) {
	t.Helper()
	db, err := store.Open(t.Context(), filepath.Join(t.TempDir(), "library.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := db.Close(); err != nil {
			t.Error(err)
		}
	})
	return web.New(library.New(db), db, web.Options{RateLimit: limit, Logger: slog.New(slog.NewTextHandler(io.Discard, nil))}), db
}

// request はCSRF付きformを送信し、応答cookieとtokenをclient状態へ反映する。
func (b *browser) request(t *testing.T, method, path string, form url.Values) *httptest.ResponseRecorder {
	t.Helper()
	body := ""
	if form != nil {
		body = form.Encode()
	}
	req := httptest.NewRequestWithContext(t.Context(), method, "http://localhost"+path, strings.NewReader(body))
	if form != nil {
		req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	}
	if b.cookie != nil {
		req.AddCookie(b.cookie)
	}
	response := httptest.NewRecorder()
	b.handler.ServeHTTP(response, req)
	for _, cookie := range response.Result().Cookies() {
		b.cookie = cookie
	}
	pattern := regexp.MustCompile(`name="csrf"\s+value="([^"]+)"`)
	if match := pattern.FindStringSubmatch(response.Body.String()); len(match) == 2 {
		b.token = match[1]
	}
	return response
}

// choose は画面formから合成利用者を切り替えて新sessionを読み直す。
func (b *browser) choose(t *testing.T, member string) {
	t.Helper()
	b.request(t, http.MethodGet, "/", nil)
	response := b.request(t, http.MethodPost, "/session", url.Values{"csrf": {b.token}, "member": {member}})
	if response.Code != http.StatusSeeOther {
		t.Fatalf("choose fixture: %d %s", response.Code, response.Body.String())
	}
	b.request(t, http.MethodGet, "/", nil)
}

// TestBorrowReadReturnThroughHTTP は所有者境界を含む貸出・参照・返却導線を検証する。
func TestBorrowReadReturnThroughHTTP(t *testing.T) {
	handler, _ := newApp(t, 300)
	alice := browser{handler: handler}
	alice.choose(t, "alice")
	response := alice.request(t, http.MethodPost, "/books/1/borrow", url.Values{"csrf": {alice.token}, "member_id": {"bob"}})
	if response.Code != http.StatusSeeOther {
		t.Fatalf("borrow: %d %s", response.Code, response.Body.String())
	}
	path := response.Header().Get("Location")
	detail := alice.request(t, http.MethodGet, path, nil)
	if detail.Code != 200 || !strings.Contains(detail.Body.String(), "小さな図書館の設計") {
		t.Fatalf("detail: %d %s", detail.Code, detail.Body.String())
	}
	bob := browser{handler: handler}
	bob.choose(t, "bob")
	for _, method := range []string{http.MethodGet, http.MethodPost} {
		target := path
		var form url.Values
		if method == http.MethodPost {
			target += "/return"
			form = url.Values{"csrf": {bob.token}}
		}
		denied := bob.request(t, method, target, form)
		if denied.Code != 404 || strings.Contains(denied.Body.String(), "小さな図書館") {
			t.Fatalf("other member %s: %d %s", method, denied.Code, denied.Body.String())
		}
	}
	returned := alice.request(t, http.MethodPost, path+"/return", url.Values{"csrf": {alice.token}})
	if returned.Code != http.StatusSeeOther {
		t.Fatalf("return: %d", returned.Code)
	}
	detail = alice.request(t, http.MethodGet, path, nil)
	if !strings.Contains(detail.Body.String(), "返却済み") {
		t.Fatal("returned state missing")
	}
}

// TestAnonymousViewerCSRFAndInputRefusals は匿名・read-only・不正formをHTTP境界で拒否する。
func TestAnonymousViewerCSRFAndInputRefusals(t *testing.T) {
	handler, _ := newApp(t, 300)
	anonymous := browser{handler: handler}
	anonymous.request(t, http.MethodGet, "/", nil)
	response := anonymous.request(t, http.MethodPost, "/books/1/borrow", url.Values{"csrf": {anonymous.token}})
	if response.Code != 401 {
		t.Fatalf("anonymous status: %d", response.Code)
	}
	viewer := browser{handler: handler}
	viewer.choose(t, "viewer")
	response = viewer.request(t, http.MethodPost, "/books/1/borrow", url.Values{"csrf": {viewer.token}})
	if response.Code != 403 {
		t.Fatalf("viewer status: %d", response.Code)
	}
	alice := browser{handler: handler}
	alice.choose(t, "alice")
	for _, tc := range []struct {
		path   string
		form   url.Values
		status int
	}{
		{"/books/1/borrow", url.Values{"csrf": {"wrong"}}, 403},
		{"/books/invalid/borrow", url.Values{"csrf": {alice.token}}, 400},
		{"/books/999/borrow", url.Values{"csrf": {alice.token}}, 404},
		{"/books/1/borrow", url.Values{"csrf": {alice.token}, "unused": {strings.Repeat("x", 9000)}}, 413},
	} {
		response = alice.request(t, http.MethodPost, tc.path, tc.form)
		if response.Code != tc.status {
			t.Errorf("%s: got %d; want %d", tc.path, response.Code, tc.status)
		}
	}
}

// TestHostOriginAndRateLimit はloopback外host、cross-origin POST、過剰requestを拒否する。
func TestHostOriginAndRateLimit(t *testing.T) {
	handler, _ := newApp(t, 2)
	for _, tc := range []struct{ host, origin string }{{"evil.example", ""}, {"localhost", "https://evil.example"}} {
		request := httptest.NewRequestWithContext(t.Context(), http.MethodPost, "http://"+tc.host+"/session", nil)
		request.Header.Set("Origin", tc.origin)
		response := httptest.NewRecorder()
		handler.ServeHTTP(response, request)
		if response.Code != 403 {
			t.Errorf("host=%s origin=%s: %d", tc.host, tc.origin, response.Code)
		}
	}
	b := browser{handler: handler}
	b.request(t, http.MethodGet, "/", nil)
	b.request(t, http.MethodGet, "/", nil)
	if response := b.request(t, http.MethodGet, "/", nil); response.Code != 429 {
		t.Fatalf("rate status: %d", response.Code)
	}
}

// TestDatabaseFailureDoesNotExposeDetails はDB障害時に内部errorをHTTP bodyへ漏らさない。
func TestDatabaseFailureDoesNotExposeDetails(t *testing.T) {
	handler, db := newApp(t, 300)
	if err := db.Close(); err != nil {
		t.Fatal(err)
	}
	b := browser{handler: handler}
	response := b.request(t, http.MethodGet, "/", nil)
	if response.Code != 500 || strings.Contains(response.Body.String(), "sql:") {
		t.Fatalf("internal failure: %d %s", response.Code, response.Body.String())
	}
	if response.Header().Get("Content-Security-Policy") == "" {
		t.Fatal("CSP missing")
	}
}

// TestFixtureSwitchInvalidatesTheOldCSRFToken は利用者切替前のtokenが再利用できないことを確認する。
func TestFixtureSwitchInvalidatesTheOldCSRFToken(t *testing.T) {
	handler, _ := newApp(t, 300)
	b := browser{handler: handler}
	b.choose(t, "alice")
	previousToken := b.token
	b.choose(t, "bob")
	response := b.request(t, http.MethodPost, "/books/1/borrow", url.Values{"csrf": {previousToken}})
	if response.Code != 403 {
		t.Fatalf("old session CSRF accepted: %d", response.Code)
	}
}
