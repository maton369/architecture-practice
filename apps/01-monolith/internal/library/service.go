package library

import (
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"time"

	"architecture-practice/01-monolith/internal/store"
)

/*
蔵書と貸出のユースケース、およびそのトランザクション境界を管理する。

HTTP の利用者情報を受け取り、権限・業務ルールを確認して store の操作を組み合わせる。
*/

// timestampLayout は SQLite の文字列比較で時系列順が保たれる固定幅 UTC 形式。
const timestampLayout = "2006-01-02T15:04:05.000000000Z"

var (
	ErrNotFound        = store.ErrNotFound
	ErrUnavailable     = store.ErrUnavailable
	ErrBookReferenced  = store.ErrBookReferenced
	ErrUnauthenticated = errors.New("select a fixture member first")
	ErrForbidden       = errors.New("read-only member")
	ErrInvalid         = errors.New("invalid input")
)

// Actor は認可判定に使うサーバー側の利用者情報を表す。
type Actor struct {
	MemberID       string
	CanBorrow      bool
	CanManageBooks bool
}

// Service は図書館のユースケースを実行する。
type Service struct{ store *store.Store }

// New は SQLite store を使う図書館サービスを作成する。
func New(database *store.Store) *Service { return &Service{store: database} }

// Books は利用者に紐づく貸出状態を含めて蔵書一覧を返す。
func (s *Service) Books(ctx context.Context, actor Actor) ([]store.Book, error) {
	return s.store.Books(ctx, actor.MemberID)
}

// requireMember は貸出操作に必要な認証と利用者権限を確認する。
func requireMember(actor Actor) error {
	if actor.MemberID == "" {
		return ErrUnauthenticated
	}
	if !actor.CanBorrow {
		return ErrForbidden
	}
	return nil
}

// BorrowBook は利用可能な蔵書に貸出を 1 件だけ登録する。
//
// actor はサーバー側セッションから受け取り、クライアントが送った member_id は信用しない。
func (s *Service) BorrowBook(ctx context.Context, bookID int64, actor Actor) (store.Loan, error) {
	if err := requireMember(actor); err != nil {
		return store.Loan{}, err
	}
	if bookID <= 0 {
		return store.Loan{}, ErrInvalid
	}
	loan := store.Loan{ID: rand.Text(), BookID: bookID, BorrowedAt: time.Now().UTC().Format(timestampLayout)}
	tx, err := s.store.Begin(ctx)
	if err != nil {
		return store.Loan{}, fmt.Errorf("begin borrow: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	if err := s.store.InsertLoan(ctx, tx, loan, actor.MemberID); err != nil {
		return store.Loan{}, err
	}
	if err := tx.Commit(); err != nil {
		return store.Loan{}, fmt.Errorf("commit borrow: %w", err)
	}
	return s.store.Loan(ctx, loan.ID, actor.MemberID)
}

// Loan は指定された利用者自身の貸出だけを返す。
func (s *Service) Loan(ctx context.Context, loanID string, actor Actor) (store.Loan, error) {
	if err := requireMember(actor); err != nil {
		return store.Loan{}, err
	}
	return s.store.Loan(ctx, loanID, actor.MemberID)
}

// ReturnBook は利用者本人の貸出を返却済みにする。
//
// 同じ返却要求を繰り返しても最初の返却時刻を維持し、commit 前に失敗した場合は状態を変えない。
func (s *Service) ReturnBook(ctx context.Context, loanID string, actor Actor) (store.Loan, error) {
	if err := requireMember(actor); err != nil {
		return store.Loan{}, err
	}
	tx, err := s.store.Begin(ctx)
	if err != nil {
		return store.Loan{}, fmt.Errorf("begin return: %w", err)
	}
	defer func() { _ = tx.Rollback() }()
	loan, err := s.store.ReturnLoan(ctx, tx, store.ReturnRequest{LoanID: loanID, MemberID: actor.MemberID, ReturnedAt: time.Now().UTC().Format(timestampLayout)})
	if err != nil {
		return store.Loan{}, err
	}
	if err := tx.Commit(); err != nil {
		return store.Loan{}, fmt.Errorf("commit return: %w", err)
	}
	return loan, nil
}
