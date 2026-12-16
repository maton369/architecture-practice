package library_test

import (
	"context"
	"fmt"
	"os"
	"path/filepath"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

/*
このファイルは公開されたService APIの使い方を、実行できる出力付きのExampleにする。

TestMainの親領域に専用DBを作り、HTTPを使わず貸出→返却→再送の順に呼ぶ。
乱数IDや現在時刻は出力へ含めず、返却時刻が再送で変わらないという契約を示す。
Exampleにはtesting.Tがないため、準備・後始末の失敗はpanicでテスト失敗として伝える。
*/

// ExampleService_BorrowBook は貸出と返却再送の契約を固定出力で確認する。
func ExampleService_BorrowBook() {
	ctx := context.Background()
	directory, err := os.MkdirTemp(testDatabaseRoot, "example-")
	if err != nil {
		panic(err)
	}
	defer func() {
		if err := os.RemoveAll(directory); err != nil {
			panic(err)
		}
	}()
	database, err := store.Open(ctx, filepath.Join(directory, "library.db"))
	if err != nil {
		panic(err)
	}
	defer func() {
		if err := database.Close(); err != nil {
			panic(err)
		}
	}()
	service := library.New(database)
	actor := library.Actor{MemberID: "alice", CanBorrow: true}
	loan, err := service.BorrowBook(ctx, 1, actor)
	if err != nil {
		panic(err)
	}
	returned, err := service.ReturnBook(ctx, loan.ID, actor)
	if err != nil {
		panic(err)
	}
	again, err := service.ReturnBook(ctx, loan.ID, actor)
	if err != nil {
		panic(err)
	}
	fmt.Println("貸出:", loan.Title)
	fmt.Println("返却済み:", returned.ReturnedAt != "")
	fmt.Println("再送で時刻不変:", again.ReturnedAt == returned.ReturnedAt)
	// Output:
	// 貸出: 小さな図書館の設計
	// 返却済み: true
	// 再送で時刻不変: true
}
