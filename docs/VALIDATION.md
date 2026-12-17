# 作成物の検証記録

確認日2026-12-14。対象は計画文書、Terraform資源定義、ローカル検査スクリプト。当初の計画作成時にはアプリとAWS環境は作成していなかった。01の実装後の結果は末尾に追記。AWSは未作成のまま。

## 実施した検証

- `python3 scripts/check_plan.py`: 全25計画の11項目、各3図、全体/比較表からの参照、相対リンク、空白・fence、Terraform root対応、host/disk所有・有向edge・図の一致、設定境界、時間とLambda参考費用の算術を検査。
- `python3 -m unittest discover -s scripts -p 'test_plan_checks.py'`: 公開ingress、IMDSv2の無効化、非暗号化disk、S3の無条件削除を持ち込む変更を検査が拒否する試験と、現在の設定が契約を満たす試験。
- `python3 -m compileall -q scripts`: 検査スクリプトの構文検査。
- `ruff check scripts` と `ruff format --check scripts`: Pythonのlint・整形検査。既存環境のruffで警告・エラーなし。規約はルートのruff.tomlに記載。
- Terraform定義はAWS providerの公開resource仕様を参照し、実行設定なしで作成。実アカウント情報・秘密・artifactを埋め込んでいない。

検査実装は失敗するテスト（検査module未実装）を確認してから追加し、上記5試験が通ることを確認した。構造検査はHCLの完全な構文/型検査ではなく、重要な設定境界の補助検査。

## 未検証と理由

| 項目 | 状態・理由・残作業 |
| --- | --- |
| Terraform fmt/validate/test | terraformはtfenv shimだけが見つかり、本体versionが未選択。`TFENV_AUTO_INSTALL=false terraform version`と`terraform fmt -check -recursive`はversion解決失敗。依存導入は禁止範囲のためinstall/initはしない。将来本体/providerを用意して全root・両moduleを検証 |
| tflint | 実行環境なし。将来組込みterraformルールでlintし警告も解消 |
| provider lockfile | initしていないため未作成。将来実際のprovider hashで固定 |
| Mermaid表示 | テキスト/fence確認のみ。rendererでの実描画は未実施。browser操作は最新AGENTS.mdに従い、UI画面の確認と図の描画確認を区別 |
| 外部URL全件 | 検索・主要資料の取得は実施、全リンクのHTTP健全性は未検査 |
| EC2/EBS東京単価 | 参考集計値は調査済み、公式SKUとの照合は未完了。実行前に再見積もり。Lambda/S3/Logs/転送は公式地域別Price Listを取得 |
| アプリ型・lint・テスト | アプリコード/依存/設定は今回作っていない。tsc/ESLint/Go/Javaの検証は実装時 |
| M4/16GBでの実測 | メモリ予算・arm64構成の計画のみ。実行アプリがないため未測定 |
| AWS資源の作成・動作 | 未実施。Terraform定義はAMI/runtime配備を含まず、applyだけではアプリは動かない |
| 人間の理解 | 本人のCode Tour・変更・説明を実施していないため未確認 |

実装・依存導入・AWS作成へ進まず、計画と参照定義の作成までで終了する。将来の検査コマンドと入力は[Terraform README](../infra/terraform/README.md)を参照。

## Tier 1目標の追加

全25個別計画とPLAN/COMMON/COMPARISON/ADRに、Tier 1の実装目標と共通基準への参照を追加した。文書更新に既存の構造・リンク検査、Pythonのlint・整形・構文検査、既存5試験を適用する。品質基準の記載確認とアプリの達成確認を区別する。

アプリは存在しないため、アプリに対するquality-tierの静的検査、secret scan、主要導線・ASVS適用項目・復旧確認は未実施。全アプリのTier 1判定は未達のまま。これらは実装時に各アプリ単位で実行し、Q01〜Q09の証拠を残す。Terraformの未検証事項も継続する。

## 01の実装と実行検証（2026-12-14）

01の指示後、Goの図書館モノリスとCompose起動を実装。型/vet/lint/race、secret scan、Tier補助7/7、実HTTP操作と所有者拒否、保持/backup/restore/rollback/destroy/seed再生成を検証した。詳細は[01品質記録](../apps/01-monolith/docs/quality.md)と[実験記録](../apps/01-monolith/docs/exercise-log.md)。

rootの起動管理に、全教材1つずつの稼働を確認する排他と4件の試験を追加した。既存5件と合わせてPythonの9試験を実行。本人の理解、UIの目視・自動描画、UI screenshotは未確認。TerraformとAWSの未実施事項は継続する。

## CLAUDE規約の反映とTier 1再確認（2026-12-14）

rootと01にAGENTS.mdを用意し、共通規約とTier/stackを反映した。由来・機械検査・判断が必要な項目は[CODING_STANDARDS.md](CODING_STANDARDS.md)にまとめた。ホーム配下の設定は変更していない。

Goに関数長・複雑度・引数数などの検査を追加した際の6件の違反を修正し、HTML/CSSを固定版Prettierで整形。AGENTS/CLAUDE metadataの一致も検査する。`make check`は整形・tidy・vet・lint 0件・race/shuffle test・secret scan・依存方向・Tier補助7/7を通過した。補助7/7はコミットの実在などを検証しない。

更新版をDockerでbuildし、healthyを確認。実HTTPの貸出、他利用者GET/返却の拒否、重複拒否、CSRF拒否、返却/再送、healthのsmokeを再実行して合格した。既存のDBを削除する検証は繰り返していない。rootの計画検査、Python lint/整形/構文、9試験、教材文書の参照検査も合格。

01の総合判定は未完了。lockfileを含む単一リポジトリのcommit/pushは完了したが、本人の操作・理解は未確認。初期実装すべてのTDD履歴を証明する記録もなく、環境不足による失敗を業務上のRedとは扱わない。詳細は[01品質記録](../apps/01-monolith/docs/quality.md)。AWS/Terraformとブラウザー描画の未検証事項も継続する。

## 01の蔵書CRUD追加（2026-12-14）

利用者の追加指示に基づき、3画面で蔵書の登録・参照・編集・削除を実装。schemaとruntime依存は追加していない。実装前のHTTP404をRedとして記録し、実DBの入力・認可・履歴保護・独立DB接続間の競合を含めてGreenを確認した。[仕様](../apps/01-monolith/docs/spec/requirements.md)、[Code Tour](../apps/01-monolith/docs/code-tour.md)、[ADR](../apps/01-monolith/docs/adr/0002-book-crud.md)、READMEの構成previewも更新。

`make check`が整形・vet/lint0・race・secret scan・依存・Tier補助7/7を通過し、更新imageのDocker build/upがhealthy、実HTTP smokeでCRUDと従来の導線が合格。既存データをresetするdestroy/restoreは使っていない。静的検査ツールの再installは直接上書きからatomic置換へ修正し、回帰試験を追加。rootはPython10試験・ruff・文書参照・計画検査が合格。Gitコミット・本人の理解・描画確認・Terraform/AWSの未達/未検証は継続する。

## SaaS機能計画の拡張（2026-12-14）

承認された全25教材tenant-aware方針に基づき、COMMON/TENANCY/CAPABILITIES、PLAN、25個別計画、出典台帳を更新した。25行の対応表と依頼されたpattern inventoryを静的検査へ追加し、各計画の共通resource・tenant契約参照、tenant-awareな§4、G01〜G06演習、正常/失敗演習を検証する。01のtenant未実装状態と、10のreplica構成、12のquota/cache invalidation、15の生成snapshot撤収、18のイベント正本とCRUD相当、20のrun record撤収、22の2 tenant条件も検査対象に含めた。

検査結果:

- `python3 scripts/check_plan.py`: 44 Markdown文書、25個別計画、24 host topology＋1 Lambda root、161 HCLファイルの構造検査に合格。
- `python3 -m unittest discover -s scripts`: 16件成功。新規の計画検査負例では、project row/pattern/tenant演習/22の単一tenant表現/01のtenant未実装表示の欠落を拒否する。
- `ruff check scripts`、`ruff format --check scripts`、`python3 -m compileall -q scripts`、`git diff --check`: 合格。
- 既知の矛盾（10/12/15/18/20/22）を個別計画と対応表へ反映し、root READMEから機能対応表と共通tenant契約への導線を追加した。

この検証は計画・設定の構造確認であり、25アプリの実装やTier 1達成を意味しない。01も今回の全25 tenant要件は未実装。マークダウン上のMermaidは実rendererで描画未確認。Terraform fmt/validate/test/tflint、外部URL全件HTTP確認、AWS資源の作成・実行、各アプリの`make check`は未実施（計画変更のみのためアプリ検査は対象外）。本人によるCode Tour・変更・理解も未確認のまま。

今回更新した25教材の所要時間は再見積もりしていない。PLAN.mdにある125〜197時間等は拡張前の参考値として扱い、01のtenant実装を測定してから更新する。SOURCES.mdには参照時点と資料の適用範囲を記録し、取得時に404だったNetflixの記事は根拠に含めていない。

## ER図・コメント検査とCIのコミット準備（2026-12-15）

一時引継ぎメモを読み、元の未コミット変更を保持したまま隔離worktreeで内容を分類した。既存PR #1の5コミットは保持し、その先へ計画更新、コメント/検査tooling、ER図生成、CI修正を分けて追加する。一時メモは指示どおり削除し、共有Skills・アプリ実行データ・AWSは変更していない。

- `make -C apps/01-monolith check`: Go vet/lint 0件、race/shuffle、ER同期、gitleaks、Go/Python AST、Python31試験、Ruff、依存方向、repository baseline、Tier補助7/7が合格。元の作業ツリーと隔離worktreeの両方で確認した。
- `make erd`を2回実行してbyte単位で一致。隔離worktreeで生成物を意図的に古くすると、実tblsを使った`erd-check`が失敗し、古いfileを書き換えない。復元後は合格。
- `actionlint v1.7.12`、5 specの検査、計画・文書参照、`git diff --check`が合格。Playwright helperは`node --check`による構文確認だけで、host browserを実行していない。
- LinuxのGitleaks asset名をamd64から公式のx64へ対応し、負例→修正後の試験を確認。個人homeのSkillなしでもrepository内Tier checkerと追加baselineを実行する。コメント・秘密対策・workflow設定の欠落は負例で拒否する。
- 未分類Go packageを拒否する境界検査へschema-docsと標準libraryだけを使うscriptsを登録した。formatter漏れ、重複CSS comment、生成器commentの誤ったatomic保証も修正した。
- secret hookはSQLの主キー・外部キーを誤検知した。生成物とgeneratorにある既知の行だけをpathと全文の正規表現で限定し、一般的なfile除外や検査無効化は使わない。秘密鍵headerの合成fixtureは引き続き拒否する。

当該コミット準備時はHosted CI未確認だった。PR更新後、head `bfce11ce66316fb5ab78b7a627317192f58f12fa`の[run 49459962662](https://github.com/maton369/architecture-practice/actions/runs/49459962662)がcompleted/successとなり、検査jobとPR-only no-op jobの両方を確認した。ローカル検査をGitHub Actions合格の代わりにはしていない。01の新tenant baselineと本人のQ01/Q09確認は未完了で、02の実装・AWS/deploy・Terraform実行には着手しない。

## 2026-12-16: 01の範囲確定と02の継続実装

ユーザーの「01はシンプルのままでいい」という指示で、01は追加tenant要件の遡及実装から外す。既存の所有者/role認可・整合性の検査は維持し、tenant分離を実装済みと偽らない。COMMON/TENANCY/CAPABILITIES/PLAN/QUALITY_TIER1と計画spec・01個別計画に明記した。上記の「01のtenant実装を測定」等は判断変更前の記録であり、現在の見積もりは02の実測を起点にする。

02の最小機能の対応とUI改善、63試験・共通48試験の成功は[品質記録](../apps/02-layered/docs/quality.md#共通必須機能の対応)へ集約する。本人の理解、他教材の実装、Terraform本体の検証、AWS配備は確認済みとしない。

## 2026-12-17: 03のRust実装とログイン契約

ユーザーが承認した要件・設計・実装順序を、追加選択のRust＋Axum＋rusqliteへ対応させた。商品・在庫・注文の公開crate APIと同じSQLite Tx、実passwordログイン/店舗/役割、CRUD相当と検索/filter/sort/pageを実装した。[03品質記録](../apps/03-modular-monolith/docs/quality.md)に実行結果、[自己監査](../apps/03-modular-monolith/docs/security-audit.md)に規約/ASVSの選別、[一時MCPのUI/UX操作](../apps/03-modular-monolith/docs/ui-ux-review.md)に観測・改善・限界を集約する。

Docker runtimeの構築/公開health/smoke/checkpoint/down/backup/restore/rollback/destroy/reseedを確認した。TTY設定した使い捨て4アカウントがrestoreで0へ戻り、削除後に53商品/5注文が再生成された。03は停止済み、通常volumeは未初期化の合成fixtureだけである。本人の演習・理解、Terraform本体のfmt/validate/mock test/tflint、AWS配備は未確認/未実施を維持する。

03〜25の共通ローカルログイン契約はCOMMONへ集約し、23計画の参照欠落を検出する負例と検査を追加した。04以降のアプリは実装していない。Rust規約/AST/実compiler/CIの設定追加と、実行成功の証拠を分けて扱う。

## 2026-12-17: 03の事業設定とSDD段階判断の委任

[03の文具卸サンプル](../apps/03-modular-monolith/docs/discovery/README.md)へGTM6手順・13図・市場と採算の仮定を追加した。実市場/顧客の実証は0件で、learning-sampleの形式/計算を検査し、事業用modeが拒否することを確認した。既存MVPとの対応を付け、追加機能は0と判断した。

ユーザー指示により、段階ごとの確認待ちをagentの自律レビューへ置き換える[委任運用](SDD_WORKFLOW.md)をAGENTSへ反映した。spec/ADR/検査、本人の理解確認、AWS等の明示承認、toolの承認機構は区別する。Dockerのmake checkと文書参照/spec検査は成功。具体的な件数と未確認は[03品質記録](../apps/03-modular-monolith/docs/quality.md)へ集約した。

## 2026-12-17: 03の代替調査と事業判断の補足

無料の公式公開資料3件から競合の料金/用途を確認し、[簡易事業計画](../apps/03-modular-monolith/docs/discovery/business-brief.md)に販売/検証の順序と採算未達への条件をまとめた。市場/価格/獲得/継続の自社入力は引き続き仮定で、LTV/CAC=2.3904を未達として維持。学習は続行、商用化と広告は保留と判断した。顧客への連絡・有料調査・広告・実販売は行っていない。

Dockerのmake checkとsample図/採算・CAC閾値・文書参照/spec検査は成功。実行コードやインフラの変更はなく、今回の検証範囲と件数は[03品質記録](../apps/03-modular-monolith/docs/quality.md)へ記録した。

## 2026-12-17: SQL規約と03への適用

[SQL規約](SQL_STANDARDS.md)へ書式・命名・責務/判断コメント・制約・適用履歴の扱いを集約した。SQLFluffのSQLite方言をDocker内に固定し、03のmake check/formatと既存CIへ接続した。整形前の違反検出、整形後の成功、構文不備とinline抑制の拒否を確認。03の初期DDLはSQL tokenと実SQLite metadata・版番号が変更前後で一致し、02のdigest付きmigrationとDBデータは変更していない。

make check、文書参照/spec、git diff --checkが成功。Rust 42・doctest 5・補助Python 5・共通Python 51試験、型/lint/整形/SQL/ER/secret scan等の結果と検査の限界は[03品質記録](../apps/03-modular-monolith/docs/quality.md)に記録した。本人の理解とhosted CIをローカル検査で代用しない。
