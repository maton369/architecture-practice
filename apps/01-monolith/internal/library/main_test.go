package library_test

import (
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

/*
このファイルはlibrary packageのテスト・Example・benchmarkに共通する一時領域を管理する。

TestMainがrunTestSuiteを呼び、m.Runの前に領域を作り、全実行後に削除して終了コードを返す。
各テストのDBは別directoryに置き、共有するのは親directoryだけにする。DB内容や実行順序は共有しない。

os.Exitの前に後始末を終える。通常のfixtureはtesting.TBのCleanupを優先し、他packageへTestMainを機械的に増やさない。
*/

var testDatabaseRoot string

// TestMain はpackage全体の一時領域を準備し、後始末後にm.Runの終了コードを返す。
func TestMain(m *testing.M) {
	os.Exit(runTestSuite(m.Run))
}

// runTestSuite は通常のtest失敗でも領域を削除し、後始末の失敗を成功へ読み替えない。
func runTestSuite(run func() int) int {
	root, err := os.MkdirTemp("", "library-suite-")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	previous := testDatabaseRoot
	testDatabaseRoot = root
	defer func() { testDatabaseRoot = previous }()
	code := run()
	if err := os.RemoveAll(root); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	return code
}

// TestSuiteCleansUpAndPreservesFailureCode は成功・失敗の両方で後始末が完了することを確認する。
func TestSuiteCleansUpAndPreservesFailureCode(t *testing.T) {
	for _, code := range []int{0, 7} {
		t.Run(fmt.Sprintf("exit_%d", code), func(t *testing.T) {
			previous := testDatabaseRoot
			var root string
			got := runTestSuite(func() int {
				root = testDatabaseRoot
				if err := os.WriteFile(filepath.Join(root, "fixture"), []byte("synthetic"), 0o600); err != nil {
					t.Error(err)
				}
				return code
			})
			if got != code || testDatabaseRoot != previous {
				t.Fatalf("exit/root changed: code=%d root=%q", got, testDatabaseRoot)
			}
			if _, err := os.Stat(root); !os.IsNotExist(err) {
				t.Fatalf("suite directory remains: %v", err)
			}
		})
	}
}
