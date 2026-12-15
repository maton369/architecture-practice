package main

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"

	"architecture-practice/01-monolith/internal/store"
)

/*
このファイルは migration から ER 図・schema 文書を作る開発用コマンドの入口。

Makefile の erd / erd-check から呼ばれ、store.Open で一時 SQLite に実 migration を適用してから
固定版の tbls に渡す。図を手書きで更新せず、アプリが作る schema と文書の対応を保つ。

生成結果を検査してから generate mode で docs/schema を置換する。check mode は既存文書と比較するだけで
追跡対象の文書を書き換えない。どちらも一時ファイルを片付け、教材の稼働 DB には接続しない。
*/

// runMode はschema文書を生成するか、既存の生成物と比較するかを表す。
type runMode string

const (
	modeGenerate     runMode = "generate"
	modeCheck        runMode = "check"
	docsRelativePath         = "docs/schema"
)

// tblsCommandOptions はtbls実行に必要なローカル環境と出力先をまとめる。
type tblsCommandOptions struct {
	binary     string
	appRoot    string
	dsn        string
	outputPath string
}

// tblsCommand は指定されたSQLite DBからschema文書を生成する。
type tblsCommand func(context.Context, tblsCommandOptions) error

// schemaDocsGenerator はmigration適用とtbls実行をまとめ、生成または差分検査を行う。
type schemaDocsGenerator struct {
	appRoot      string
	docsPath     string
	tblsPath     string
	openDatabase func(context.Context, string) (*store.Store, error)
	runTbls      tblsCommand
}

// main は実行モードを選び、schema文書の生成または差分検査を実行する。
func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: go run ./cmd/schema-docs <generate|check>")
		os.Exit(2)
	}
	appRoot, err := os.Getwd()
	if err != nil {
		fmt.Fprintf(os.Stderr, "find app directory: %v\n", err)
		os.Exit(1)
	}
	tblsPath, err := exec.LookPath("tbls")
	if err != nil {
		fmt.Fprintln(os.Stderr, "tbls is not installed; run make setup")
		os.Exit(1)
	}

	generator := schemaDocsGenerator{
		appRoot:      appRoot,
		docsPath:     filepath.Join(appRoot, docsRelativePath),
		tblsPath:     tblsPath,
		openDatabase: store.Open,
		runTbls:      runTblsCommand,
	}
	if err := generator.run(context.Background(), runMode(os.Args[1])); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

// run は一時 DB に migration を適用し、生成物の更新または読み取り専用の差分検査を行う。
//
// mode と依存を検査してから生成する。生成失敗では現在の docs を置換せず、
// 後片付けも失敗した場合は処理の失敗と一緒に呼出元へ残す。
func (g schemaDocsGenerator) run(ctx context.Context, selectedMode runMode) (runErr error) {
	if err := g.validateConfiguration(selectedMode); err != nil {
		return err
	}
	tempPath, err := createTemporarySchemaDirectory(g.appRoot)
	if err != nil {
		return err
	}
	defer func() {
		if cleanupErr := os.RemoveAll(tempPath); cleanupErr != nil {
			runErr = errors.Join(runErr, fmt.Errorf("remove temporary schema directory: %w", cleanupErr))
		}
	}()

	generatedPath := filepath.Join(tempPath, "generated")
	if err := g.generateDocumentation(ctx, generatedPath, tempPath); err != nil {
		return err
	}

	switch selectedMode {
	case modeGenerate:
		if err := replaceDirectory(generatedPath, g.docsPath, tempPath); err != nil {
			return fmt.Errorf("replace generated schema documentation: %w", err)
		}
	case modeCheck:
		if err := compareDirectories(generatedPath, g.docsPath); err != nil {
			return fmt.Errorf("%w; run make erd to regenerate", err)
		}
	}
	return nil
}

// validateConfiguration は実行前にmodeと依存処理の設定漏れを検出する。
func (g schemaDocsGenerator) validateConfiguration(selectedMode runMode) error {
	if selectedMode != modeGenerate && selectedMode != modeCheck {
		return fmt.Errorf("unknown schema documentation mode %q", selectedMode)
	}
	if g.runTbls == nil {
		return errors.New("tbls command is not configured")
	}
	if g.openDatabase == nil {
		return errors.New("schema database opener is not configured")
	}
	return nil
}

// createTemporarySchemaDirectory はmigration用DBとtbls出力を置く一時directoryを作成する。
func createTemporarySchemaDirectory(appRoot string) (string, error) {
	cachePath := filepath.Join(appRoot, ".cache")
	if err := os.MkdirAll(cachePath, 0o700); err != nil {
		return "", fmt.Errorf("create temporary cache directory: %w", err)
	}
	tempPath, err := os.MkdirTemp(cachePath, "schema-docs-")
	if err != nil {
		return "", fmt.Errorf("create temporary schema directory: %w", err)
	}
	return tempPath, nil
}

// generateDocumentation はmigrationを適用したDBからtbls文書を作成し、内容を検証する。
func (g schemaDocsGenerator) generateDocumentation(ctx context.Context, generatedPath, tempPath string) error {
	databasePath := filepath.Join(tempPath, "schema.sqlite")
	database, err := g.openDatabase(ctx, databasePath)
	if err != nil {
		return fmt.Errorf("apply application migrations: %w", err)
	}
	if err := database.Close(); err != nil {
		return fmt.Errorf("close temporary schema database: %w", err)
	}

	options := tblsCommandOptions{
		binary:     g.tblsPath,
		appRoot:    g.appRoot,
		dsn:        "sqlite://" + filepath.ToSlash(databasePath),
		outputPath: generatedPath,
	}
	if err := g.runTbls(ctx, options); err != nil {
		return fmt.Errorf("generate schema documentation: %w", err)
	}
	generatedFiles, err := readGeneratedFiles(generatedPath)
	if err != nil {
		return fmt.Errorf("read generated schema documentation: %w", err)
	}
	if len(generatedFiles) == 0 {
		return fmt.Errorf("tbls produced no schema documentation in %s", generatedPath)
	}
	if err := validateGeneratedOutput(generatedFiles); err != nil {
		return fmt.Errorf("validate generated schema documentation: %w", err)
	}
	return nil
}

// runTblsCommand はローカルSQLite DBを渡してtblsを実行する。
func runTblsCommand(ctx context.Context, options tblsCommandOptions) error {
	command := exec.CommandContext(
		ctx,
		options.binary,
		"doc",
		options.dsn,
		options.outputPath,
		"--sort",
		"--er-format",
		"mermaid",
	)
	command.Dir = options.appRoot
	output, err := command.CombinedOutput()
	if err != nil {
		return fmt.Errorf("tbls doc exited with %w: %s", err, strings.TrimSpace(string(output)))
	}
	return nil
}

// compareDirectories はファイル名順に比較し、最初の欠落・余分・内容差分を報告する。
func compareDirectories(generatedPath, committedPath string) error {
	generated, err := readGeneratedFiles(generatedPath)
	if err != nil {
		return err
	}
	committed, err := readGeneratedFiles(committedPath)
	if err != nil {
		if errors.Is(err, fs.ErrNotExist) {
			return fmt.Errorf("generated documentation directory is missing: %s", committedPath)
		}
		return err
	}

	generatedNames := sortedFileNames(generated)
	committedNames := sortedFileNames(committed)
	for _, name := range generatedNames {
		committedContents, exists := committed[name]
		if !exists {
			return fmt.Errorf("generated file is missing from committed docs: %s", name)
		}
		if !bytes.Equal(generated[name], committedContents) {
			return fmt.Errorf("generated file is stale: %s", name)
		}
	}
	for _, name := range committedNames {
		if _, exists := generated[name]; !exists {
			return fmt.Errorf("unexpected committed generated file: %s", name)
		}
	}
	return nil
}

// readGeneratedFiles は相対pathごとに通常fileを読み、symlink等の出力を拒否する。
func readGeneratedFiles(directory string) (map[string][]byte, error) {
	files := make(map[string][]byte)
	err := filepath.WalkDir(directory, func(path string, entry fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() {
			return nil
		}
		if !entry.Type().IsRegular() {
			return fmt.Errorf("generated output contains a non-regular file: %s", path)
		}
		relativePath, err := filepath.Rel(directory, path)
		if err != nil {
			return fmt.Errorf("resolve generated file path: %w", err)
		}
		contents, err := os.ReadFile(path)
		if err != nil {
			return fmt.Errorf("read generated file %s: %w", relativePath, err)
		}
		files[filepath.ToSlash(relativePath)] = contents
		return nil
	})
	if err != nil {
		return nil, fmt.Errorf("walk generated schema directory %s: %w", directory, err)
	}
	return files, nil
}

// sortedFileNames は差分検査と診断の順序を一定にするため、相対file名を整列する。
func sortedFileNames(files map[string][]byte) []string {
	names := make([]string, 0, len(files))
	for name := range files {
		names = append(names, name)
	}
	slices.Sort(names)
	return names
}

// validateGeneratedOutput は01の生成文書に業務entity・列・外部キー関係が含まれることを検査する。
func validateGeneratedOutput(files map[string][]byte) error {
	for _, requiredFile := range []string{"README.md", "books.md", "loans.md"} {
		if _, exists := files[requiredFile]; !exists {
			return fmt.Errorf("required generated schema file is missing: %s", requiredFile)
		}
	}
	readme := string(files["README.md"])
	for _, requiredContent := range []string{
		"```mermaid",
		"erDiagram",
		`"loans" }o--|| "books"`,
		"FOREIGN KEY (book_id)",
		"INTEGER book_id FK",
		"TEXT title",
		"TEXT author",
	} {
		if !strings.Contains(readme, requiredContent) {
			return fmt.Errorf("generated ER diagram is missing %q", requiredContent)
		}
	}
	return nil
}

// replaceDirectory は完成した生成物だけを配置し、配置失敗時には退避した既存文書を復元する。
// 既存文書の退避と新文書の配置は別々のrenameであり、無停止のatomic切替は保証しない。
func replaceDirectory(generatedPath, committedPath, tempPath string) error {
	if err := os.MkdirAll(filepath.Dir(committedPath), 0o700); err != nil {
		return fmt.Errorf("create generated documentation parent: %w", err)
	}
	backupPath := filepath.Join(tempPath, "previous-schema-docs")
	_, statErr := os.Lstat(committedPath)
	hasPrevious := statErr == nil
	if statErr != nil && !errors.Is(statErr, fs.ErrNotExist) {
		return fmt.Errorf("inspect existing generated documentation: %w", statErr)
	}
	if hasPrevious {
		if err := os.Rename(committedPath, backupPath); err != nil {
			return fmt.Errorf("preserve existing generated documentation: %w", err)
		}
	}
	if err := os.Rename(generatedPath, committedPath); err != nil {
		if hasPrevious {
			restoreErr := os.Rename(backupPath, committedPath)
			return errors.Join(
				fmt.Errorf("install generated documentation: %w", err),
				wrapIfNotNil("restore previous generated documentation", restoreErr),
			)
		}
		return fmt.Errorf("install generated documentation: %w", err)
	}
	if hasPrevious {
		if err := os.RemoveAll(backupPath); err != nil {
			return fmt.Errorf("remove previous generated documentation: %w", err)
		}
	}
	return nil
}

// wrapIfNotNil はerrorがある場合だけ文脈を付け、成功時のnilを維持する。
func wrapIfNotNil(message string, err error) error {
	if err == nil {
		return nil
	}
	return fmt.Errorf("%s: %w", message, err)
}
