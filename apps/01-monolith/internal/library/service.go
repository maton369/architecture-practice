// Package library は書籍・貸出の業務操作とトランザクション境界を担う。
package library

import (
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"time"

	"architecture-practice/01-monolith/internal/store"
)

// timestampLayout は、SQLの時刻文字列比較が時系列順になる固定幅UTC形式を表す。
const timestampLayout = "2006-01-02T15:04:05.000000000Z"

var (
	// ErrNotFound は、対象が存在しないか、呼び出し元から参照できない場合に返す。
	ErrNotFound = store.ErrNotFound
	// ErrUnavailable は、書籍がすでに貸出中で新しい貸出を作れない場合に返す。
	ErrUnavailable = store.ErrUnavailable
	// ErrBookReferenced は、貸出履歴のある書籍を削除しようとした場合に返す。
	ErrBookReferenced = store.ErrBookReferenced
	// ErrUnauthenticated は、合成会員が選択されていない場合に返す。
	ErrUnauthenticated = errors.New("select a fixture member first")
	// ErrForbidden は、選択した会員に操作権限がない場合に返す。
	ErrForbidden = errors.New("read-only member")
	// ErrInvalid は、入力値または対象IDが業務上受け付けられない場合に返す。
	ErrInvalid = errors.New("invalid input")
)

// Actor は、要求を実行する合成会員と許可された操作を表す。
type Actor struct {
	MemberID       string
	CanBorrow      bool
	CanManageBooks bool
}

// Service は、書籍・貸出の業務ルールをstoreの永続化操作に結び付ける。
type Service struct{ store *store.Store }

// New は、指定されたstoreを使う書籍・貸出Serviceを作成する。
func New(database *store.Store) *Service { return &Service{store: database} }

// Books は、指定されたactorに紐づく貸出情報を含む蔵書一覧を取得する。
func (s *Service) Books(ctx context.Context, actor Actor) ([]store.Book, error) {
	return s.store.Books(ctx, actor.MemberID)
}

func requireMember(actor Actor) error {
	if actor.MemberID == "" {
		return ErrUnauthenticated
	}
	if !actor.CanBorrow {
		return ErrForbidden
	}
	return nil
}

// BorrowBook commits exactly one loan for an available book. The actor must come
// from a trusted session, never from a client-supplied member_id field.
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

// Loan は、actorが所有する貸出だけを取得する。他の会員の貸出は見つからない扱いにする。
func (s *Service) Loan(ctx context.Context, loanID string, actor Actor) (store.Loan, error) {
	if err := requireMember(actor); err != nil {
		return store.Loan{}, err
	}
	return s.store.Loan(ctx, loanID, actor.MemberID)
}

// ReturnBook はactor本人の貸出だけを返却する。再送しても返却時刻を変えず、commit前の失敗では状態を変更しない。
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
