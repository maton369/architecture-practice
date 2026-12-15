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

/*
このファイルは学習用 DB の snapshot 作成と、停止後の復元を担当する。

cmd/library の backup / restore mode から呼ばれ、HTTP には公開しない。restore 時に app が停止していることは
共通 launcher が先に確認する。ここでは snapshot の整合性と schema を確認してから DB の置換へ進む。

コピー途中の失敗で既存ファイルを壊さないよう、同じ directory 内の一時ファイルを経由して置換する。
検査はこの教材の schema との照合であり、任意のファイルの安全性や完全なデータ復旧を証明するものではない。
*/

// Backup は VACUUM INTO で整合性のある独立コピーを作り、指定先へ原子的に置き換える。
//
// コピーが完成するまで既存の snapshot は保持する。途中の SQL 失敗を成功として扱わない。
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
	// VACUUM INTO は既存ファイルへ出力できないため、確保した一時名だけを残す。
	if err := os.Remove(name); err != nil {
		return err
	}
	if _, err := s.db.ExecContext(ctx, "VACUUM INTO ?", name); err != nil {
		return fmt.Errorf("create snapshot: %w", err)
	}
	return os.Rename(name, path)
}

// RestoreSnapshot はアプリ停止中に、検証済みスナップショットで DB を置き換える。
//
// 起動中の DB と同じファイルを置き換えないよう、呼び出し側の launcher が停止を先に確認する。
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

// validateSnapshot は SQLite 整合性、schema version、図書館固有 schema を確認する。
//
// version 1 と蔵書・貸出の必須列を確認する。全業務ルールや固定 fixture の完全一致までは検証しない。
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

// replaceFromSnapshot はcopyをsyncしてから一時fileをDB pathへ原子的に置き換える。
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
	// 同じ directory の完成済みファイルへ置き換え、copy の途中状態を現行 DB として見せない。
	return os.Rename(target.Name(), databasePath)
}
