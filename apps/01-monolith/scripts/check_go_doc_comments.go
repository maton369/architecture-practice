package main

import (
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

/*
01-monolithの保守対象Goファイルを解析し、名前付き宣言のdoc commentを検査する。
*/

// violation は宣言コメントの規約違反とソース位置を表す。
type violation struct {
	path       string
	line       int
	identifier string
	reason     string
}

// namedDeclaration はcomment検査に必要なGo宣言情報をまとめる。
type namedDeclaration struct {
	path       string
	identifier string
	position   token.Pos
	comments   *ast.CommentGroup
}

// main はGo宣言コメントの検査結果を出力し、違反時に失敗する。
func main() {
	violations, err := checkTree(".")
	if err != nil {
		fmt.Fprintf(os.Stderr, "Go documentation check: %v\n", err)
		os.Exit(1)
	}

	for _, issue := range violations {
		fmt.Fprintf(os.Stderr, "%s:%d: %s: %s\n", issue.path, issue.line, issue.identifier, issue.reason)
	}
	if len(violations) > 0 {
		os.Exit(1)
	}
}

// checkTree はroot以下の保守対象Goファイルに含まれる宣言を検査する。
func checkTree(root string) ([]violation, error) {
	var violations []violation
	err := filepath.WalkDir(root, func(path string, entry fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		fileViolations, err := inspectPath(root, path, entry)
		if err != nil {
			return err
		}
		violations = append(violations, fileViolations...)
		return nil
	})
	if err != nil {
		return nil, err
	}

	sort.Slice(violations, func(left, right int) bool {
		if violations[left].path != violations[right].path {
			return violations[left].path < violations[right].path
		}
		if violations[left].line != violations[right].line {
			return violations[left].line < violations[right].line
		}
		return violations[left].identifier < violations[right].identifier
	})
	return violations, nil
}

// inspectPath はdirectory除外規則を適用し、対象Go fileだけを検査する。
func inspectPath(root, path string, entry fs.DirEntry) ([]violation, error) {
	if entry.IsDir() {
		if path != root && shouldSkipDirectory(entry.Name()) {
			return nil, filepath.SkipDir
		}
		return nil, nil
	}
	if filepath.Ext(path) != ".go" {
		return nil, nil
	}

	return checkGoFile(root, path)
}

// checkGoFile は生成物を除くGo fileを読み込み、root相対pathで検査する。
func checkGoFile(root, path string) ([]violation, error) {
	source, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read Go file %s: %w", path, err)
	}
	if isGeneratedSource(source) {
		return nil, nil
	}

	relativePath, err := filepath.Rel(root, path)
	if err != nil {
		return nil, fmt.Errorf("make path relative for %s: %w", path, err)
	}
	filename := filepath.ToSlash(relativePath)
	violations, err := checkSource(filename, string(source))
	if err != nil {
		return nil, fmt.Errorf("parse Go file %s: %w", filename, err)
	}
	return violations, nil
}

// checkSource は1つのGoソース内の関数と型のdoc commentを検査する。
func checkSource(filename, source string) ([]violation, error) {
	fileSet := token.NewFileSet()
	file, err := parser.ParseFile(fileSet, filename, source, parser.ParseComments|parser.AllErrors)
	if err != nil {
		return nil, err
	}

	var violations []violation
	for _, declaration := range file.Decls {
		switch declaration := declaration.(type) {
		case *ast.FuncDecl:
			issue := checkFunctionDeclaration(filename, declaration, fileSet)
			if issue != nil {
				violations = append(violations, *issue)
			}
		case *ast.GenDecl:
			violations = append(violations, checkTypeDeclarations(filename, declaration, fileSet)...)
		}
	}
	return violations, nil
}

// checkFunctionDeclaration は名前付きfunctionまたはmethodのcommentを検査する。
func checkFunctionDeclaration(filename string, function *ast.FuncDecl, fileSet *token.FileSet) *violation {
	return checkDeclarationComment(namedDeclaration{
		path:       filename,
		identifier: function.Name.Name,
		position:   function.Name.Pos(),
		comments:   function.Doc,
	}, fileSet)
}

// checkTypeDeclarations はtype group内の各named typeを個別に検査する。
func checkTypeDeclarations(filename string, declaration *ast.GenDecl, fileSet *token.FileSet) []violation {
	if declaration.Tok != token.TYPE {
		return nil
	}

	var violations []violation
	for _, spec := range declaration.Specs {
		typeSpec, ok := spec.(*ast.TypeSpec)
		if !ok {
			continue
		}
		comments := typeSpec.Doc
		if comments == nil && len(declaration.Specs) == 1 {
			comments = declaration.Doc
		}
		issue := checkDeclarationComment(namedDeclaration{
			path:       filename,
			identifier: typeSpec.Name.Name,
			position:   typeSpec.Name.Pos(),
			comments:   comments,
		}, fileSet)
		if issue != nil {
			violations = append(violations, *issue)
		}
	}
	return violations
}

// checkDeclarationComment はdoc commentの存在と識別子名の先頭一致を確認する。
func checkDeclarationComment(declaration namedDeclaration, fileSet *token.FileSet) *violation {
	reason := "documentation comment must begin with the declaration identifier"
	if declaration.comments == nil {
		reason = "missing documentation comment"
	} else {
		words := strings.Fields(declaration.comments.Text())
		if len(words) > 0 && words[0] == declaration.identifier {
			return nil
		}
	}

	return &violation{
		path:       declaration.path,
		line:       fileSet.Position(declaration.position).Line,
		identifier: declaration.identifier,
		reason:     reason,
	}
}

// isGeneratedSource はGoの生成ファイル標識が先頭10行にあるかを判定する。
func isGeneratedSource(source []byte) bool {
	for _, line := range strings.SplitN(string(source), "\n", 11) {
		line = strings.TrimSpace(line)
		if strings.HasPrefix(line, "// Code generated ") && strings.HasSuffix(line, " DO NOT EDIT.") {
			return true
		}
	}
	return false
}

// shouldSkipDirectory は生成物、依存物、VCS、tool cacheのdirectoryを除外する。
func shouldSkipDirectory(name string) bool {
	switch name {
	case ".build", ".cache", ".git", ".pytest_cache", ".ruff_cache", ".tox",
		".venv", "__pycache__", "build", "dist", "node_modules", "target", "vendor", "venv":
		return true
	default:
		return false
	}
}
