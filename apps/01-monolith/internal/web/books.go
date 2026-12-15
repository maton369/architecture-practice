package web

import (
	"net/http"
	"strconv"

	"architecture-practice/01-monolith/internal/library"
)

/*
このファイルは書籍画面のHTTP境界を担う。
フォーム値を入力型へ変換し、セッションのActorとともにlibrary Serviceへ渡して応答を組み立てる。
編集権限と書籍の業務ルールはServiceに委ね、handlerごとに異なる認可判定を持たない。
*/

// bookID はpath valueを正の蔵書IDへ変換し、不正値を業務入力エラーにする。
func bookID(r *http.Request) (int64, error) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id <= 0 {
		return 0, library.ErrInvalid
	}
	return id, nil
}

// bookInput はPOST formから変更可能なtitleとauthorだけを抽出する。
func bookInput(r *http.Request) library.BookInput {
	return library.BookInput{Title: r.PostForm.Get("title"), Author: r.PostForm.Get("author")}
}

// bookDetail は書籍IDを検証し、serviceが認可した蔵書情報を詳細templateへ渡す。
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

// createBook はserviceで検証・登録した蔵書の詳細画面へredirectする。
func (a *app) createBook(w http.ResponseWriter, r *http.Request) {
	book, err := a.service.CreateBook(r.Context(), bookInput(r), requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/books/"+strconv.FormatInt(book.ID, 10), http.StatusSeeOther)
}

// updateBook はpath IDとform項目をserviceへ渡し、更新後の詳細画面へredirectする。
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

// deleteBook は明示確認とserviceの業務条件を通過した蔵書だけを削除する。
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
	if err := a.service.DeleteBook(r.Context(), id, requestSession(r).Actor); err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/", http.StatusSeeOther)
}
