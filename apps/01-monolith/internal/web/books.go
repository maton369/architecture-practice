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

func bookID(r *http.Request) (int64, error) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id <= 0 {
		return 0, library.ErrInvalid
	}
	return id, nil
}

func bookInput(r *http.Request) library.BookInput {
	return library.BookInput{Title: r.PostForm.Get("title"), Author: r.PostForm.Get("author")}
}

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

func (a *app) createBook(w http.ResponseWriter, r *http.Request) {
	book, err := a.service.CreateBook(r.Context(), bookInput(r), requestSession(r).Actor)
	if err != nil {
		a.fail(w, r, err)
		return
	}
	http.Redirect(w, r, "/books/"+strconv.FormatInt(book.ID, 10), http.StatusSeeOther)
}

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
