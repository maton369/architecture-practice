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

// browser はHTTP test clientのcookieとCSRF tokenを次のrequestへ引き継ぐ。
type browser struct {
	cookie  *http.Cookie
	token   string
	handler http.Handler
}

// newApp は一時DBを使うHTTP handlerを構築し、test終了時にDBを閉じる。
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

// request はcookieとformを付けてHTTP handlerを呼び、応答cookieとCSRF tokenを記録する。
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

// choose はfixture会員を選択し、rotation後のsessionとCSRF tokenを保持する。
func (b *browser) choose(t *testing.T, member string) {
	t.Helper()
	b.request(t, http.MethodGet, "/", nil)
	response := b.request(t, http.MethodPost, "/session", url.Values{"csrf": {b.token}, "member": {member}})
	if response.Code != http.StatusSeeOther {
		t.Fatalf("choose fixture: %d %s", response.Code, response.Body.String())
	}
	b.request(t, http.MethodGet, "/", nil)
}

// TestBorrowReadReturnThroughHTTP は利用者本人の貸出導線と他会員への情報秘匿を確認する。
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

// TestAnonymousViewerCSRFAndInputRefusals は未認証・読取専用・不正要求のHTTP拒否を確認する。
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

// TestHostOriginAndRateLimit はloopback境界、cross-origin拒否、request上限を確認する。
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

// TestDatabaseFailureDoesNotExposeDetails はDB障害時に内部情報を隠し、CSPを維持することを確認する。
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

// TestFixtureSwitchInvalidatesTheOldCSRFToken は会員切替後に旧session tokenが使えないことを確認する。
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
