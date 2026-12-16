package library_test

import (
	"fmt"
	"testing"

	"architecture-practice/01-monolith/internal/library"
)

/*
このファイルはlibrary.Service.Booksから実SQLiteへ進む一覧取得の費用を計測する。

DB作成と追加fixtureはb.Loopの前、削除はCleanupへ置く。3冊と30冊の固定条件で
ns/op・B/op・allocs/opを記録し、raceやcoverageを有効にした値と比較しない。
PC・CPU割当て・cacheの影響を受ける観測値であり、性能保証やarchitecture間の順位付けには使わない。
*/

// BenchmarkServiceBooks は冊数ごとの一覧取得を反復し、戻り件数も確認する。
func BenchmarkServiceBooks(b *testing.B) {
	for _, count := range []int{3, 30} {
		b.Run(fmt.Sprintf("books_%d", count), func(b *testing.B) {
			service := benchmarkCatalogue(b, count)
			b.ReportAllocs()
			for b.Loop() {
				books, err := service.Books(b.Context(), cataloguer)
				if err != nil || len(books) != count {
					b.Fatalf("catalogue count=%d err=%v", len(books), err)
				}
			}
		})
	}
}

// benchmarkCatalogue は計測前に必要件数だけの独立DBを作る。
func benchmarkCatalogue(b *testing.B, count int) *library.Service {
	b.Helper()
	service, _ := newService(b)
	for index := 3; index < count; index++ {
		_, err := service.CreateBook(b.Context(), library.BookInput{Title: fmt.Sprintf("合成本%d", index), Author: "合成著者"}, cataloguer)
		if err != nil {
			b.Fatal(err)
		}
	}
	return service
}
