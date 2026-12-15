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
このファイルは図書館の貸出・返却を担当する業務サービスで、web の handler から呼ばれる。

cmd/library が Store を渡して Service を組み立てる。web から受け取る Actor はサーバー側の
session 由来で、ここで権限を確認してから store の操作を組み合わせる。HTTP status や HTML は扱わない。

貸出・返却は transaction の開始から commit までをこの層が所有する。失敗時は未確定の変更を戻し、
確定済みの結果を返す。日時は UTC で保存し、JST への表示変換は web に任せる。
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

// Service は web から受ける図書館のユースケースを実行する。
//
// 永続化は cmd から受け取った Store に委ねる。貸出・返却の transaction を所有し、HTTP を参照しない。
type Service struct{ store *store.Store }

// New は SQLite store を使う図書館サービスを作成する。
func New(database *store.Store) *Service { return &Service{store: database} }

// Books は共有の蔵書と、actor 本人の貸出 ID を含む一覧を返す。
//
// 一覧の蔵書自体にはログインを要求しない。取得量は store で最大 100 件へ制限する。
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
// 既存の貸出に競合すると ErrUnavailable、蔵書がなければ ErrNotFound を返す。
// 保存の失敗では commit せず、確定した場合だけ保存結果を読み直す。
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
	// 途中の拒否・保存失敗では未確定の変更を残さない。commit 後の rollback エラーは結果へ重ねない。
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
