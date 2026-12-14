// Package store owns the single SQLite database. It does not import HTTP or business services.
package store

import (
	"context"
	"database/sql"
	_ "embed"
	"errors"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"time"

	_ "modernc.org/sqlite"
)

var (
	ErrNotFound    = errors.New("resource not found")
	ErrUnavailable = errors.New("book already borrowed")
)

//go:embed migrations/0001_library.sql
var migration string

type Store struct{ db *sql.DB }

type Book struct {
	ID         int64
	Title      string
	Author     string
	IsBorrowed bool
	MyLoanID   string
}

type Loan struct {
	ID         string
	BookID     int64
	Title      string
	BorrowedAt string
	ReturnedAt string
}

// Open uses immediate write transactions and a finite busy timeout. All connections
// receive FK enforcement; the partial unique index also protects other processes.
func Open(ctx context.Context, path string) (*Store, error) {
	absolute, err := filepath.Abs(path)
	if err != nil {
		return nil, fmt.Errorf("resolve database path: %w", err)
	}
	if err := os.MkdirAll(filepath.Dir(absolute), 0o700); err != nil {
		return nil, fmt.Errorf("create database directory: %w", err)
	}
	location := url.URL{Scheme: "file", Path: absolute}
	query := location.Query()
	query.Add("_pragma", "foreign_keys(1)")
	query.Add("_pragma", "busy_timeout(5000)")
	query.Set("_txlock", "immediate")
	location.RawQuery = query.Encode()
	db, err := sql.Open("sqlite", location.String())
	if err != nil {
		return nil, fmt.Errorf("open sqlite: %w", err)
	}
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)
	db.SetConnMaxLifetime(10 * time.Minute)
	database := &Store{db: db}
	if err := database.migrate(ctx); err != nil {
		return nil, errors.Join(err, db.Close())
	}
	return database, nil
}

func (s *Store) Close() error                               { return s.db.Close() }
func (s *Store) Ping(ctx context.Context) error             { return s.db.PingContext(ctx) }
func (s *Store) Begin(ctx context.Context) (*sql.Tx, error) { return s.db.BeginTx(ctx, nil) }

func (s *Store) migrate(ctx context.Context) error {
	tx, err := s.Begin(ctx)
	if err != nil {
		return fmt.Errorf("begin migration: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	if _, err := tx.ExecContext(ctx, "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY)"); err != nil {
		return fmt.Errorf("create migration history: %w", err)
	}
	var applied int
	if err := tx.QueryRowContext(ctx, "SELECT COUNT(*) FROM schema_migrations WHERE version=1").Scan(&applied); err != nil {
		return fmt.Errorf("read migration history: %w", err)
	}
	if applied == 0 {
		if _, err := tx.ExecContext(ctx, migration); err != nil {
			return fmt.Errorf("apply migration 1: %w", err)
		}
		if _, err := tx.ExecContext(ctx, "INSERT INTO schema_migrations(version) VALUES(1)"); err != nil {
			return fmt.Errorf("record migration: %w", err)
		}
	}
	return tx.Commit()
}

func (s *Store) Books(ctx context.Context, memberID string) ([]Book, error) {
	rows, err := s.db.QueryContext(ctx, bookSelect+" ORDER BY b.id LIMIT 100", memberID)
	if err != nil {
		return nil, fmt.Errorf("list books: %w", err)
	}
	defer func() { _ = rows.Close() }()
	books := make([]Book, 0)
	for rows.Next() {
		var book Book
		if err := rows.Scan(&book.ID, &book.Title, &book.Author, &book.IsBorrowed, &book.MyLoanID); err != nil {
			return nil, fmt.Errorf("scan book: %w", err)
		}
		books = append(books, book)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate books: %w", err)
	}
	return books, nil
}

// InsertLoan joins existence validation and insertion in the caller's transaction.
// A conflicting active loan returns ErrUnavailable without overwriting its owner.
func (s *Store) InsertLoan(ctx context.Context, tx *sql.Tx, loan Loan, memberID string) error {
	var title string
	err := tx.QueryRowContext(ctx, "SELECT title FROM books WHERE id=?", loan.BookID).Scan(&title)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrNotFound
	}
	if err != nil {
		return fmt.Errorf("find book: %w", err)
	}
	var id string
	err = tx.QueryRowContext(ctx, `INSERT INTO loans(id,book_id,member_id,borrowed_at) VALUES(?,?,?,?)
 ON CONFLICT(book_id) WHERE returned_at IS NULL DO NOTHING RETURNING id`, loan.ID, loan.BookID, memberID, loan.BorrowedAt).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrUnavailable
	}
	if err != nil {
		return fmt.Errorf("insert loan: %w", err)
	}
	return nil
}

const loanSelect = `SELECT l.id,l.book_id,b.title,l.borrowed_at,COALESCE(l.returned_at,'')
 FROM loans l JOIN books b ON b.id=l.book_id WHERE l.id=? AND l.member_id=?`

func scanLoan(row *sql.Row) (Loan, error) {
	var loan Loan
	err := row.Scan(&loan.ID, &loan.BookID, &loan.Title, &loan.BorrowedAt, &loan.ReturnedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return Loan{}, ErrNotFound
	}
	if err != nil {
		return Loan{}, fmt.Errorf("read owned loan: %w", err)
	}
	return loan, nil
}

func (s *Store) Loan(ctx context.Context, loanID, memberID string) (Loan, error) {
	return scanLoan(s.db.QueryRowContext(ctx, loanSelect, loanID, memberID))
}

// ReturnRequest scopes the mutation to one owner and supplies a canonical UTC time.
type ReturnRequest struct {
	LoanID     string
	MemberID   string
	ReturnedAt string
}

// ReturnLoan preserves the original return time and scopes the update by owner.
func (s *Store) ReturnLoan(ctx context.Context, tx *sql.Tx, request ReturnRequest) (Loan, error) {
	result, err := tx.ExecContext(ctx, "UPDATE loans SET returned_at=COALESCE(returned_at,?) WHERE id=? AND member_id=?", request.ReturnedAt, request.LoanID, request.MemberID)
	if err != nil {
		return Loan{}, fmt.Errorf("return loan: %w", err)
	}
	count, err := result.RowsAffected()
	if err != nil {
		return Loan{}, fmt.Errorf("read updated count: %w", err)
	}
	if count == 0 {
		return Loan{}, ErrNotFound
	}
	return scanLoan(tx.QueryRowContext(ctx, loanSelect, request.LoanID, request.MemberID))
}

func (s *Store) Counts(ctx context.Context) (int, int, error) {
	var books, active int
	err := s.db.QueryRowContext(ctx, "SELECT (SELECT COUNT(*) FROM books),(SELECT COUNT(*) FROM loans WHERE returned_at IS NULL)").Scan(&books, &active)
	return books, active, err
}
