package library

import (
	"context"
	"fmt"
	"strings"
	"unicode"
	"unicode/utf8"

	"architecture-practice/01-monolith/internal/store"
)

/*
このファイルは蔵書の参照と CRUD の業務ルールを担当し、web/books.go から呼ばれる。

form や path の表現は受け取らず、Actor と BookInput / BookUpdate を検証して store に保存を依頼する。
任意の利用者 ID や所有者情報を蔵書入力へ混ぜず、貸出 ID の表示範囲は利用者本人に限定する。

変更には管理権限を要求する。更新は ID と貸出状態を保ち、削除は返却済みを含む貸出履歴を保護する。
transaction の確定をここで管理し、拒否した操作で DB の内容を変えない。
*/

// BookInput は蔵書の編集可能な項目だけを受け取る。所有者や貸出状態は入力させない。
type BookInput struct {
	Title  string
	Author string
}

// BookUpdate は更新対象の ID と、新しい蔵書情報をまとめる。
type BookUpdate struct {
	ID int64
	BookInput
}

// requireCataloguer は蔵書変更に必要な認証と管理権限を確認する。
func requireCataloguer(actor Actor) error {
	if actor.MemberID == "" {
		return ErrUnauthenticated
	}
	if !actor.CanManageBooks {
		return ErrForbidden
	}
	return nil
}

// normalizedBook は前後の空白を除き、編集可能項目の制約を検証する。
//
// title は最大 200、author は最大 100 code point。空値・不正 UTF-8・制御文字は ErrInvalid にする。
// この制限は学習用の業務入力契約であり、HTTP 本文の byte 上限とは別に確認する。
func normalizedBook(input BookInput) (store.Book, error) {
	book := store.Book{Title: strings.TrimSpace(input.Title), Author: strings.TrimSpace(input.Author)}
	if !validBookField(book.Title, 200) || !validBookField(book.Author, 100) {
		return store.Book{}, ErrInvalid
	}
	return book, nil
}

// validBookField はUTF-8、文字数、制御文字の制約を満たすか判定する。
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

// Book は共有の蔵書情報を返す。貸出との紐付けは利用者本人のものに限る。
func (s *Service) Book(ctx context.Context, id int64, actor Actor) (store.Book, error) {
	if id <= 0 {
		return store.Book{}, ErrInvalid
	}
	return s.store.Book(ctx, id, actor.MemberID)
}

// CreateBook は入力を検証してから蔵書を登録する。
//
// タイトルや著者名の前後の空白は除去する。不正な入力ではトランザクションを開始せず、
// DB に行を追加しない。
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

// UpdateBook は蔵書のタイトルと著者を更新し、ID と貸出状態を維持する。
//
// 同時に編集された場合は最後に commit した値が残る。編集履歴は保存しない。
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

// DeleteBook は貸出履歴のない蔵書だけを削除する。
//
// 履歴の確認と削除を同じ即時トランザクションで行い、確認の間に別接続から貸出が
// 割り込んで履歴が失われることを防ぐ。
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
