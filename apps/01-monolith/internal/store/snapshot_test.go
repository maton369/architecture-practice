package store_test

import (
	"database/sql"
	"path/filepath"
	"testing"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
)

/*
バックアップが commit 済み状態を保持し、復元前の検証で無関係な SQLite ファイルを拒否することを確かめる。

Store.Backup と RestoreSnapshot を一時 directory の実 SQLite へ適用し、件数と復元後の状態を読む。
拒否時には現在の DB を保持することも確認する。launcher の停止確認や Docker volume の試験は別途行う。
*/

// TestSnapshotRestoresTheCommittedState はbackup時点の未返却貸出が復元後も維持されることを確認する。
func TestSnapshotRestoresTheCommittedState(t *testing.T) {
	directory := t.TempDir()
	path := filepath.Join(directory, "library.db")
	snapshot := filepath.Join(directory, "backup.sqlite")
	database, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	service := library.New(database)
	actor := library.Actor{MemberID: "alice", CanBorrow: true}
	loan, err := service.BorrowBook(t.Context(), 1, actor)
	if err != nil {
		t.Fatal(err)
	}
	if err := database.Backup(t.Context(), snapshot); err != nil {
		t.Fatal(err)
	}
	if _, err := service.ReturnBook(t.Context(), loan.ID, actor); err != nil {
		t.Fatal(err)
	}
	if err := database.Close(); err != nil {
		t.Fatal(err)
	}
	if err := store.RestoreSnapshot(t.Context(), path, snapshot); err != nil {
		t.Fatal(err)
	}
	restored, err := store.Open(t.Context(), path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, restored) })
	_, active, err := restored.Counts(t.Context())
	if err != nil || active != 1 {
		t.Fatalf("snapshot state: active=%d err=%v", active, err)
	}
}

// TestRestoreRejectsAnUnrelatedSQLiteFileWithoutReplacingTheLibrary は不正snapshot拒否後も元DBが保持されることを確認する。
func TestRestoreRejectsAnUnrelatedSQLiteFileWithoutReplacingTheLibrary(t *testing.T) {
	directory := t.TempDir()
	original := filepath.Join(directory, "library.db")
	other := filepath.Join(directory, "unrelated.sqlite")
	database, err := store.Open(t.Context(), original)
	if err != nil {
		t.Fatal(err)
	}
	if err := database.Close(); err != nil {
		t.Fatal(err)
	}
	unrelated, err := sql.Open("sqlite", other)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := unrelated.ExecContext(t.Context(), "CREATE TABLE unrelated(id INTEGER)"); err != nil {
		t.Fatal(err)
	}
	if err := unrelated.Close(); err != nil {
		t.Fatal(err)
	}
	if err := store.RestoreSnapshot(t.Context(), original, other); err == nil {
		t.Fatal("restore accepted an unrelated SQLite file")
	}
	reopened, err := store.Open(t.Context(), original)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { closeStore(t, reopened) })
	books, _, err := reopened.Counts(t.Context())
	if err != nil || books != 3 {
		t.Fatalf("original library changed: books=%d err=%v", books, err)
	}
}

// closeStore はtest cleanup時のclose failureをtest errorとして記録する。
func closeStore(t *testing.T, database *store.Store) {
	t.Helper()
	if err := database.Close(); err != nil {
		t.Error(err)
	}
}
