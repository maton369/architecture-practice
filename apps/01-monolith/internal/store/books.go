package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
)

var ErrBookReferenced = errors.New("book has loan history")

const bookSelect = `SELECT b.id,b.title,b.author,
 EXISTS(SELECT 1 FROM loans l WHERE l.book_id=b.id AND l.returned_at IS NULL),
 COALESCE((SELECT l.id FROM loans l WHERE l.book_id=b.id AND l.returned_at IS NULL AND l.member_id=?),'')
 FROM books b`

func (s *Store) Book(ctx context.Context, id int64, memberID string) (Book, error) {
	var book Book
	err := s.db.QueryRowContext(ctx, bookSelect+" WHERE b.id=?", memberID, id).
		Scan(&book.ID, &book.Title, &book.Author, &book.IsBorrowed, &book.MyLoanID)
	if errors.Is(err, sql.ErrNoRows) {
		return Book{}, ErrNotFound
	}
	if err != nil {
		return Book{}, fmt.Errorf("read book: %w", err)
	}
	return book, nil
}

func (s *Store) InsertBook(ctx context.Context, tx *sql.Tx, book Book) (int64, error) {
	var id int64
	if err := tx.QueryRowContext(ctx, "INSERT INTO books(title,author) VALUES(?,?) RETURNING id", book.Title, book.Author).Scan(&id); err != nil {
		return 0, fmt.Errorf("insert book: %w", err)
	}
	return id, nil
}

func (s *Store) UpdateBook(ctx context.Context, tx *sql.Tx, book Book) error {
	var id int64
	err := tx.QueryRowContext(ctx, "UPDATE books SET title=?,author=? WHERE id=? RETURNING id", book.Title, book.Author, book.ID).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrNotFound
	}
	if err != nil {
		return fmt.Errorf("update book: %w", err)
	}
	return nil
}

// DeleteBook does not cascade loans. A returned loan is history too; both it and
// an active loan block the conditional DELETE within the caller's transaction.
func (s *Store) DeleteBook(ctx context.Context, tx *sql.Tx, id int64) error {
	var deletedID int64
	err := tx.QueryRowContext(ctx, `DELETE FROM books WHERE id=?
 AND NOT EXISTS(SELECT 1 FROM loans WHERE book_id=books.id) RETURNING id`, id).Scan(&deletedID)
	if err == nil {
		return nil
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return fmt.Errorf("delete book: %w", err)
	}
	var exists bool
	if err := tx.QueryRowContext(ctx, "SELECT EXISTS(SELECT 1 FROM books WHERE id=?)", id).Scan(&exists); err != nil {
		return fmt.Errorf("check book after delete refusal: %w", err)
	}
	if exists {
		return ErrBookReferenced
	}
	return ErrNotFound
}
