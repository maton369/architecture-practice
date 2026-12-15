package web

import (
	"net/http"
	"strconv"

	"architecture-practice/01-monolith/internal/library"
)

/*
このファイルは蔵書の詳細・作成・更新・削除の HTTP handler を担当する。

app.go の New が route を登録し、ServeHTTP の共通保護を通過した要求だけがここへ来る。
path から蔵書 ID、form から title / author を取り出し、session の Actor と一緒に library へ渡す。

権限・入力制約・貸出履歴の保護は library が判断する。ここでは削除の明示確認と HTTP 応答を扱い、
成功後は 303 で読取画面へ移す。DB を直接操作せず、失敗の公開範囲は app.fail に揃える。
*/

// bookID はrequest pathのidを正の10進int64へ変換する。
// idが欠落・不正形式・0以下ならlibrary.ErrInvalidを返す。
func bookID(r *http.Request) (int64, error) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id <= 0 {
		return 0, library.ErrInvalid
	}
	return id, nil
}

// bookInput はParseForm済みrequestからtitleとauthorだけを蔵書入力へ移す。
// member IDや貸出状態など、利用者が変更できない値はformから受け取らない。
func bookInput(r *http.Request) library.BookInput {
	return library.BookInput{Title: r.PostForm.Get("title"), Author: r.PostForm.Get("author")}
}

// bookDetail はpathの蔵書IDとserver-side sessionの利用者を使い、蔵書詳細を表示する。
// 蔵書情報は共有し、貸出IDは本人のものだけをserviceから受け取る。
// ID不正や取得失敗は共通のHTTP error応答へ変換する。
func (a *app) bookDetail(w http.ResponseWriter, r *http.Request) {
	id, err := bookID(r)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	entry := requestSession(r)
	book, err := a.service.Book(r.Context(), id, entry.Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	page := pageView(entry)
	page.Book = book
	a.render(w, r, "book", page)
}

// createBook はformのtitle・authorとsessionのactorで蔵書作成を依頼する。
// libraryが権限と入力を検証し、成功時は作成した蔵書詳細へ303でredirectする。
func (a *app) createBook(w http.ResponseWriter, r *http.Request) {
	book, err := a.service.CreateBook(r.Context(), bookInput(r), requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/books/"+strconv.FormatInt(book.ID, 10), http.StatusSeeOther)
}

// updateBook はpathのidとformのtitle・authorを分けてserviceへ渡す。
// serviceが認可・入力検証・更新を行い、成功時は更新後の詳細へ303でredirectする。
func (a *app) updateBook(w http.ResponseWriter, r *http.Request) {
	id, err := bookID(r)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	request := library.BookUpdate{ID: id, BookInput: bookInput(r)}
	book, err := a.service.UpdateBook(r.Context(), request, requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/books/"+strconv.FormatInt(book.ID, 10), http.StatusSeeOther)
}

// deleteBook はformのconfirmがyesの場合だけserviceへ削除を依頼する。
// serviceは貸出履歴のある蔵書を拒否する。成功時は一覧へ303でredirectし、
// 確認不足・権限不足・履歴保護などの失敗は共通のHTTP error応答にする。
func (a *app) deleteBook(w http.ResponseWriter, r *http.Request) {
	id, err := bookID(r)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	if r.PostForm.Get("confirm") != "yes" {
		a.fail(w, r, library.ErrInvalid)
		return
	}
	// POST に明示確認を要求し、リンクを開いただけで蔵書を削除しない。
	if err := a.service.DeleteBook(r.Context(), id, requestSession(r).Actor); err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/", http.StatusSeeOther)
}
