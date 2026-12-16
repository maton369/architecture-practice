package library_test

import (
	"errors"
	"strings"
	"testing"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

/*
蔵書の CRUD、入力境界、権限、貸出履歴の保護を検証する。

競合テストでは別々の SQLite 接続から貸出と削除を行い、履歴の確認と変更が競合しても
両方が成功しないことを確かめる。

呼出し経路は library.Service → 実 SQLite。HTTP の確認は web の試験に任せ、ここでは
拒否後の件数・保存値と、再接続後も残る業務状態を確認する。一時 DB は test 終了時に閉じて削除する。
*/

var cataloguer = library.Actor{MemberID: "alice", CanBorrow: true, CanManageBooks: true}

// createBook は管理者fixtureを使い、前後空白を含む蔵書を作成する。
func createBook(t *testing.T, service *library.Service) store.Book {
	t.Helper()
	book, err := service.CreateBook(t.Context(), library.BookInput{Title: " 追加する本 ", Author: " 架空 著者 "}, cataloguer)
	if err != nil {
		t.Fatal(err)
	}
	return book
}

// TestCreateAndUpdateBookPersist はCRUD更新値が別connectionからも読めることを確認する。
func TestCreateAndUpdateBookPersist(t *testing.T) {
	service, path := newService(t)
	book := createBook(t, service)
	if book.ID <= 0 || book.Title != "追加する本" || book.Author != "架空 著者" {
		t.Fatalf("created book: %#v", book)
	}
	updated, err := service.UpdateBook(t.Context(), library.BookUpdate{ID: book.ID, BookInput: library.BookInput{Title: "変更した本", Author: "別の著者"}}, cataloguer)
	if err != nil || updated.Title != "変更した本" || updated.Author != "別の著者" {
		t.Fatalf("updated book: %#v %v", updated, err)
	}
	reopened, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, reopened) })
	saved, err := library.New(reopened).Book(t.Context(), book.ID, library.Actor{})
	if err != nil || saved != updated {
		t.Fatalf("persisted book: %#v %v", saved, err)
	}
}

// TestDeleteBookWithoutHistoryRemovesOnlyThatBook は履歴なし削除がseed蔵書を変えないことを確認する。
func TestDeleteBookWithoutHistoryRemovesOnlyThatBook(t *testing.T) {
	service, _ := newService(t)
	book := createBook(t, service)
	if err := service.DeleteBook(t.Context(), book.ID, cataloguer); err != nil {
		t.Fatal(err)
	}
	if _, err := service.Book(t.Context(), book.ID, library.Actor{}); !errors.Is(err, library.ErrNotFound) {
		t.Fatalf("deleted book read: %v", err)
	}
	if err := service.DeleteBook(t.Context(), book.ID, cataloguer); !errors.Is(err, library.ErrNotFound) {
		t.Fatalf("repeated delete: %v", err)
	}
	books, err := service.Books(t.Context(), cataloguer)
	if err != nil || len(books) != 3 {
		t.Fatalf("seed books changed: %d %v", len(books), err)
	}
}

// TestBookInputValidationHasNoWriteSideEffect は不正入力が作成・更新を変更しないことを確認する。
func TestBookInputValidationHasNoWriteSideEffect(t *testing.T) {
	cases := []struct {
		name  string
		input library.BookInput
	}{
		{"空白の書名", library.BookInput{Title: " ", Author: "著者"}},
		{"空白の著者", library.BookInput{Title: "本", Author: "\t"}},
		{"書名の上限超過", library.BookInput{Title: strings.Repeat("本", 201), Author: "著者"}},
		{"著者の上限超過", library.BookInput{Title: "本", Author: strings.Repeat("著", 101)}},
		{"書名の制御文字", library.BookInput{Title: "不正\nタイトル", Author: "著者"}},
		{"著者の制御文字", library.BookInput{Title: "本", Author: "著\x00者"}},
		{"不正なUTF8", library.BookInput{Title: string([]byte{0xff}), Author: "著者"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			service, _ := newService(t)
			if _, err := service.CreateBook(t.Context(), tc.input, cataloguer); !errors.Is(err, library.ErrInvalid) {
				t.Errorf("create input %#v: %v", tc.input, err)
			}
			if _, err := service.UpdateBook(t.Context(), library.BookUpdate{ID: 1, BookInput: tc.input}, cataloguer); !errors.Is(err, library.ErrInvalid) {
				t.Errorf("update input %#v: %v", tc.input, err)
			}
			books, err := service.Books(t.Context(), cataloguer)
			if err != nil || len(books) != 3 || books[0].Title != "小さな図書館の設計" {
				t.Fatalf("invalid input modified books: %#v %v", books, err)
			}
		})
	}
}

// TestBookInputAcceptsUnicodeLengthBoundaries は文字数上限がbyte数でなくUnicode文字数であることを確認する。
func TestBookInputAcceptsUnicodeLengthBoundaries(t *testing.T) {
	service, _ := newService(t)
	input := library.BookInput{Title: strings.Repeat("本", 200), Author: strings.Repeat("著", 100)}
	book, err := service.CreateBook(t.Context(), input, cataloguer)
	if err != nil || book.Title != input.Title || book.Author != input.Author {
		t.Fatalf("maximum Unicode input: %#v %v", book, err)
	}
}

// TestBookMutationsRequireCatalogPermission は認証・管理権限のない変更を拒否する。
func TestBookMutationsRequireCatalogPermission(t *testing.T) {
	service, _ := newService(t)
	input := library.BookInput{Title: "変更不可", Author: "著者"}
	for _, tc := range []struct {
		actor library.Actor
		want  error
	}{
		{library.Actor{}, library.ErrUnauthenticated},
		{library.Actor{MemberID: "viewer"}, library.ErrForbidden},
		{library.Actor{MemberID: "bob", CanBorrow: true}, library.ErrForbidden},
	} {
		_, createErr := service.CreateBook(t.Context(), input, tc.actor)
		_, updateErr := service.UpdateBook(t.Context(), library.BookUpdate{ID: 1, BookInput: input}, tc.actor)
		deleteErr := service.DeleteBook(t.Context(), 1, tc.actor)
		for _, err := range []error{createErr, updateErr, deleteErr} {
			if !errors.Is(err, tc.want) {
				t.Errorf("actor %#v mutation: %v; want %v", tc.actor, err, tc.want)
			}
		}
	}
	books, err := service.Books(t.Context(), cataloguer)
	if err != nil || len(books) != 3 || books[0].Title != "小さな図書館の設計" {
		t.Fatalf("denied mutations modified books: %#v %v", books, err)
	}
}

// TestBookReadUpdateDeleteRejectInvalidOrMissingID はID不正と未登録IDを区別して拒否する。
func TestBookReadUpdateDeleteRejectInvalidOrMissingID(t *testing.T) {
	service, _ := newService(t)
	for _, tc := range []struct {
		id   int64
		want error
	}{{0, library.ErrInvalid}, {-1, library.ErrInvalid}, {999, library.ErrNotFound}} {
		_, readErr := service.Book(t.Context(), tc.id, library.Actor{})
		_, updateErr := service.UpdateBook(t.Context(), library.BookUpdate{ID: tc.id, BookInput: library.BookInput{Title: "本", Author: "著者"}}, cataloguer)
		deleteErr := service.DeleteBook(t.Context(), tc.id, cataloguer)
		for _, err := range []error{readErr, updateErr, deleteErr} {
			if !errors.Is(err, tc.want) {
				t.Errorf("id %d: %v; want %v", tc.id, err, tc.want)
			}
		}
	}
}

// TestDeleteProtectsActiveAndReturnedLoanHistory は貸出中・返却済み両方の履歴を削除から守る。
func TestDeleteProtectsActiveAndReturnedLoanHistory(t *testing.T) {
	for _, state := range []string{"active", "returned"} {
		t.Run(state, func(t *testing.T) {
			service, _ := newService(t)
			loan := loanInState(t, service, state)
			if err := service.DeleteBook(t.Context(), 1, cataloguer); !errors.Is(err, library.ErrBookReferenced) {
				t.Fatalf("delete book with %s loan: %v", state, err)
			}
			saved, err := service.Loan(t.Context(), loan.ID, cataloguer)
			if err != nil || saved.BookID != 1 {
				t.Fatalf("history lost: %#v %v", saved, err)
			}
		})
	}
}

// loanInState は指定状態の貸出fixtureを作成して返す。
func loanInState(t *testing.T, service *library.Service, state string) store.Loan {
	t.Helper()
	loan, err := service.BorrowBook(t.Context(), 1, cataloguer)
	if err != nil {
		t.Fatal(err)
	}
	if state == "returned" {
		loan, err = service.ReturnBook(t.Context(), loan.ID, cataloguer)
		if err != nil {
			t.Fatal(err)
		}
	}
	return loan
}

// TestUpdateBookPreservesLoanAndOwnership は書誌更新が貸出状態と他利用者への秘匿を保つことを確認する。
func TestUpdateBookPreservesLoanAndOwnership(t *testing.T) {
	service, _ := newService(t)
	loan := loanInState(t, service, "active")
	input := library.BookUpdate{ID: 1, BookInput: library.BookInput{Title: "修正した書名", Author: "修正した著者"}}
	book, err := service.UpdateBook(t.Context(), input, cataloguer)
	if err != nil || !book.IsBorrowed || book.MyLoanID != loan.ID {
		t.Fatalf("metadata edit changed active loan: %#v %v", book, err)
	}
	saved, err := service.Loan(t.Context(), loan.ID, cataloguer)
	want := loan
	want.Title = input.Title
	if err != nil || saved != want {
		t.Fatalf("metadata edit changed loan identity/state: %#v %v", saved, err)
	}
	otherBook, err := service.Book(t.Context(), 1, library.Actor{MemberID: "bob", CanBorrow: true})
	if err != nil || !otherBook.IsBorrowed || otherBook.MyLoanID != "" {
		t.Fatalf("shared book leaked owner link: %#v %v", otherBook, err)
	}
}

// TestDeleteAndBorrowOnIndependentConnectionsCannotBothSucceed は別connectionの競合で二重成功しないことを確認する。
func TestDeleteAndBorrowOnIndependentConnectionsCannotBothSucceed(t *testing.T) {
	service, path := newService(t)
	other, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, other) })
	borrower := library.New(other)
	for range 10 {
		book := createBook(t, service)
		start := make(chan struct{})
		borrowResult := make(chan error, 1)
		go func() {
			<-start
			_, err := borrower.BorrowBook(t.Context(), book.ID, cataloguer)
			borrowResult <- err
		}()
		close(start)
		deleteErr := service.DeleteBook(t.Context(), book.ID, cataloguer)
		borrowErr := <-borrowResult
		assertDeleteBorrowOutcome(t, deleteErr, borrowErr)
	}
}

// assertDeleteBorrowOutcome は削除・貸出競合で許可する成功とnot foundの組み合わせを検証する。
func assertDeleteBorrowOutcome(t *testing.T, deleteErr, borrowErr error) {
	t.Helper()
	if deleteErr == nil {
		if !errors.Is(borrowErr, library.ErrNotFound) {
			t.Fatalf("deleted book was borrowed: %v", borrowErr)
		}
		return
	}
	if !errors.Is(deleteErr, library.ErrBookReferenced) || borrowErr != nil {
		t.Fatalf("borrow/delete outcome: %v / %v", borrowErr, deleteErr)
	}
}
