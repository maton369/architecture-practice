package main

import (
	"errors"
	"fmt"
	"go/format"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

/*
このファイルは01で採用した実golangci-lint設定の拒否能力を検証する。

独立したGo moduleへ正常例・Helper欠落・Example出力欠落を渡し、終了コードとlinter名を見る。
設定文字列の存在だけを合格にせず、依存を持たない合成fixtureで実検査を行う。
*/

// TestTestConventionLintersRejectInvalidFixtures は実設定がHelperとExampleの欠落を拒否することを確認する。
func TestTestConventionLintersRejectInvalidFixtures(t *testing.T) {
	cases := []struct {
		name   string
		helper string
		output string
		want   string
	}{
		{"正常なhelperとexample", "t.Helper()", "// Output: 合成", ""},
		{"Helper欠落", "", "// Output: 合成", "thelper"},
		{"Example出力欠落", "t.Helper()", "", "testableexamples"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			directory := writeConventionFixture(t, tc.helper, tc.output)
			output, err := runConventionLint(t, directory)
			assertConventionLint(t, output, err, tc.want)
		})
	}
}

// assertConventionLint はtool起動の失敗と、指定ruleによる拒否を区別する。
func assertConventionLint(t *testing.T, output string, err error, want string) {
	t.Helper()
	if want == "" {
		if err != nil {
			t.Fatalf("valid fixture rejected: %v\n%s", err, output)
		}
		return
	}
	if exit, ok := errors.AsType[*exec.ExitError](err); !ok || exit.ExitCode() != 1 || !strings.Contains(output, want) {
		t.Fatalf("wanted %s rejection: %v\n%s", want, err, output)
	}
	if want == "thelper" {
		assertHelperDiagnostics(t, output)
	}
}

// assertHelperDiagnostics はT/B/TBの全helperが検査対象であることを確認する。
func assertHelperDiagnostics(t *testing.T, output string) {
	t.Helper()
	for _, name := range []string{"assertValue", "assertBenchmark", "assertGeneric"} {
		if !strings.Contains(output, name) {
			t.Errorf("helper not rejected: %s\n%s", name, output)
		}
	}
}

// writeConventionFixture はsourceを整形して、一時的な独立Go moduleへ書く。
func writeConventionFixture(t *testing.T, helper, output string) string {
	t.Helper()
	directory := t.TempDir()
	source, err := format.Source(fmt.Appendf(nil, `package fixture
import ("fmt"; "testing")
// Value は合成値を返す。
func Value() string { return "合成" }
// assertValue はcallerへ失敗位置を帰属させる。
func assertValue(t *testing.T) { %s; if Value() == "" { t.Fatal("empty") } }
// assertBenchmark はbenchmark callerへ失敗位置を帰属させる。
func assertBenchmark(b *testing.B) { %s; if Value() == "" { b.Fatal("empty") } }
// assertGeneric はTとBに共通するhelperの位置を補正する。
func assertGeneric(tb testing.TB) { %s; if Value() == "" { tb.Fatal("empty") } }
// TestValue はhelperを呼ぶ。
func TestValue(t *testing.T) { assertValue(t); assertGeneric(t) }
// BenchmarkValue はbenchmark helperを呼ぶ。
func BenchmarkValue(b *testing.B) { for b.Loop() { assertBenchmark(b) } }
// ExampleValue は実行可能なAPIの例を示す。
func ExampleValue() { fmt.Println(Value())
%s
}
`, helper, strings.ReplaceAll(helper, "t.", "b."), strings.ReplaceAll(helper, "t.", "tb."), output))
	if err != nil {
		t.Fatal(err)
	}
	for name, contents := range map[string][]byte{
		"go.mod":          []byte("module fixture\n\ngo 1.26.12\n"),
		"fixture_test.go": source,
	} {
		if err := os.WriteFile(filepath.Join(directory, name), contents, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	return directory
}

// runConventionLint は01の設定全体を使い、検査toolの失敗もcallerへ返す。
func runConventionLint(t *testing.T, directory string) (string, error) {
	t.Helper()
	binary, err := filepath.Abs("../../../.cache/tools/golangci-lint")
	if err != nil {
		t.Fatal(err)
	}
	configuration, err := filepath.Abs("../.golangci.yml")
	if err != nil {
		t.Fatal(err)
	}
	command := exec.CommandContext(t.Context(), binary, "run", "--config", configuration, "./...")
	command.Dir = directory
	output, err := command.CombinedOutput()
	return string(output), err
}
