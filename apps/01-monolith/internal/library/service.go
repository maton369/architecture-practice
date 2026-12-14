// Package library owns book and loan use cases and their transaction scope.
package library

import (
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"time"

	"architecture-practice/01-monolith/internal/store"
)

// Fixed-width UTC timestamps preserve the SQL CHECK ordering across whole seconds.
const timestampLayout = "2006-01-02T15:04:05.000000000Z"

var (
	ErrNotFound        = store.ErrNotFound
	ErrUnavailable     = store.ErrUnavailable
	ErrBookReferenced  = store.ErrBookReferenced
	ErrUnauthenticated = errors.New("select a fixture member first")
	ErrForbidden       = errors.New("read-only member")
	ErrInvalid         = errors.New("invalid input")
)

type Actor struct {
	MemberID       string
	CanBorrow      bool
	CanManageBooks bool
}
type Service struct{ store *store.Store }

func New(database *store.Store) *Service { return &Service{store: database} }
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

func (s *Service) Loan(ctx context.Context, loanID string, actor Actor) (store.Loan, error) {
	if err := requireMember(actor); err != nil {
		return store.Loan{}, err
	}
	return s.store.Loan(ctx, loanID, actor.MemberID)
}

// ReturnBook updates only an owned loan. Repeating the request cannot change its
// return timestamp, and a failure before commit leaves the loan unchanged.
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
