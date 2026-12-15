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

	// Go 製の SQLite driver を登録し、CGO なしの教材 binary から同じ保存処理を使う。
	_ "modernc.org/sqlite"
)

/*
このファイルは図書館の単一 SQLite DB の接続・schema・貸出保存を担当する。

cmd/library が Open で Store を作って library に渡し、library が業務処理から呼ぶ。
HTTP や library には依存しない。DB の直接検査を要する web の health handler と、schema-docs も
この層を使うが、利用者の権限や HTTP 応答の判断は持ち込まない。

Open は保存先を用意して migration を適用し、Close までの接続を所有する。Begin で渡した transaction は
呼出元が確定する。貸出は DB の部分一意制約でも競合を防ぎ、貸出の参照・返却は member_id で本人に絞る。
*/

var (
	ErrNotFound    = errors.New("resource not found")
	ErrUnavailable = errors.New("book already borrowed")
)

//go:embed migrations/0001_library.sql
var migration string

// Store は SQLite 接続とマイグレーション済み DB を所有する。
type Store struct{ db *sql.DB }

// Book は蔵書情報と、呼び出し利用者に見せる貸出状態を表す。
type Book struct {
	ID         int64
	Title      string
	Author     string
	IsBorrowed bool
	MyLoanID   string
}

// Loan は貸出記録を表す。ReturnedAt が空なら貸出中である。
type Loan struct {
	ID         string
	BookID     int64
	Title      string
	BorrowedAt string
	ReturnedAt string
}

// Open は SQLite を開き、必要な schema migration を適用する。
//
// 外部キー制約と有限の busy timeout を全接続に設定する。即時書き込みトランザクションと
// 部分一意 index により、別接続・別プロセスとの貸出競合も DB 側で防ぐ。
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
	// modernc.org/sqlite v1.64.0 の接続設定で、接続の作り直し後も FK と即時書込を維持する。
	// busy_timeout の 5 秒は lock 待ちの暫定上限で、SQL 全体の実行期限ではない。
	query.Add("_pragma", "foreign_keys(1)")
	query.Add("_pragma", "busy_timeout(5000)")
	query.Set("_txlock", "immediate")
	location.RawQuery = query.Encode()
	db, err := sql.Open("sqlite", location.String())
	if err != nil {
		return nil, fmt.Errorf("open sqlite: %w", err)
	}
	// 1 process 内の書込待ちを単純にするため接続数を 1 にする。別 process の競合は DB 制約で防ぐ。
	// lifetime 10 分は接続を使い続けないための暫定値で、測定による根拠は未記録。
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)
	db.SetConnMaxLifetime(10 * time.Minute)
	database := &Store{db: db}
	if err := database.migrate(ctx); err != nil {
		return nil, errors.Join(err, db.Close())
	}
	return database, nil
}

// Close はSQLite connection poolを閉じる。
func (s *Store) Close() error { return s.db.Close() }

// Ping はcontextの期限内にSQLiteへ接続できるか確認する。
func (s *Store) Ping(ctx context.Context) error { return s.db.PingContext(ctx) }

// Begin は呼び出し元の context を使って即時書込 transaction を開始する。
//
// commit / rollback の責任は受け取った library や migration 処理が持つ。
// 採番や履歴確認と更新の間に別の書込が割り込まないよう、Open の driver 設定を共通で使う。
func (s *Store) Begin(ctx context.Context) (*sql.Tx, error) { return s.db.BeginTx(ctx, nil) }

// migrate は schema migration と適用済み version の記録を同じ transaction で行う。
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

// Books は ID 順で最大 100 件の蔵書と、指定利用者本人の貸出 ID を返す。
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

// InsertLoan は蔵書の存在確認と貸出登録を呼び出し元のトランザクション内で行う。
//
// 貸出中の蔵書に競合した場合は既存の所有者を上書きせず ErrUnavailable を返す。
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
	// 空き確認後の割込みにも部分一意制約を効かせる。競合は既存行の上書きではなく「登録なし」にする。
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

// scanLoan はquery resultをLoanへ変換し、存在しない貸出を共通errorへ写像する。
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

// Loan は貸出 ID と利用者 ID の両方が一致する貸出だけを返す。
func (s *Store) Loan(ctx context.Context, loanID, memberID string) (Loan, error) {
	return scanLoan(s.db.QueryRowContext(ctx, loanSelect, loanID, memberID))
}

// ReturnRequest は返却対象を本人の貸出に限定し、保存する返却時刻を渡す。
type ReturnRequest struct {
	LoanID     string
	MemberID   string
	ReturnedAt string
}

// ReturnLoan は本人の貸出だけを返却済みにし、最初の返却時刻を維持する。
func (s *Store) ReturnLoan(ctx context.Context, tx *sql.Tx, request ReturnRequest) (Loan, error) {
	// 本人の貸出だけを対象にし、再送では最初の返却時刻を残す。新しい別の貸出には触らない。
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

// Counts は蔵書数と貸出中の件数を返す。
func (s *Store) Counts(ctx context.Context) (int, int, error) {
	var books, active int
	err := s.db.QueryRowContext(ctx, "SELECT (SELECT COUNT(*) FROM books),(SELECT COUNT(*) FROM loans WHERE returned_at IS NULL)").Scan(&books, &active)
	return books, active, err
}
