package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
)

// Backup はVACUUM INTOで整合したsnapshotを作り、指定pathだけを置き換える。
// 一時ファイルを同じdirectoryに置き、完成したcopyをrenameして公開する。
func (s *Store) Backup(ctx context.Context, path string) error {
	temporary, err := os.CreateTemp(filepath.Dir(path), "snapshot-*.sqlite")
	if err != nil {
		return err
	}
	name := temporary.Name()
	if err := temporary.Close(); err != nil {
		return err
	}
	defer func() { _ = os.Remove(name) }()
	if err := os.Remove(name); err != nil {
		return err
	}
	if _, err := s.db.ExecContext(ctx, "VACUUM INTO ?", name); err != nil {
		return fmt.Errorf("create snapshot: %w", err)
	}
	return os.Rename(name, path)
}

// RestoreSnapshot はsnapshotを検証してからdatabase fileを置き換える。
// 呼び出し側は、同じdatabaseを使うapplicationが停止済みであることを保証する。
func RestoreSnapshot(ctx context.Context, databasePath, snapshotPath string) (restoreErr error) {
	snapshot, err := sql.Open("sqlite", "file:"+filepath.ToSlash(snapshotPath)+"?mode=ro")
	if err != nil {
		return err
	}
	defer func() { restoreErr = errors.Join(restoreErr, snapshot.Close()) }()
	if err := validateSnapshot(ctx, snapshot); err != nil {
		return err
	}
	return replaceFromSnapshot(databasePath, snapshotPath)
}

// validateSnapshot はSQLite整合性、schema version、library tableの読み取り可能性を確認する。
func validateSnapshot(ctx context.Context, snapshot *sql.DB) error {
	var integrity string
	if err := snapshot.QueryRowContext(ctx, "PRAGMA integrity_check").Scan(&integrity); err != nil {
		return fmt.Errorf("validate snapshot: %w", err)
	}
	if integrity != "ok" {
		return errors.New("snapshot integrity check failed")
	}
	var version int
	if err := snapshot.QueryRowContext(ctx, "SELECT COUNT(*) FROM schema_migrations WHERE version=1").Scan(&version); err != nil {
		return fmt.Errorf("snapshot is not a library database: %w", err)
	}
	if version != 1 {
		return errors.New("unsupported library snapshot version")
	}
	var books, loans int
	if err := snapshot.QueryRowContext(ctx, "SELECT (SELECT COUNT(title) FROM books),(SELECT COUNT(member_id) FROM loans)").Scan(&books, &loans); err != nil {
		return fmt.Errorf("snapshot library schema is invalid: %w", err)
	}
	return nil
}

// replaceFromSnapshot はdatabaseと同じdirectoryに同期済みcopyを作ってからrenameする。
func replaceFromSnapshot(databasePath, snapshotPath string) (restoreErr error) {
	source, err := os.Open(snapshotPath)
	if err != nil {
		return err
	}
	defer func() { restoreErr = errors.Join(restoreErr, source.Close()) }()
	target, err := os.CreateTemp(filepath.Dir(databasePath), "restore-*.sqlite")
	if err != nil {
		return err
	}
	defer func() { _ = os.Remove(target.Name()) }()
	if _, err := io.Copy(target, source); err != nil {
		return errors.Join(err, target.Close())
	}
	if err := target.Sync(); err != nil {
		return errors.Join(err, target.Close())
	}
	if err := target.Close(); err != nil {
		return err
	}
	return os.Rename(target.Name(), databasePath)
}
