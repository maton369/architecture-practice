package library

import (
	"context"
	"fmt"
	"strings"
	"unicode"
	"unicode/utf8"

	"architecture-practice/01-monolith/internal/store"
)

// BookInput は、所有者や貸出状態を含まず、編集できる蔵書項目だけを表す。
type BookInput struct {
	Title  string
	Author string
}

// BookUpdate は、更新対象の書籍IDと変更可能な蔵書項目をまとめる。
type BookUpdate struct {
	ID int64
	BookInput
}

// requireCataloguer は、蔵書を変更できる会員が選択されていることを確認する。
func requireCataloguer(actor Actor) error {
	if actor.MemberID == "" {
		return ErrUnauthenticated
	}
	if !actor.CanManageBooks {
		return ErrForbidden
	}
	return nil
}

// normalizedBook は前後の空白を除き、蔵書項目の文字数と文字種を検証する。
func normalizedBook(input BookInput) (store.Book, error) {
	book := store.Book{Title: strings.TrimSpace(input.Title), Author: strings.TrimSpace(input.Author)}
	if !validBookField(book.Title, 200) || !validBookField(book.Author, 100) {
		return store.Book{}, ErrInvalid
	}
	return book, nil
}

// validBookField はUTF-8として有効で、空でなく、上限内かつ制御文字を含まない値を許可する。
func validBookField(value string, maximum int) bool {
	if !utf8.ValidString(value) || value == "" || utf8.RuneCountInString(value) > maximum {
		return false
	}
	for _, character := range value {
		if unicode.IsControl(character) {
			return false
		}
	}
	return true
}

// Book は共有の蔵書情報を返し、貸出情報があればactor本人の分だけを含める。
func (s *Service) Book(ctx context.Context, id int64, actor Actor) (store.Book, error) {
	if id <= 0 {
		return store.Book{}, ErrInvalid
	}
	return s.store.Book(ctx, id, actor.MemberID)
}

// CreateBook は入力を検証してから書籍を登録する。前後の空白は除去し、不正な入力ではDBを変更しない。
func (s *Service) CreateBook(ctx context.Context, input BookInput, actor Actor) (store.Book, error) {
	if err := requireCataloguer(actor); err != nil {
		return store.Book{}, err
	}
	book, err := normalizedBook(input)
	if err != nil {
		return store.Book{}, err
	}
	tx, err := s.store.Begin(ctx)
	if err != nil {
		return store.Book{}, fmt.Errorf("begin create book: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	book.ID, err = s.store.InsertBook(ctx, tx, book)
	if err != nil {
		return store.Book{}, err
	}
	if err := tx.Commit(); err != nil {
		return store.Book{}, fmt.Errorf("commit create book: %w", err)
	}
	return book, nil
}

// UpdateBook は書籍IDと貸出履歴を保ったままタイトルと著者を更新する。
// 同時編集は最後にcommitされた値を採用し、編集履歴は保存しない。
func (s *Service) UpdateBook(ctx context.Context, request BookUpdate, actor Actor) (store.Book, error) {
	if err := requireCataloguer(actor); err != nil {
		return store.Book{}, err
	}
	if request.ID <= 0 {
		return store.Book{}, ErrInvalid
	}
	book, err := normalizedBook(request.BookInput)
	if err != nil {
		return store.Book{}, err
	}
	book.ID = request.ID
	tx, err := s.store.Begin(ctx)
	if err != nil {
		return store.Book{}, fmt.Errorf("begin update book: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	if err := s.store.UpdateBook(ctx, tx, book); err != nil {
		return store.Book{}, err
	}
	if err := tx.Commit(); err != nil {
		return store.Book{}, fmt.Errorf("commit update book: %w", err)
	}
	return s.store.Book(ctx, book.ID, actor.MemberID)
}

// DeleteBook は貸出履歴のない書籍だけを削除する。
// 履歴確認と削除を同じ即時トランザクション内で行い、別接続から貸出が割り込むのを防ぐ。
func (s *Service) DeleteBook(ctx context.Context, id int64, actor Actor) error {
	if err := requireCataloguer(actor); err != nil {
		return err
	}
	if id <= 0 {
		return ErrInvalid
	}
	tx, err := s.store.Begin(ctx)
	if err != nil {
		return fmt.Errorf("begin delete book: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	if err := s.store.DeleteBook(ctx, tx, id); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit delete book: %w", err)
	}
	return nil
}
