# 03 品質と検証範囲

2026-12-17。品質目標はTier 1。実装・Docker runtimeの運用確認を実施した。計測結果を下記へ記録し、hosted CIは本変更PRのChecksで追跡する。本人の操作/理解は別の確認として扱う。

| 条件 | 実装・実施した証拠 | 現在の判定 |
|---|---|---|
| Q01 構築/起動/停止/削除 | 固定Rust/Docker、単一product launcher、runtime health/inspect/checkpoint/down/backup/restore | agentが起動/保持/復旧/destroy後再seedを確認。本人の実行は未確認 |
| Q02 最小機能/整合性 | core/実SQLite/identity/商品在庫/注文のTDD。独立2接続の在庫1、reserve後故障、取消し上限、snapshot/key/100商品cap | 最終Docker checkの42試験成功（別途doctest 5件） |
| Q03 role/tenant | opaque Actor、全所有SQLのtenant条件/複合key。A→B専用IDの全HTTP変更で404とDB bytes不変、viewer更新403 | 実入口とDBで確認 |
| Q04 秘密/build/Git | 固定tool/image digest、Cargo.lock、Argon2id/PHC、TTY初期化、秘密を出さないerror/log | local secret scan成功。commit/hosted CIは本変更PRで追跡 |
| Q05 型/lint/境界 | rustfmt/cargo check/Clippy/Cargo警告、Rustdoc AST、依存/所有SQL、実compilerのprivate import/Scope寿命 | 最終Docker check成功。設定の存在だけでは判定しない |
| Q06 Web防御 | Origin/CSRF/8KiB/strict UTF8/unknown拒否、KDF計数、XSS escape、timeout/上限 | HTTP・KDF・一時MCPで確認。[自己監査](security-audit.md) |
| Q07 故障/復旧 | read-only HTTP503/DB不変、flag停止でも再送/取消し維持、正常imageとDB復旧を分離 | read-only/flag試験とruntimeのpublished health＋専用CLI smoke成功 |
| Q08 再生成/backup | 全データは合成。SQLite backup API、restore前のschema/integrity/FK検証 | runtimeで4アカウント設定→restoreで0へ復帰、destroy後53商品/5注文を再生成 |
| Q09 人が理解できる教材 | [Code Tour](code-tour.md)、[図](architecture.md)、[ER](schema/erd.md)、[調査手順](debugging.md)、[演習](exercises.md)、[実施記録](exercise-log.md) | 資料を作成。本人の操作・説明・AIなし変更は未確認 |
| Q10 言語標準の説明 | crate/moduleは//!、公開/private/test/helperの日本語Rustdoc、missing_docs＋syn AST、コメント/SQLの拒否fixture | 検査成功と説明の意味/人の理解を分ける |

## 実行結果の扱い

最終Docker checkはrustfmt/cargo check/Clippy（警告0）・Rustdoc AST/所有SQL・実compiler正例/負例・42試験・doctest 5件・補助Python 2件・ER同期・gitleaks・Tier補助7/7が成功。共通計画/metadata/Python documentation・Python 51試験・Ruff lint/整形も成功した。過去のGo試作をRustの成功件数へ混ぜない。ignoredのui_review_serverは手動MCP用で、通常nextestでは意図的に除外し、[UI証拠](ui-review-evidence.json)と[レビュー](ui-ux-review.md)を別記する。

## リソース・コスト・限界

Docker Linux/arm64でruntimeの初回build・起動・healthを確認した。待機中のdocker statsは3.312MiB/768MiB、CPU 0.00%。これは単一時点のidle値で、KDF中のpeak/本番負荷や方式間性能の証拠ではない。devは1536MiB/1 CPU/build jobs1。OS/Docker VMやimage buildの余裕は別に必要。

AWS資源の作成/配備と課金サービスは使っていない。AWS図と既存Terraformは参照定義。Terraform本体のfmt/validate/mock test/tflint、一般公開HTTPS、分散Tx/HA、本番負荷、完全なASVS/a11y適合、独立レビュー、本人の学習完了は未確認/対象外を区別する。Mermaidは構造検査の範囲で、全renderer表示を保証しない。

## Docker runtimeの実行証拠

`make build/up/inspect/smoke/checkpoint/down/backup`を実行した。通常DBは53商品/5注文/初期化0アカウント。`make init-auth`のTTY非表示入力で使い捨ての4アカウントを設定し、inspectの初期化件数4を確認後、restoreで0へ戻ることを確認した。password/hashの値は出力していない。`make rollback`から再度healthy/専用smokeが成功した。

続けて03だけをdestroyし、volume削除後のupで53商品/5注文/初期化0アカウントが再生成され、smokeが成功した。最後にdownし、03のruntime/browser/検証用DBは稼働していない。通常volumeには再生成した未初期化の合成fixtureだけを残す。無関係なMySQLは変更していない。

代表benchmarkは実SQLiteの注文＋取消し100回でtotal 587ms、mean 5877μs。fixture/KDFを計測外へ置いた単発の平均で、安定した分布・方式間比較・本番の性能目標ではない。`.build/reports/benchmark.txt`へ保存し、Gitには追加しない。

LLVMのLCOV line coverageはworkspace全体1839/2233行（82.36%）、codecheck/testファイルを除いた本番用Rustファイル1635/1929行（84.76%）。`cargo llvm-cov nextest --workspace --locked --offline --lcov --output-path .build/reports/coverage.lcov`の結果で、doctest/MCP/CLI runtimeの操作はこの比率に含めない。未通過のCLI設定/起動分岐等も分母へ含め、100%やbranch coverage達成とは呼ばない。`.build/reports/coverage.lcov`はGit除外、CIではreport artifactとして保存する。Rustdocの`cargo doc --workspace --no-deps --locked --offline`も成功した。

初回commit準備時点ではhosted CIは未実施。本変更PRのChecksと本文へheadに対応する実行結果を残し、ローカル成功で代用しない。独立した第三者レビューと人間の理解は未確認。

## 事業設定とSDD委任の補足（2026-12-17）

実装の[PR #18](https://github.com/maton369/architecture-practice/pull/18)は[CI全4ジョブ成功](https://github.com/maton369/architecture-practice/actions/runs/50026923295)後にマージ済み。初回commit準備時点の未実施という上の記録と区別する。

追加指示により[文具卸の事業仮説](discovery/README.md)をlearning-sampleとして補足し、[SDDの委任運用](../../../docs/SDD_WORKFLOW.md)を記録した。実行コード・DB schema・依存・インフラに変更はない。13図の形式/根拠と市場/採算をDocker内で再計算し、事業用modeでは拒否されることも確認。文書参照/specとmake checkが成功し、Rust 42・doctest 5・補助Python 2・共通Python 51試験、型/lint/整形/ER/secret scanを確認した。今回のcoverage/benchmark・browser操作・runtime再構築は新たに実施していない。

この文書変更のhosted CIは変更PRのChecksで別に確認する。agentのSDD判断は本人の理解や顧客の実証を代行しない。

## 簡易事業計画の追加確認（2026-12-17）

[Issue #21](https://github.com/maton369/architecture-practice/issues/21)で公式公開資料3件と[事業判断](discovery/business-brief.md)を補足した。既存の市場/採算の入力は不変。Docker内のsample図/採算、DecimalによるCAC閾値、文書参照/specとmake checkが成功した。Rust 42・doctest 5・補助Python 2・共通Python 51試験、型/lint/整形/ER/secret scanを再確認。実行コード・schema・依存・インフラは変更していない。

商用化/広告の保留と学習上の続行を分けた。今回の顧客面談/申込/購入は0件。coverage/benchmark・browser操作・runtime構築はローカルで再実施していない。hosted CIは変更PRのheadに対するChecksで追跡する。

## SQLの可読性規約と検査（2026-12-17）

[Issue #23](https://github.com/maton369/architecture-practice/issues/23)に対応し、[SQL規約](../../../docs/SQL_STANDARDS.md)、rootの.sqlfluff、固定SQLFluff 4.6.1、Dockerのsql-check/sql-formatを追加した。make checkと既存CIからmigration/生成DDLをlintする。整形前の2ファイルで空白・行長違反を検出後、03のSQLを整形して日本語の責務/判断コメントを補足し、生成DDLを更新した。01/02のmigrationは変更していない。

変更前後のSQL code token、実SQLiteの5テーブルの列/FK/index metadata、user_version=1が一致した。実DBデータへの適用・削除・初期化は行っていない。git-secretsの確認済みSQL許可2行は空白だけを更新し、別pathと同一行への値追記を拒否する既存試験も成功した。

Dockerのmake checkは成功。Rust 42試験・doctest 5件・補助Python 5件（SQL規約3件を含む）・共通Python 51件、型/Clippy/Rustdoc/境界/整形/SQL lint/ER同期/secret scan/Tier補助7項目を確認した。SQL規約の3試験はSTRICT/PRAGMAの受理、keyword/カンマ/長さ違反、parse失敗とnoqa抑制の拒否を実toolで検証する。文書参照/specとgit diff --checkも成功。coverage/benchmark・browser・runtimeは今回ローカルで再実施していない。hosted CIは変更PRで確認する。

SQL文字列内の整形・コメントの意味・業務/認可の正しさはSQLFluffの保証範囲に含めない。本人の理解は未確認である。
