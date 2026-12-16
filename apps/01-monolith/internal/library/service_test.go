package library_test

import (
	"errors"
	"os"
	"path/filepath"
	"sync"
	"testing"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

/*
貸出・返却の永続化、所有者境界、再送時の不変条件を検証する。

一部の競合テストは同じ DB ファイルを別接続で開き、プロセス内 mutex だけに頼らない
SQLite の整合性を確認する。

newService が test ごとに実 DB を作り、cleanup で接続を閉じる。借り手・別利用者の両方を
用意して参照と返却の境界を確かめる。開始用 channel は競合を起こしやすくするもので、実行順は固定しない。
*/

// newService はTestMainの親領域に独立DBを作り、test/benchmark終了時にcloseしてから削除する。
// 返すpathは別接続からの永続化・競合試験に使う。
func newService(tb testing.TB) (*library.Service, string) {
	tb.Helper()
	directory, err := os.MkdirTemp(testDatabaseRoot, "case-")
	if err != nil {
		tb.Fatal(err)
	}
	tb.Cleanup(func() {
		if err := os.RemoveAll(directory); err != nil {
			tb.Error(err)
		}
	})
	path := filepath.Join(directory, "library.db")
	database, err := store.Open(tb.Context(), path)
	if err != nil {
		tb.Fatal(err)
	}
	tb.Cleanup(func() {
		if err := database.Close(); err != nil {
			tb.Error(err)
		}
	})
	return library.New(database), path
}

// TestBorrowReturnPersistsAndReturnIsIdempotent は貸出永続化と返却再送の時刻不変性を確認する。
func TestBorrowReturnPersistsAndReturnIsIdempotent(t *testing.T) {
	service, path := newService(t)
	alice := library.Actor{MemberID: "alice", CanBorrow: true}
	loan, err := service.BorrowBook(t.Context(), 1, alice)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := service.BorrowBook(t.Context(), 1, alice); !errors.Is(err, library.ErrUnavailable) {
		t.Fatalf("duplicate borrow: %v", err)
	}
	returned, err := service.ReturnBook(t.Context(), loan.ID, alice)
	if err != nil || returned.ReturnedAt == "" {
		t.Fatalf("return: %#v %v", returned, err)
	}
	again, err := service.ReturnBook(t.Context(), loan.ID, alice)
	if err != nil || again.ReturnedAt != returned.ReturnedAt {
		t.Fatalf("return replay changed timestamp: %#v %v", again, err)
	}
	reopened, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, reopened) })
	saved, err := library.New(reopened).Loan(t.Context(), loan.ID, alice)
	if err != nil || saved.ReturnedAt != returned.ReturnedAt {
		t.Fatalf("persisted return: %#v %v", saved, err)
	}
}

// TestOtherMemberCannotReadOrReturnLoan は別利用者の貸出参照・返却が状態を変えないことを確認する。
func TestOtherMemberCannotReadOrReturnLoan(t *testing.T) {
	service, _ := newService(t)
	alice := library.Actor{MemberID: "alice", CanBorrow: true}
	bob := library.Actor{MemberID: "bob", CanBorrow: true}
	loan, err := service.BorrowBook(t.Context(), 1, alice)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := service.Loan(t.Context(), loan.ID, bob); !errors.Is(err, library.ErrNotFound) {
		t.Fatalf("other member read: %v", err)
	}
	if _, err := service.ReturnBook(t.Context(), loan.ID, bob); !errors.Is(err, library.ErrNotFound) {
		t.Fatalf("other member return: %v", err)
	}
	saved, err := service.Loan(t.Context(), loan.ID, alice)
	if err != nil || saved.ReturnedAt != "" {
		t.Fatalf("unauthorized return changed loan: %#v %v", saved, err)
	}
}

// TestConcurrentBorrowHasExactlyOneWinner は同一serviceへの同時貸出で成功者が一人だけとなることを確認する。
func TestConcurrentBorrowHasExactlyOneWinner(t *testing.T) {
	service, _ := newService(t)
	start := make(chan struct{})
	outcomes := make(chan error, 10)
	var workers sync.WaitGroup
	for range 10 {
		workers.Go(func() {
			<-start
			_, err := service.BorrowBook(t.Context(), 1, library.Actor{MemberID: "alice", CanBorrow: true})
			outcomes <- err
		})
	}
	close(start)
	workers.Wait()
	close(outcomes)
	successes := 0
	for err := range outcomes {
		if err == nil {
			successes++
			continue
		}
		if !errors.Is(err, library.ErrUnavailable) {
			t.Errorf("unexpected conflict: %v", err)
		}
	}
	if successes != 1 {
		t.Fatalf("successful borrows = %d; want 1", successes)
	}
}

// TestActorAndBookValidation は認証、role、蔵書IDの失敗をdomain errorへ分類する。
func TestActorAndBookValidation(t *testing.T) {
	service, _ := newService(t)
	for _, tc := range []struct {
		name  string
		book  int64
		actor library.Actor
		want  error
	}{
		{"anonymous", 1, library.Actor{}, library.ErrUnauthenticated},
		{"viewer", 1, library.Actor{MemberID: "viewer"}, library.ErrForbidden},
		{"invalid book", 0, library.Actor{MemberID: "alice", CanBorrow: true}, library.ErrInvalid},
		{"unknown book", 999, library.Actor{MemberID: "alice", CanBorrow: true}, library.ErrNotFound},
	} {
		t.Run(tc.name, func(t *testing.T) {
			_, err := service.BorrowBook(t.Context(), tc.book, tc.actor)
			if !errors.Is(err, tc.want) {
				t.Fatalf("got %v; want %v", err, tc.want)
			}
		})
	}
}

// TestReturnReplayDoesNotReleaseANewerLoan は古い返却再送が後続貸出を返却しないことを確認する。
func TestReturnReplayDoesNotReleaseANewerLoan(t *testing.T) {
	service, _ := newService(t)
	alice := library.Actor{MemberID: "alice", CanBorrow: true}
	bob := library.Actor{MemberID: "bob", CanBorrow: true}
	old, err := service.BorrowBook(t.Context(), 1, alice)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := service.ReturnBook(t.Context(), old.ID, alice); err != nil {
		t.Fatal(err)
	}
	current, err := service.BorrowBook(t.Context(), 1, bob)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := service.ReturnBook(t.Context(), old.ID, alice); err != nil {
		t.Fatal(err)
	}
	saved, err := service.Loan(t.Context(), current.ID, bob)
	if err != nil || saved.ReturnedAt != "" {
		t.Fatalf("old return affected a newer loan: %#v %v", saved, err)
	}
}

// TestIndependentConnectionsCannotCreateDuplicateLoans は別connection間でもDB制約で競合を防ぐ。
func TestIndependentConnectionsCannotCreateDuplicateLoans(t *testing.T) {
	first, path := newService(t)
	secondStore, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, secondStore) })
	second := library.New(secondStore)
	start := make(chan struct{})
	results := make(chan error, 2)
	var workers sync.WaitGroup
	for _, service := range []*library.Service{first, second} {
		workers.Go(func() {
			<-start
			_, err := service.BorrowBook(t.Context(), 1, library.Actor{MemberID: "alice", CanBorrow: true})
			results <- err
		})
	}
	close(start)
	workers.Wait()
	close(results)
	successes := 0
	for err := range results {
		if err == nil {
			successes++
		} else if !errors.Is(err, library.ErrUnavailable) {
			t.Errorf("unexpected failure: %v", err)
		}
	}
	if successes != 1 {
		t.Fatalf("independent connections produced %d successful loans", successes)
	}
}

// closeStore はtest cleanup時のclose failureをtest errorとして記録する。
func closeStore(t *testing.T, database *store.Store) {
	t.Helper()
	if err := database.Close(); err != nil {
		t.Error(err)
	}
}
