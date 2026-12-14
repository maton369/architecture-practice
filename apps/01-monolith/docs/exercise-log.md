# 実装・技術検証の記録

日付2026-12-14。実施者はエージェント。本人の学習完了は未確認。

## 環境

Mac arm64、Go1.26.12、Docker Engine29.9.2/aarch64、Compose5.6.1。modernc.org/sqlite1.64.0、golangci-lint2.16.0、gitleaks8.30.1。app上限512MiB/CPU1/PID64。起動後の観測の一例は約7MiB/512MiB・CPU0%で、性能保証/ピーク負荷の計測ではない。他のDocker資源は停止・変更していない。

## 実装の進め方

1. 既存の01計画とTier1をrequirements/design/tasksへ具体化。貸出・返却・所有者・競合テストから着手。
2. Goの初回実行はtoolchain/依存未準備で失敗。repo内cacheへ切り替えて依存と検査toolを取得し、store/serviceとHTTPを実装・検証した。
3. 追加のrestore拒否テストで実際にRedを確認: `go test ./internal/store -run TestRestoreRejects -count=1` が「restore accepted an unrelated SQLite file」で失敗。
4. snapshotのintegrityだけでなくlibrary schema/versionを確認してからコピーするよう変更し、同テストとrace付き全テストがGreen。
5. セッション切替の再実行テストもRed（2 sessionが残る）を確認し、失効した旧sessionから再び新sessionを作らないよう、同じlock内で存在・期限を検査してGreen。
6. formatter/lintの指摘を修正し、フル検証を実施。ruleの緩和やdisableは使っていない。

Gitは未初期化で、Red/Greenのcommit履歴は作成していない。テスト・仕様・本記録が読む経路となる。

## 操作と観測

| 操作 | 観測 |
| --- | --- |
| Compose build/up | arm64のnonroot containerがhealthy。HTTPで2画面を取得 |
| make smoke | 貸出、他者GET/返却404、重複409、CSRF403、返却と再送、health204を確認 |
| make check | tidy差分なし、vet/lint0issues、race/shuffle tests、secret scan検出なし、依存方向検査、Tier補助7/7 |
| 並行要求 | 10要求と独立2DB接続の両方で有効貸出が1件のみ |
| 本2を貸出→down | HTTP endpointへの接続が失敗し、一括停止を確認 |
| up→inspect | books3/active_loans1、貸出が残る |
| down/backup→up/返却→inspect | active_loans0 |
| down/restore→up/inspect | active_loans1、snapshotの状態へ復元 |
| checkpoint/rollback | 正常image tagの保存と、buildなしの再起動手順を検証 |
| destroy | 当該container/volume/networkのlabel検索が空 |
| 再up | seedのbooks3/active_loans0へ戻る。最後は操作可能な01だけを起動 |

本人が実施する操作・図示・変更演習の結果は、この記録と区別して追記する。学習完了欄をエージェントが代理で合格にしない。

## 規約反映後の再検証

2026-12-14。CLAUDE→AGENTSの反映、可読性lintの強化と6件の修正、HTML/CSS整形を実施。整形には開発時だけNode v22.23.4/npm 12.2.1、Prettier 3.10.2とGo template plugin 0.0.15を使用する。Go runtime構成・2画面・業務ルールは維持する。

`make check`、rootのPython9試験・lint・整形・文書参照検査が合格。更新imageのbuild/upがhealthyとなり、`make smoke`も合格した。smokeが作った貸出は返却済みとなり履歴は残る。今回destroy/restoreで利用データを置き換えていない。

技術検証とは別に、本人の実操作・理解確認が残る。Tier 1総合完了とは判定しない。初期TDD履歴の証拠の限界も[品質記録](quality.md)へ追記した。

## 蔵書CRUD（2026-12-14）

1. 実DB/HTTPのCRUD試験を先に追加。`make test`はCRUD API未実装でコンパイル失敗、個別の`go test ./internal/web -run 'TestBook' -count=1`は`create: 404`、`read-only detail: 404`、`delete active history: 404`などで失敗。環境不足ではなく、追加機能がないことによるRed。
2. library/books.go、store/books.go、web/books.goと3画面目を実装。CRUD・入力・認可・履歴保護・競合・永続化試験がGreen。追加テストの複雑度違反もhelperと期待するLoan全体の比較で解消し、lintは緩めていない。
3. 検査ツール再取得後にgolangci-lintがexit137で即時終了。ディスク上の署名は検証成功。setupの実行ファイル直接上書きを、検証済みファイルのatomicな置換へ変更すると起動した。旧ファイルを開いたまま再installするPython試験をRed→Greenとし、既存9件と合わせ10件が成功。OSの保護設定・署名は変更していない。
4. `make check`がlint0・race・secret scanを含めて合格。down/upでデータを保持しつつ更新imageをbuildしてhealthy。`make smoke`で実HTTPの蔵書CRUD・見学者更新拒否・貸出履歴削除拒否・従来の貸出/返却が成功。CRUD用の一時蔵書は最後に削除、smokeの貸出は返却済みで履歴は残る。destroyやrestoreは実施していない。

本人による3画面の目視・操作・説明は未確認。今回の技術検証を本人の学習完了とは扱わない。

## 単一リポジトリのGit記録（2026-12-14）

ルートrepoに01の`go.sum`、整形用`package-lock.json`を含めてcommitし、publicな`maton369/architecture-practice`の`main`へpushした。したがってQ04のlockfile Git記録条件は完了。secret scanと除外対象の確認も実施済み。本人の画面操作・AIなしの説明と変更演習は引き続き未確認。
