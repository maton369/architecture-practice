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

/*
このファイルは図書館の HTTP 境界を組み立て、ブラウザーの操作を library のユースケースへつなぐ。

cmd/library が New へ service と database を渡し、作られた handler を HTTP server に渡す。
通常の業務は library へ委ね、database を直接使うのは /healthz の応答確認だけとする。

外側の CrossOriginProtection と、この handler の Host・rate limit・session・CSRF 検査を経て route に進む。
ルート固有の蔵書 CRUD は books.go、session の保存と切替は session.go、表示は埋込み template が担当する。

応答は HTML / CSS と安全な error message に限定する。画面の組立て失敗は本文を書き始める前に検出し、
内部の失敗はログへ残す。合成利用者の切替は localhost 教材用で、本番のログイン処理ではない。
*/

//go:embed assets/*
var assets embed.FS

// Options は HTTP アプリのログ出力先とリクエスト上限を指定する。
type Options struct {
	Logger    *slog.Logger
	RateLimit int
}

// app はHTTP route、service、database、共通middlewareの依存を保持する。
type app struct {
	service   *library.Service
	database  *store.Store
	logger    *slog.Logger
	templates *template.Template
	sessions  sessions
	limiter   limiter
	mux       *http.ServeMux
}

// sessionContextKey はrequest内の認証済みsession値を他のcontext keyと区別する。
type sessionContextKey struct{}

// view はtemplateへ渡す画面表示専用の値をまとめる。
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

// New はルートと共通の HTTP 保護をまとめた handler を作成する。
//
// 未知のルートにも loopback・rate limit・セッション・CSRF の検査を適用する。
// 合成利用者の選択機能はこのローカル教材内だけで使う。
func New(service *library.Service, database *store.Store, options Options) http.Handler {
	if options.Logger == nil {
		options.Logger = slog.Default()
	}
	if options.RateLimit <= 0 {
		// 1 分 300 件は教材全体の連打を抑える暫定値。利用者別の保証や本番容量の測定値ではない。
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

// ServeHTTP は loopback、rate limit、session、CSRF を route 処理より先に適用する。
//
// health と CSS は session 枠を消費しない。POST を拒否した時点では handler と業務保存を呼ばない。
// context へ入れる session はこの要求の値で、グローバルな「現在の利用者」は作らない。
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

// setSecurityHeaders は拒否応答も含めた browser 向けの安全 header を設定する。
//
// script と外部資源・frame 埋込みを制限し、保存情報や URL の漏れを減らす。
// HTML escape やサーバー認可の代わりにはせず、request ID は server 生成値だけを使う。
func setSecurityHeaders(w http.ResponseWriter) {
	w.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("X-Request-ID", rand.Text())
}

// isLoopbackHost はHost headerがlocalhostまたはloopback addressか判定する。
func isLoopbackHost(host string) bool {
	if hostname, _, err := net.SplitHostPort(host); err == nil {
		host = hostname
	}
	return host == "localhost" || host == "127.0.0.1" || host == "[::1]" || host == "::1"
}

// serveHealth はdatabase接続の検査結果をhealth endpointのstatusへ変換する。
func (a *app) serveHealth(w http.ResponseWriter, r *http.Request) {
	if err := a.database.Ping(r.Context()); err != nil {
		http.Error(w, "unhealthy", http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

// serveStylesheet はbinaryへ埋め込んだCSSを返し、失敗をserver logへ記録する。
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

// validateForm はrequest body上限とsession固有CSRF tokenをroute前に検証する。
func (a *app) validateForm(w http.ResponseWriter, r *http.Request, entry session) bool {
	// ルートへ渡す前に本文サイズと CSRF token を検査し、不正要求を副作用の前に止める。
	// 8 KiB は短い蔵書 form に収めるための暫定上限。CSRF はこの session の token と照合する。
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

// requestSession は middleware が request context に設定したセッションを取得する。
func requestSession(r *http.Request) session { return r.Context().Value(sessionContextKey{}).(session) }

// pageView はセッションの利用者を画面表示用の値へ変換する。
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

// catalogue は現在の利用者に紐づく貸出状態を含めて蔵書一覧を表示する。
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

// chooseMember は許可済みの合成利用者だけを選択し、sessionをrotationする。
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

// borrow はpathの蔵書IDとserver-side actorを使って貸出処理を実行する。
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

// validLoanID は許可する貸出ID文字集合と長さを満たすか確認する。
func validLoanID(id string) bool { return loanIDPattern.MatchString(id) }

// detail は利用者本人の貸出だけを取得して詳細画面を描画する。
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

// returnBook は利用者本人の貸出を返却し、二重送信可能な詳細URLへredirectする。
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

// render は template を buffer へ完成させてから response へ書き込む。
//
// template の失敗が HTTP 成功本文の途中へ混ざるのを防ぐ。送信後の通信失敗は応答を作り直さずログへ残す。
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

// fail はdomain errorを公開可能なHTTP responseへ変換し、内部errorをlogに限定する。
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

// formatJST はUTCのRFC3339 timestampをJST表示へ変換し、不正値を画面用文言にする。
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
