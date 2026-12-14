package library_test

import (
	"errors"
	"path/filepath"
	"sync"
	"testing"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

func newService(t *testing.T) (*library.Service, string) {
	t.Helper()
	path := filepath.Join(t.TempDir(), "library.db")
	database, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := database.Close(); err != nil {
			t.Error(err)
		}
	})
	return library.New(database), path
}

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

func closeStore(t *testing.T, database *store.Store) {
	t.Helper()
	if err := database.Close(); err != nil {
		t.Error(err)
	}
}
