package main

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	_ "modernc.org/sqlite"

	"architecture-practice/01-monolith/internal/store"
)

const generatedERDiagram = "# schema.sqlite\n\n## Relations\n\n```mermaid\nerDiagram\n" +
	"\"loans\" }o--|| \"books\" : \"FOREIGN KEY (book_id)\"\n" +
	"\"books\" {\n  INTEGER id\n  TEXT title\n  TEXT author\n}\n" +
	"\"loans\" {\n  TEXT id\n  INTEGER book_id FK\n  TEXT member_id\n  TEXT borrowed_at\n  TEXT returned_at\n}\n```\n"

/*
schema文書生成器がmigrationを適用した出力と読み取り専用の差分検査を行うことを検証する。

生成器へ失敗する opener / tbls を渡す試験と、実 migration を使う試験を分けている。
生成物の欠落・余分なファイル・差分を検出し、check 失敗や生成途中の失敗でも既存文書を保持する。
副作用は test の一時 directory に限定し、実サービスや学習用 DB を用意しない。
*/

// TestTblsCommandReportsMissingBinary はtool未導入を成功扱いせず、実行時の原因を保持する。
func TestTblsCommandReportsMissingBinary(t *testing.T) {
	root := t.TempDir()
	err := runTblsCommand(t.Context(), tblsCommandOptions{
		binary: filepath.Join(root, "missing-tbls"), appRoot: root,
		dsn: "sqlite://unused", outputPath: filepath.Join(root, "generated"),
	})
	if !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("missing binary error = %v; want file not found", err)
	}
}

// TestTblsCommandReportsNonzeroExit はMac/Linuxのfalseを使い、子processの異常終了を保持する。
func TestTblsCommandReportsNonzeroExit(t *testing.T) {
	binary, err := exec.LookPath("false")
	if err != nil {
		t.Fatal(err)
	}
	root := t.TempDir()
	err = runTblsCommand(t.Context(), tblsCommandOptions{
		binary: binary, appRoot: root, dsn: "sqlite://unused", outputPath: filepath.Join(root, "generated"),
	})
	var exitError *exec.ExitError
	if !errors.As(err, &exitError) || exitError.ExitCode() == 0 {
		t.Fatalf("subprocess error = %v; want nonzero exit", err)
	}
}

// TestGeneratorWritesAndChecksMigratedSchema は生成物を更新し、一致検査が成功することを確かめる。
func TestGeneratorWritesAndChecksMigratedSchema(t *testing.T) {
	appRoot := t.TempDir()
	cacheDirectory := filepath.Join(appRoot, ".cache")
	if err := os.Mkdir(cacheDirectory, 0o700); err != nil {
		t.Fatal(err)
	}
	docsPath := filepath.Join(appRoot, "docs", "schema")
	observedDatabasePaths := make([]string, 0, 2)
	runTbls := func(ctx context.Context, options tblsCommandOptions) error {
		if options.binary != "tbls-test" {
			return fmt.Errorf("unexpected tbls binary %q", options.binary)
		}
		databasePath, err := assertMigrationSchema(ctx, options.dsn)
		if err != nil {
			return err
		}
		observedDatabasePaths = append(observedDatabasePaths, databasePath)
		return writeGeneratedSchemaDocs(options.outputPath, generatedERDiagram)
	}
	generator := schemaDocsGenerator{
		appRoot:      appRoot,
		docsPath:     docsPath,
		tblsPath:     "tbls-test",
		openDatabase: store.Open,
		runTbls:      runTbls,
	}

	assertGeneratorModesSucceed(t, generator, modeGenerate, modeCheck)
	assertTwoTemporaryDatabasesRemoved(t, observedDatabasePaths)
	if err := assertGeneratedDocs(docsPath, generatedERDiagram); err != nil {
		t.Fatal(err)
	}
	if err := assertDirectoryEmpty(cacheDirectory); err != nil {
		t.Fatal(err)
	}
}

// TestGeneratorCheckLeavesStaleDocsUnchanged は差分検査が生成物を書き換えないことを確かめる。
func TestGeneratorCheckLeavesStaleDocsUnchanged(t *testing.T) {
	appRoot := t.TempDir()
	cacheDirectory := filepath.Join(appRoot, ".cache")
	if err := os.Mkdir(cacheDirectory, 0o700); err != nil {
		t.Fatal(err)
	}
	docsPath := filepath.Join(appRoot, "docs", "schema")
	if err := os.MkdirAll(docsPath, 0o700); err != nil {
		t.Fatal(err)
	}
	committedPath := filepath.Join(docsPath, "README.md")
	if err := os.WriteFile(committedPath, []byte("stale schema\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	generator := schemaDocsGenerator{
		appRoot:      appRoot,
		docsPath:     docsPath,
		tblsPath:     "tbls-test",
		openDatabase: store.Open,
		runTbls: func(_ context.Context, options tblsCommandOptions) error {
			return writeGeneratedSchemaDocs(options.outputPath, generatedERDiagram)
		},
	}

	err := generator.run(context.Background(), modeCheck)
	if err == nil || !strings.Contains(err.Error(), "make erd") {
		t.Fatalf("check error = %v, want regeneration guidance", err)
	}
	if contents, err := os.ReadFile(committedPath); err != nil {
		t.Fatal(err)
	} else if string(contents) != "stale schema\n" {
		t.Fatalf("check mode changed committed output: %q", contents)
	}
	if err := assertDirectoryEmpty(cacheDirectory); err != nil {
		t.Fatal(err)
	}
}

// TestGeneratorFailurePreservesExistingDocs は生成失敗時に既存schema文書を保持する。
func TestGeneratorFailurePreservesExistingDocs(t *testing.T) {
	appRoot := t.TempDir()
	cacheDirectory := filepath.Join(appRoot, ".cache")
	if err := os.Mkdir(cacheDirectory, 0o700); err != nil {
		t.Fatal(err)
	}
	docsPath := filepath.Join(appRoot, "docs", "schema")
	if err := os.MkdirAll(docsPath, 0o700); err != nil {
		t.Fatal(err)
	}
	committedPath := filepath.Join(docsPath, "README.md")
	if err := os.WriteFile(committedPath, []byte("existing schema\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	generator := schemaDocsGenerator{
		appRoot:      appRoot,
		docsPath:     docsPath,
		tblsPath:     "tbls-test",
		openDatabase: store.Open,
		runTbls: func(context.Context, tblsCommandOptions) error {
			return errors.New("tbls process failed")
		},
	}

	if err := generator.run(context.Background(), modeGenerate); err == nil {
		t.Fatal("generation unexpectedly succeeded")
	}
	if contents, err := os.ReadFile(committedPath); err != nil {
		t.Fatal(err)
	} else if string(contents) != "existing schema\n" {
		t.Fatalf("failed generation changed committed output: %q", contents)
	}
	if err := assertDirectoryEmpty(cacheDirectory); err != nil {
		t.Fatal(err)
	}
}

// TestGeneratorReportsMigrationFailureAndCleansTemporaryData はmigration失敗を隠さず一時fileを消す。
func TestGeneratorReportsMigrationFailureAndCleansTemporaryData(t *testing.T) {
	appRoot := t.TempDir()
	cacheDirectory := filepath.Join(appRoot, ".cache")
	if err := os.Mkdir(cacheDirectory, 0o700); err != nil {
		t.Fatal(err)
	}
	generator := schemaDocsGenerator{
		appRoot:  appRoot,
		docsPath: filepath.Join(appRoot, "docs", "schema"),
		openDatabase: func(context.Context, string) (*store.Store, error) {
			return nil, errors.New("migration failed")
		},
		runTbls: func(context.Context, tblsCommandOptions) error {
			t.Fatal("tbls ran after migration failed")
			return errors.New("tbls ran after migration failed")
		},
	}

	err := generator.run(context.Background(), modeGenerate)
	if err == nil || !strings.Contains(err.Error(), "migration failed") {
		t.Fatalf("migration error = %v, want migration failure", err)
	}
	if err := assertDirectoryEmpty(cacheDirectory); err != nil {
		t.Fatal(err)
	}
}

// TestCompareDirectoriesDetectsMissingExtraAndChangedFiles は生成出力の全種類の差分を検出する。
func TestCompareDirectoriesDetectsMissingExtraAndChangedFiles(t *testing.T) {
	tests := []struct {
		name        string
		expected    map[string]string
		actual      map[string]string
		wantMessage string
	}{
		{
			name:        "missing",
			expected:    map[string]string{"README.md": "schema"},
			actual:      map[string]string{},
			wantMessage: "README.md",
		},
		{
			name:        "extra",
			expected:    map[string]string{},
			actual:      map[string]string{"table.md": "schema"},
			wantMessage: "table.md",
		},
		{
			name:        "changed",
			expected:    map[string]string{"README.md": "old"},
			actual:      map[string]string{"README.md": "new"},
			wantMessage: "README.md",
		},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			expectedPath := writeTestFiles(t, test.expected)
			actualPath := writeTestFiles(t, test.actual)

			err := compareDirectories(expectedPath, actualPath)
			if err == nil || !strings.Contains(err.Error(), test.wantMessage) {
				t.Fatalf("compare error = %v, want message containing %q", err, test.wantMessage)
			}
		})
	}
}

// TestCompareDirectoriesAcceptsIdenticalFiles は同じ内容と相対pathを成功扱いする。
func TestCompareDirectoriesAcceptsIdenticalFiles(t *testing.T) {
	files := map[string]string{"README.md": "schema", "tables/books.md": "book"}
	expectedPath := writeTestFiles(t, files)
	actualPath := writeTestFiles(t, files)

	if err := compareDirectories(expectedPath, actualPath); err != nil {
		t.Fatalf("compare identical generated files: %v", err)
	}
}

// TestValidateGeneratedOutputRequiresERDiagram はentity・列・外部キー関係の存在を検査する。
func TestValidateGeneratedOutputRequiresERDiagram(t *testing.T) {
	files := map[string][]byte{
		"README.md": []byte(generatedERDiagram),
		"books.md":  []byte("table details"),
		"loans.md":  []byte("table details"),
	}
	if err := validateGeneratedOutput(files); err != nil {
		t.Fatalf("validate ER diagram: %v", err)
	}

	files["README.md"] = []byte(strings.ReplaceAll(
		generatedERDiagram,
		`"loans" }o--|| "books"`,
		`"loans" }o--|| "other"`,
	))
	if err := validateGeneratedOutput(files); err == nil {
		t.Fatal("ER diagram without the books relationship unexpectedly passed")
	}
}

// assertGeneratorModesSucceed は指定された生成modeがすべて成功することを確かめる。
func assertGeneratorModesSucceed(t *testing.T, generator schemaDocsGenerator, modes ...runMode) {
	t.Helper()
	for _, selectedMode := range modes {
		if err := generator.run(context.Background(), selectedMode); err != nil {
			t.Fatalf("run schema generator in %s mode: %v", selectedMode, err)
		}
	}
}

// assertTwoTemporaryDatabasesRemoved は各modeが別DBを使い、一時fileを削除したことを確かめる。
func assertTwoTemporaryDatabasesRemoved(t *testing.T, databasePaths []string) {
	t.Helper()
	if len(databasePaths) != 2 || databasePaths[0] == databasePaths[1] {
		t.Fatalf("migration databases were not isolated: %v", databasePaths)
	}
	for _, databasePath := range databasePaths {
		if _, err := os.Stat(databasePath); !errors.Is(err, os.ErrNotExist) {
			t.Errorf("temporary database %q remains after generation: %v", databasePath, err)
		}
	}
}

// assertMigrationSchema はmigration適用後のSQLite DBに業務schemaがあることを確かめる。
func assertMigrationSchema(ctx context.Context, dsn string) (string, error) {
	databasePath := strings.TrimPrefix(dsn, "sqlite://")
	database, err := sql.Open("sqlite", databasePath)
	if err != nil {
		return "", fmt.Errorf("open migration database: %w", err)
	}
	defer func() { _ = database.Close() }()

	for _, tableName := range []string{"books", "loans", "schema_migrations"} {
		var actualName string
		if err := database.QueryRowContext(ctx,
			"SELECT name FROM sqlite_master WHERE type='table' AND name=?",
			tableName,
		).Scan(&actualName); err != nil {
			return "", fmt.Errorf("find migrated table %s: %w", tableName, err)
		}
	}
	var foreignKeyCount int
	if err := database.QueryRowContext(ctx, "SELECT COUNT(*) FROM pragma_foreign_key_list('loans')").Scan(&foreignKeyCount); err != nil {
		return "", fmt.Errorf("read loan foreign keys: %w", err)
	}
	if foreignKeyCount != 1 {
		return "", fmt.Errorf("loans foreign key count = %d, want 1", foreignKeyCount)
	}
	return databasePath, nil
}

// assertGeneratedDocs はschema文書の内容とファイル一式を確かめる。
func assertGeneratedDocs(directory, expectedReadme string) error {
	expectedFiles := map[string]string{
		"README.md": expectedReadme,
		"books.md":  "table details\n",
		"loans.md":  "table details\n",
	}
	for name, expectedContents := range expectedFiles {
		contents, err := os.ReadFile(filepath.Join(directory, name))
		if err != nil {
			return err
		}
		if string(contents) != expectedContents {
			return fmt.Errorf("generated %s = %q, want %q", name, contents, expectedContents)
		}
	}
	entries, err := os.ReadDir(directory)
	if err != nil {
		return err
	}
	if len(entries) != len(expectedFiles) {
		return fmt.Errorf("generated schema files = %v, want %v", entries, expectedFiles)
	}
	return nil
}

// writeGeneratedSchemaDocs はtbls生成結果を模したschema文書をtest出力へ書く。
func writeGeneratedSchemaDocs(outputPath, readme string) error {
	if err := os.MkdirAll(outputPath, 0o700); err != nil {
		return err
	}
	files := map[string]string{
		"README.md": readme,
		"books.md":  "table details\n",
		"loans.md":  "table details\n",
	}
	for name, contents := range files {
		if err := os.WriteFile(filepath.Join(outputPath, name), []byte(contents), 0o600); err != nil {
			return err
		}
	}
	return nil
}

// assertDirectoryEmpty は一時生成物がcleanupされたことを確認する。
func assertDirectoryEmpty(directory string) error {
	entries, err := os.ReadDir(directory)
	if err != nil {
		return err
	}
	if len(entries) != 0 {
		return fmt.Errorf("temporary files remain in %s: %v", directory, entries)
	}
	return nil
}

// writeTestFiles は相対pathと内容を持つtest用directoryを作成する。
func writeTestFiles(t *testing.T, files map[string]string) string {
	t.Helper()
	directory := t.TempDir()
	for name, contents := range files {
		path := filepath.Join(directory, name)
		if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(path, []byte(contents), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	return directory
}
