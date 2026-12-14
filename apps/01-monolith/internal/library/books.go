package library

import (
	"context"
	"fmt"
	"strings"
	"unicode"
	"unicode/utf8"

	"architecture-practice/01-monolith/internal/store"
)

// BookInput contains only editable catalogue fields, never ownership or loan state.
type BookInput struct {
	Title  string
	Author string
}

type BookUpdate struct {
	ID int64
	BookInput
}

func requireCataloguer(actor Actor) error {
	if actor.MemberID == "" {
		return ErrUnauthenticated
	}
	if !actor.CanManageBooks {
		return ErrForbidden
	}
	return nil
}

func normalizedBook(input BookInput) (store.Book, error) {
	book := store.Book{Title: strings.TrimSpace(input.Title), Author: strings.TrimSpace(input.Author)}
	if !validBookField(book.Title, 200) || !validBookField(book.Author, 100) {
		return store.Book{}, ErrInvalid
	}
	return book, nil
}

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

// Book exposes shared catalogue metadata; any loan link is scoped to the actor.
func (s *Service) Book(ctx context.Context, id int64, actor Actor) (store.Book, error) {
	if id <= 0 {
		return store.Book{}, ErrInvalid
	}
	return s.store.Book(ctx, id, actor.MemberID)
}

// CreateBook validates before opening a transaction. For example, surrounding
// spaces are removed from a title; invalid input never writes a row.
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

// UpdateBook changes title/author atomically without replacing identity or loans.
// Concurrent metadata edits use the last committed write; no edit history is kept.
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

// DeleteBook permits only never-borrowed books. The same immediate transaction
// covers the history condition and deletion, so another connection cannot interleave a loan.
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
