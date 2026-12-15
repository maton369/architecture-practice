package web

import (
	"bytes"
	"html/template"
	"strings"
	"testing"

	"architecture-practice/01-monolith/internal/store"
)

/*
蔵書の保存値を HTML として解釈せず、テンプレート出力で escape することを検証する。

HTML として解釈される文字列を持つ view を組み立て、一覧と蔵書詳細の template 出力を直接確認する。
DB への保存や HTTP handler は通さず、browser や JavaScript も実行しない。
*/

// TestCatalogueAndBookEscapeStoredHTML は保存済みmarkupが両templateで実行可能HTMLにならないことを確認する。
func TestCatalogueAndBookEscapeStoredHTML(t *testing.T) {
	templates := template.Must(template.New("pages").Funcs(template.FuncMap{"jst": formatJST}).ParseFS(assets, "assets/*.html"))
	book := store.Book{ID: 1, Title: `<script>alert("stored")</script>`, Author: `<img src=x onerror=alert(1)>`}
	page := view{Books: []store.Book{book}, Book: book, CanManageBooks: true}
	for _, name := range []string{"catalogue", "book"} {
		var rendered bytes.Buffer
		if err := templates.ExecuteTemplate(&rendered, name, page); err != nil {
			t.Fatal(err)
		}
		html := rendered.String()
		if strings.Contains(html, "<script>") || strings.Contains(html, "<img src=x") || !strings.Contains(html, "&lt;script&gt;") {
			t.Fatalf("%s: stored title/author were rendered as HTML", name)
		}
	}
}
