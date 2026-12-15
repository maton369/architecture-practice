// Package store は単一のSQLiteデータベースを管理し、HTTPや業務Serviceには依存しない。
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
	// ErrNotFound は、指定されたデータが存在しないか、所有者条件に一致しない場合に返す。
	ErrNotFound = errors.New("resource not found")
	// ErrUnavailable は、書籍がすでに貸出中である場合に返す。
	ErrUnavailable = errors.New("book already borrowed")
)

//go:embed migrations/0001_library.sql
var migration string

// Store はSQLiteへの接続と、呼び出し元が指定するトランザクション境界を管理する。
type Store struct{ db *sql.DB }

// Book は蔵書情報と、現在の貸出状態を表す。
type Book struct {
	ID         int64
	Title      string
	Author     string
	IsBorrowed bool
	MyLoanID   string
}

// Loan は会員に紐づく貸出と返却状態を表す。
type Loan struct {
	ID         string
	BookID     int64
	Title      string
	BorrowedAt string
	ReturnedAt string
}

// Open はSQLiteストアを開き、外部キー制約と有限のbusy timeoutを有効にする。
// 即時書き込みトランザクションと部分一意indexにより、別接続からの重複貸出も防ぐ。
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

// Close はSQLite接続を閉じる。
func (s *Store) Close() error { return s.db.Close() }

// Ping はデータベース接続が応答するか確認する。
func (s *Store) Ping(ctx context.Context) error { return s.db.PingContext(ctx) }

// Begin はSQLiteの即時書き込みトランザクションを開始する。
func (s *Store) Begin(ctx context.Context) (*sql.Tx, error) { return s.db.BeginTx(ctx, nil) }

// migrate はschema version 1を必要な場合だけtransaction内で適用する。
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

// Books は蔵書一覧を返し、貸出情報には指定会員本人の記録だけを含める。
// 取得件数は最大100件に制限する。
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

// InsertLoan は書籍の存在確認と貸出登録を呼び出し元のトランザクション内で行う。
// すでに有効な貸出があれば所有者を上書きせずErrUnavailableを返す。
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

// scanLoan はquery結果をLoanへ読み込み、対象なしをErrNotFoundへ統一する。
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

// Loan は指定会員が所有する貸出を取得する。他の会員の記録はErrNotFoundとして扱う。
func (s *Store) Loan(ctx context.Context, loanID, memberID string) (Loan, error) {
	return scanLoan(s.db.QueryRowContext(ctx, loanSelect, loanID, memberID))
}

// ReturnRequest は返却対象の所有者と正規化済みUTC時刻をまとめる。
type ReturnRequest struct {
	LoanID     string
	MemberID   string
	ReturnedAt string
}

// ReturnLoan は指定会員の貸出だけを返却し、既存の返却時刻を保持する。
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

// Counts は蔵書総数と、返却されていない貸出数を返す。
func (s *Store) Counts(ctx context.Context) (int, int, error) {
	var books, active int
	err := s.db.QueryRowContext(ctx, "SELECT (SELECT COUNT(*) FROM books),(SELECT COUNT(*) FROM loans WHERE returned_at IS NULL)").Scan(&books, &active)
	return books, active, err
}
