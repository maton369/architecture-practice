# 全プロダクト共通のTier 1完了基準

2026-12-16のユーザー指示で01は現状の簡素な基準教材として維持し、追加のtenant-aware要件を遡及実装しない。02〜25には共通の最小機能とtenant境界を適用する。01のテナント分離は実装済み・検証済みと扱わない。 01の既存の所有者/role認可と主要整合性の検査は維持する。

決定日: 2026-12-14。全25プロダクトの実装目標を `quality-tier: 1` とする。**01は実装・技術検証済み。lockfileを含む単一リポジトリのcommit/pushは完了。本人による操作・学習確認が未完了のため、総合未達。02/03は実装・ローカル技術検証済みで本人の確認を含む総合完了は未達、04は実装・技術検証を進め、本人の確認を含む総合完了は未達、05〜25は計画段階で未達。** S/A/Bは学習優先度で、品質Tierとは別の軸。

読む順は[PLAN.md](PLAN.md) → 本書 → [COMMON.md](COMMON.md) → 個別計画。要件の根拠はquality-tierスキルの判定、tier-requirements.md、secure-coding.md、operations.md。共通基準は本書に集約し、各個別計画には固有の業務ルールと実験を残す。

## 適用範囲と判定理由

本人だけがこのPCで操作し、すべて合成データを使う学習用MVPである。実在の個人情報、他人の実アカウント、実決済、一般公開、配布、実際の金融・保険業務、認証基盤の提供は含まない。銀行・保険・人事・チャットというドメイン名だけで品質Tierを格上げしない。

01/02は既存の合成利用者切替を維持する。2026-12-17ユーザー指示により03〜25は[ローカルログイン](COMMON.md#03以降のローカルログイン)を必須とし、合成passwordのKDF検証・sessionの発行/失効を実装する。会員登録、実ユーザーのpassword管理、独自のOIDC/認証サービス、外部認証への依存は追加しない。localhostの教材内だけで有効とし、公開サービスの認証として扱わない。

公開・配布・実データ・他人の利用を追加する場合は、その機能の着手前にTier判定を見直す。Tier 1のまま機能だけ広げない。現在の制約では全プロダクトの目標をTier 1とし、機能別のTier overrideは設定しない。

## 実装完了の判定表

すべての適用項目で実行結果または確認証拠を残す。未実施を合格扱いしない。対象外は理由を記録する。アプリの完了条件は「下表＋個別計画9節＋該当するテナント分離試験」である。

| ID | Tier 1で満たすこと | 実装時の確認証拠 |
| --- | --- | --- |
| Q01 | 再現可能なローカル構築・起動・停止・削除。1教材の全サービスを一式として扱い、同時稼働は1教材だけ | READMEの手順を本人が実行。前の教材のDB/キューを含む停止、データを保持した再起動、明示削除後のseed復元を確認 |
| Q02 | 最小ユースケース、サーバー側入力検証、状態・金額・同時更新・再送の主要整合性 | 壊れたら困る導線1〜2本と主要ドメインロジックをTDDで実装。該当する拒否・競合・重複・故障回復を実DB/実通信で検証 |
| Q03 | 所有者・role・tenantの認可をデータアクセスまで適用。応答の項目と取得量を限定 | 最小DTO、一覧の上限（既定100件以内）、body/fileサイズ上限、parameter化SQL、未許可要求の拒否と副作用なしを確認。05/06/07/11は[T01〜T14](TENANCY.md)の適用試験を全件実施 |
| Q04 | 秘密をGit・応答・ログに出さない。依存とbuildを再現可能にする | アプリごとのignoreに `.env` / `.env.*`・生成鍵等を設定。gitleaks等のローカルsecret scan、採用言語のlock/checksumの保存とGitコミット、固定したruntime/image versionを確認。実鍵・認証情報・個人情報をfixtureへ入れない |
| Q05 | 型・lint・整形・依存制約の検査を最初から実行可能にする | `make check`で[言語別検査](COMMON.md)を実行し、エラー・警告0件。02は実compiler/実lintへ意図的な違反を渡して検出力も確認。機械化できる規約はESLint等へ置き、disableやルール緩和で逃げない |
| Q06 | 境界に応じたWeb/APIの基本防御と資源上限 | 該当するASVS L1要件を選別し、適用/対象外・理由・証拠を記録。HTML escape、CSRF（cookie利用時）、内部エラーの非露出、HTTP timeout、簡易レート制限、upload/取得量上限を実装して拒否側を確認 |
| Q07 | ローカルで故障を見つけ、元に戻せる | エラーログと、主要HTTP導線またはCLIのsmoke checkを1本用意。故障注入で失敗を検知し、直前の正常artifact/ソース状態へ戻す手順をREADMEに記載。外部エラー収集・スマホ通知は導入しない |
| Q08 | データを失ってよい範囲と再生成方法を明示 | 全データは破棄可能な合成データ。seedによる再生成を確認。演習途中の保存が必要なDB/fileは停止付きexport/backup・restore手順をREADMEへ記載し、使用するなら復元確認。自動backup基盤は要求しない |
| Q09 | 人が動かし、理解・修正できる資料を残す | README、軽量ADR、Code Tour、依存/通信図、debugging、exercise-log。リレーショナルDBがあればmigrationから生成したER図を含め、`make check`で同期を確認。入口→業務→保存/送信の経路を本人が説明し、指定変更をAIなしで実施。人間の理解は別途確認 |
| Q10 | 言語標準に沿うdocstring/doc commentをすべてのfirst-party module・名前付き宣言に付ける | Goの全function/method/type（private・testを含む）は識別子から始まる日本語doc comment、Pythonの全module/class/function/method（private・nested・testを含む）はGoogle形式の日本語docstringを付ける。Go/Python AST checkerとRuff、02のTypeScriptはnamed function/class/method/type/interfaceとtest helperの日本語TSDocを独自ESLintとtsdoc/syntaxで検査し、moduleは概要block comment、JS/mjsはJSDocとする。匿名test callbackは日本語シナリオ名とし、これらを `make check` で実行する。03のRustはcrate/moduleのRustdoc、公開宣言のmissing_docsとprivate/test/helperを含むsyn AST検査、実compilerのprivacy/寿命fixtureをmake checkで実行する。生成物・third-party/vendorは範囲外。意味の正確さと有用性は人がレビュー |

一括の高いカバレッジ目標、全画面E2E、監視基盤、CI/CD、Kubernetes、HA、SLO、クラウド配備はTier 1達成の必須条件にしない。必要なサービス分割、RLS、Saga補償、grid、図やCode Tourはアーキテクチャの学習要件であり、Tier 1を理由に削除しない。

## スキルの既定と本教材での適用

03以降のローカルログインは、認証外部委譲というquality-tierの一般推奨より、ユーザーの外部認証禁止・ローカル完結・ログイン必須を優先する学習用の例外。安全な既存KDF/比較APIを使い、該当する認証/セッションのASVS項目も選別して確認する。合成アカウントの認証を本番認証の達成として数えない。外部サービス禁止のため、エラー収集・死活確認はローカルログとsmoke checkへ置き換える。通知やCIの導入ではなく、同じ失敗をローカルで検知できることを確かめる。

ASVSの適用表では、非公開localhost HTTPと公開HTTPS、合成fixtureと実認証などの違いを明記する。「Tier 1目標」をASVS認証や公開サービスとしての安全性の証明とは呼ばない。

## 実装時の機械検査と記録

各アプリを作る段階で、そのアプリのCLAUDE.mdとAGENTS.mdへ同じ `quality-tier: 1` と採用stackを記録する。今回の依頼を全25アプリの品質目標として引き継ぐ。理由・要件本文は複製せず本書を参照する。01/02では両ファイルのmetadataを検査する。未実装の教材にmetadataだけのファイルや未実行の合格記録は作らない。

`make check`は言語別の型・lint・整形・主要テスト・禁止依存とsecret scanをまとめる。利用可能なquality-tierの `scripts/check_tier.py <app-dir> --tier 1` も補助検査として実行する。skillの設置場所は環境ごとに解決し、他PCに存在しない絶対パスをMakefileへ固定しない。補助検査は実動作・認可・人間の理解の代わりにならない。

各アプリのexercise-logにはQ01〜Q10について「適用/対象外と理由、コマンドまたは手順、結果、証拠の場所、未達」を記録する。主要導線・テナント分離・静的検査に未達があればそのアプリは未完了とする。環境不足があれば残作業を明記し、達成済みとは報告しない。

Q03/Q04/Q06のSQL・HTTP境界には[セキュアコーディング規約](CODING_STANDARDS.md)を適用する。値バインドは採用する実DB/driver、middleware拒否は実際のrouter経由で確認し、statusだけでなく下流呼出し0回・保存状態不変を証拠に含める。静的ルールは危険例の失敗と安全例の成功を確かめる。規約追加だけでは検査導入済み・既存アプリ合格へ変更しない。

この基準追加時点の作業は計画と文書検査まで。その後01、02の実装指示によりコード・必要依存・検査・CLAUDE.mdを作成した。02の技術検証と未達は[02品質記録](../apps/02-layered/docs/quality.md)に残す。03は[Rust版の品質記録](../apps/03-modular-monolith/docs/quality.md)へ証拠を残した。04の技術検証と未確認は[04品質記録](../apps/04-service-based/docs/quality.md)へ残す。05以降とAWSは未実施。Terraformの未検証事項は[VALIDATION.md](VALIDATION.md)に残し、将来AWSへの移植完了を判定する際には別途解消する。
