// Package web adapts the three HTML screens to the library use cases.
package web

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/subtle"
	"embed"
	"errors"
	"html/template"
	"log/slog"
	"net"
	"net/http"
	"regexp"
	"time"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

//go:embed assets/*
var assets embed.FS

type Options struct {
	Logger    *slog.Logger
	RateLimit int
}
type app struct {
	service   *library.Service
	database  *store.Store
	logger    *slog.Logger
	templates *template.Template
	sessions  sessions
	limiter   limiter
	mux       *http.ServeMux
}

type sessionContextKey struct{}
type view struct {
	CSRF           string
	ActorID        string
	ActorLabel     string
	CanBorrow      bool
	CanManageBooks bool
	Books          []store.Book
	Book           store.Book
	Loan           store.Loan
}

// New keeps the transport boundary in one place; security checks also cover
// unknown routes. Fixture identity selection is intentionally local-only.
func New(service *library.Service, database *store.Store, options Options) http.Handler {
	if options.Logger == nil {
		options.Logger = slog.Default()
	}
	if options.RateLimit <= 0 {
		options.RateLimit = 300
	}
	templates := template.Must(template.New("pages").Funcs(template.FuncMap{"jst": formatJST}).ParseFS(assets, "assets/*.html"))
	server := &app{service: service, database: database, logger: options.Logger, templates: templates,
		sessions: sessions{entries: make(map[string]session)}, limiter: limiter{maximum: options.RateLimit}, mux: http.NewServeMux()}
	server.mux.HandleFunc("GET /{$}", server.catalogue)
	server.mux.HandleFunc("POST /session", server.chooseMember)
	server.mux.HandleFunc("GET /books/{id}", server.bookDetail)
	server.mux.HandleFunc("POST /books", server.createBook)
	server.mux.HandleFunc("POST /books/{id}", server.updateBook)
	server.mux.HandleFunc("POST /books/{id}/delete", server.deleteBook)
	server.mux.HandleFunc("POST /books/{id}/borrow", server.borrow)
	server.mux.HandleFunc("GET /loans/{id}", server.detail)
	server.mux.HandleFunc("POST /loans/{id}/return", server.returnBook)
	return http.NewCrossOriginProtection().Handler(server)
}

func (a *app) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	setSecurityHeaders(w)
	if !isLoopbackHost(r.Host) {
		http.Error(w, "この教材はlocalhostから利用してください。", http.StatusForbidden)
		return
	}
	if r.Method == http.MethodGet {
		switch r.URL.Path {
		case "/healthz":
			a.serveHealth(w, r)
			return
		case "/style.css":
			a.serveStylesheet(w, r)
			return
		}
	}
	if !a.limiter.allow() {
		w.Header().Set("Retry-After", "60")
		http.Error(w, "少し待ってから操作してください。", http.StatusTooManyRequests)
		return
	}
	entry, ok := a.sessions.sessionFor(w, r)
	if !ok {
		http.Error(w, "セッションが上限です。しばらく待ってください。", http.StatusServiceUnavailable)
		return
	}
	if r.Method == http.MethodPost && !a.validateForm(w, r, entry) {
		return
	}
	a.mux.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), sessionContextKey{}, entry)))
}

func setSecurityHeaders(w http.ResponseWriter) {
	w.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("X-Request-ID", rand.Text())
}

func isLoopbackHost(host string) bool {
	if hostname, _, err := net.SplitHostPort(host); err == nil {
		host = hostname
	}
	return host == "localhost" || host == "127.0.0.1" || host == "[::1]" || host == "::1"
}

func (a *app) serveHealth(w http.ResponseWriter, r *http.Request) {
	if err := a.database.Ping(r.Context()); err != nil {
		http.Error(w, "unhealthy", http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

func (a *app) serveStylesheet(w http.ResponseWriter, r *http.Request) {
	content, err := assets.ReadFile("assets/style.css")
	if err != nil {
		a.fail(w, r, err)
		return
	}
	w.Header().Set("Content-Type", "text/css; charset=utf-8")
	if _, err := w.Write(content); err != nil {
		a.logger.Error("write stylesheet failed", "error", err)
	}
}

func (a *app) validateForm(w http.ResponseWriter, r *http.Request, entry session) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 8192)
	if err := r.ParseForm(); err != nil {
		if _, ok := errors.AsType[*http.MaxBytesError](err); ok {
			http.Error(w, "入力が大きすぎます。", http.StatusRequestEntityTooLarge)
		} else {
			http.Error(w, "入力を確認してください。", http.StatusBadRequest)
		}
		return false
	}
	if subtle.ConstantTimeCompare([]byte(r.PostForm.Get("csrf")), []byte(entry.CSRF)) != 1 {
		http.Error(w, "フォームの有効性を確認できません。画面を再読込してください。", http.StatusForbidden)
		return false
	}
	return true
}

func requestSession(r *http.Request) session { return r.Context().Value(sessionContextKey{}).(session) }
func pageView(entry session) view {
	label := "利用者を選択してください"
	switch entry.Actor.MemberID {
	case "alice":
		label = "利用者A"
	case "bob":
		label = "利用者B"
	case "viewer":
		label = "見学者（読取のみ）"
	}
	return view{CSRF: entry.CSRF, ActorID: entry.Actor.MemberID, ActorLabel: label,
		CanBorrow: entry.Actor.CanBorrow, CanManageBooks: entry.Actor.CanManageBooks}
}

func (a *app) catalogue(w http.ResponseWriter, r *http.Request) {
	entry := requestSession(r)
	books, err := a.service.Books(r.Context(), entry.Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	page := pageView(entry)
	page.Books = books
	a.render(w, r, "catalogue", page)
}

func (a *app) chooseMember(w http.ResponseWriter, r *http.Request) {
	id := r.PostForm.Get("member")
	if id != "alice" && id != "bob" && id != "viewer" {
		http.Error(w, "合成利用者を選んでください。", 400)
		return
	}
	actor := library.Actor{MemberID: id, CanBorrow: id != "viewer", CanManageBooks: id != "viewer"}
	if !a.sessions.selectActor(w, requestSession(r), actor) {
		http.Error(w, "利用者が切り替わりました。画面を再読込してください。", http.StatusConflict)
		return
	}
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func (a *app) borrow(w http.ResponseWriter, r *http.Request) {
	id, err := bookID(r)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	loan, err := a.service.BorrowBook(r.Context(), id, requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/loans/"+loan.ID, http.StatusSeeOther)
}

var loanIDPattern = regexp.MustCompile(`^[A-Z2-7]{1,64}$`)

func validLoanID(id string) bool { return loanIDPattern.MatchString(id) }

func (a *app) detail(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !validLoanID(id) {
		a.fail(w, r, library.ErrInvalid)
		return
	}
	entry := requestSession(r)
	loan, err := a.service.Loan(r.Context(), id, entry.Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	page := pageView(entry)
	page.Loan = loan
	a.render(w, r, "detail", page)
}

func (a *app) returnBook(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !validLoanID(id) {
		a.fail(w, r, library.ErrInvalid)
		return
	}
	loan, err := a.service.ReturnBook(r.Context(), id, requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/loans/"+loan.ID, http.StatusSeeOther)
}

func (a *app) render(w http.ResponseWriter, r *http.Request, name string, page view) {
	var buffer bytes.Buffer
	if err := a.templates.ExecuteTemplate(&buffer, name, page); err != nil {
		a.fail(w, r, err)
		return
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	if _, err := w.Write(buffer.Bytes()); err != nil {
		a.logger.Error("write page failed", "error", err)
	}
}

func (a *app) fail(w http.ResponseWriter, r *http.Request, err error) {
	status := 500
	message := "処理に失敗しました。ログを確認してください。"
	switch {
	case errors.Is(err, library.ErrUnauthenticated):
		status = 401
		message = "利用者を選択してください。"
	case errors.Is(err, library.ErrForbidden):
		status = 403
		message = "この操作を行う権限がありません。"
	case errors.Is(err, library.ErrInvalid):
		status = 400
		message = "入力を確認してください。"
	case errors.Is(err, library.ErrNotFound):
		status = 404
		message = "対象が見つかりません。"
	case errors.Is(err, library.ErrUnavailable):
		status = 409
		message = "この本は貸出中です。一覧を再読込してください。"
	case errors.Is(err, library.ErrBookReferenced):
		status = 409
		message = "貸出履歴がある蔵書は削除できません。返却済みの履歴も保持します。"
	}
	if status == 500 {
		a.logger.Error("request failed", "request_id", w.Header().Get("X-Request-ID"), "error", err)
	}
	http.Error(w, message, status)
}

func formatJST(value string) string {
	if value == "" {
		return "—"
	}
	parsed, err := time.Parse(time.RFC3339Nano, value)
	if err != nil {
		return "日時を確認できません"
	}
	return parsed.In(time.FixedZone("JST", 9*60*60)).Format("2006/01/02 15:04:05 JST")
}
