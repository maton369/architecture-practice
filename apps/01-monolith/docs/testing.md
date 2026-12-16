# Goのテストを読む・書く・計測する

2026-12-16のユーザー指定を01で実践する。アプリの業務仕様・DB schema・認可は変えない。環境構築と検査はDockerで行い、同時に起動・検査する教材は1つとする。

## 読む順番

1. `internal/library/books_test.go`: 不正な入力を名前付きのtableと`t.Run`に並べる。各caseの独立DBで、作成/更新の拒否と保存値が変わらないことを確認する。
2. `internal/library/service_test.go`: `newService(testing.TB)`は`tb.Helper()`で失敗位置をcallerへ帰属させ、DBを作り、Cleanupでclose→directory削除の順に後始末する。TとBから同じfixture契約を使う。
3. `internal/library/example_test.go`: 実SQLiteへ貸出→返却→再送し、公開APIの契約を`Output:`で検証する。乱数IDや現在時刻を期待値へ固定しない。
4. `internal/library/main_test.go`: TestMainはpackage単位。共有するのは一時親directoryだけで、DB・利用者状態を共有しない。`runTestSuite`の試験は終了コード0/7の両方で後始末を確認する。
5. `internal/library/benchmark_test.go`: 3冊/30冊の一覧取得を、同じ条件で繰り返す。`b.Loop()`の前にfixtureを準備し、`b.ReportAllocs()`で割当ても記録する。
6. `scripts/test_conventions_test.go`: 実golangci-lintへ正常例/不正例を渡し、thelper・testableexamplesの拒否を確かめる。

```mermaid
sequenceDiagram
    participant G as go test
    participant M as TestMain
    participant R as runTestSuite
    participant T as Test / Example / Benchmark
    G->>M: packageの試験を開始
    M->>R: m.Runを渡す
    R->>R: 一時親directoryを作る
    R->>T: m.Runで各試験を実行
    T->>T: 独立DBで操作する
    T->>T: Cleanupでcloseして個別領域を消す
    T-->>R: 成功/失敗の終了コード
    R->>R: 親directoryを削除
    R-->>M: 終了コード
    M-->>G: os.Exit
```

普通のテストには`t.Cleanup()`を優先する。TestMainを全packageへ強制しない。通常の失敗では終了コードを維持するが、強制終了・process crash・panic等による後始末の保証にはしない。`os.Exit`より後のdeferは実行されないので、後始末はexitの前に完了させる。

環境と保存先の判断は[ADR 0003](adr/0003-container-tests.md)に記録する。

## 実行と成果物

```sh
cd apps/01-monolith
make setup
make test       # race + shuffle + atomic coverage。Exampleも通常testに含む
make coverage   # 同じ計測を単独で実行する場合
make bench      # race/coverageを付けず、100ms × 3回ずつ記録
make check      # 型相当のvet、lint、整形、試験、coverage、bench、ER、共通検査
```

`test`と`coverage`は同じ経路なので続けて実行する必要はない。実行後に`.build/reports/`へ生成される`coverage.out`はGoのstatement coverage、`coverage.txt`は関数別と全体の集計、`coverage.html`は未通過箇所を読む静的HTML、`benchmark.txt`は計測値である。成果物はGitへ入れず、CIでは`01-go-test-reports`として7日間保存する。ダウンロードしたHTMLをホストbrowser自動化で開かない。

今回のprofileはcoverpkg未指定で、各package自身のtestを計測する。別packageのtestからの呼出しも合算する計測は、`-coverpkg=./...`を付けた別の条件として比較する。Go標準のcoverageは分岐網羅率ではない。百分率が高くても、貸出の一意性・履歴保護・所有者境界・再送安全性は個別に試験する。閾値は現段階では追加しない。未通過のmain/エラー経路は残件として説明し、除外指定や無意味な呼出しで率を増やさない。

benchmarkはns/op・B/op・allocs/opと件数、Go版、OS/arch、CPU条件を一緒に読む。dev containerは2CPU/2GiBで、runtimeのcapacity測定ではない。CPU負荷やcacheが違う計測はそのまま比較しない。CIで実行失敗は拒否するが、時間の数値は合否条件にしない。厳密な比較が必要になった場合だけ、同条件で反復してbenchstat等を検討する。

## 自力で試す

- 不正入力のtableへ「書名200文字は成功、201文字は拒否」の対を追加し、case名だけで失敗位置を追えるようにする。
- `newService`やbenchmark helperからHelper呼出しを削り、lintがthelperで拒否することを確認して戻す。
- Exampleの出力を1箇所変え、go testが不一致を検出することを確認して戻す。Output行を消す場合はtestableexamplesが拒否する。
- catalogueの取得列や条件を変更するときは、正常/拒否のtestを先に書く。coverage.htmlで処理経路を確かめ、同条件のbenchmarkで前後の費用を読む。
- TestMainの後始末とexitの順序、DB closeのCleanup順序を説明する。自動検査の成功を本人の理解確認の代わりにしない。

根拠: 使用版Go 1.26.12の`testing`と[公式testing](https://pkg.go.dev/testing)、[subtests](https://go.dev/blog/subtests)、[実行可能なExamples](https://go.dev/blog/examples)、[golangci-lint 2.16.0の設定](https://github.com/golangci/golangci-lint/blob/v2.16.0/.golangci.reference.yml)。
