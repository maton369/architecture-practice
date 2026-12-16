# Tier 1の技術検証と未確認

2026-12-14。本人だけ・合成データ・localhostの学習用MVP。品質目標はTier 1。[共通Q01〜Q09](https://github.com/maton369/architecture-practice/blob/main/docs/QUALITY_TIER1.md)を適用。技術実装・自動検証と、本人の理解/手動UI確認は別の判定。

| 項目 | 実装・証拠 | 状態 |
| --- | --- | --- |
| Q01 | Compose build/healthy、停止後のHTTP接続失敗、再起動保持、destroyとseed復元。launcherの他教材拒否/lock/限定削除を4試験で確認。今回限りの明示承認でPlaywrightの表示・操作も検証し、画面画像とJSON結果をignored `.cache/playwright-ui-*`へ保存 | 技術/UI自動検証済み。本人の実操作は未確認 |
| Q02 | 実SQLite＋HTTPで蔵書CRUDと貸出/返却。入力・永続化・履歴あり削除拒否、独立DB接続間の貸出/削除競合、10並行貸出、返却再送が新しい貸出を壊さない。race/shuffle付きtest | 合格 |
| Q03 | 未選択更新401、見学者更新403、他利用者の貸出GET/返却404・副作用なし。共有蔵書は公開参照、A/Bのみ管理可能。入力member_id/権限指定の無視、LIMIT100、最小Book/Loan | 旧計画の認可試験は合格。全25教材へ追加されたtenant baselineは未実装で未達 |
| Q04 | go.mod/go.sum、整形用package-lock.json、image version/digest、tool version/checksum、ignore、gitleaks検出なし。依存/ツールはrepo cacheへ配置 | アプリ依存は固定・secret scanは合格。Playwright package/browserはローカル依存でpinせず、任意UI検証で利用可能性を明示確認。go.sumとpackage-lock.jsonを含む単一repo初回commitを記録 |
| Q05 | gofmt/goimports、HTML/CSSのPrettier、go mod tidy -diff、go vet、複雑度/引数数を含むgolangci-lint（0 issues）、race test、依存方向check、AGENTS/CLAUDE metadata一致、Tier補助7/7 | 合格。補助検査だけでTier全体を保証しない |
| Q06 | Host、CrossOriginProtection、CSRF、escape、cookie、body8KiB、rate300/min、session128件/1時間、timeout、generic error。拒否試験とASVS適用表 | 下表のローカル範囲で確認。外部監査なし |
| Q07 | health、JSONエラーログ/request ID、実HTTPsmoke、checkpoint/rollback、DB失敗のHTTP500試験 | 合格。外部監視/通知は不要 |
| Q08 | 破棄可能fixture。停止付きsnapshotとrestoreを実volume・実DBで確認。無関係SQLiteのrestore拒否と元DB維持 | 合格。同volume内snapshotは災害対策backupではない |
| Q09 | README、構成preview、Code Tour、依存/通信/シーケンス、ADR、デバッグ、変更演習 | 文書作成・参照検査済み。本人の理解は未確認 |
| Q10 | 全first-party Go named type/function/methodとPython module/class/function/methodを対象とするAST検査・負例試験、RuffのGoogle形式検査 | 存在・形式の自動検査に合格。意味の有用性と本人の理解は別判定 |

## ASVS L1の適用

基準はquality-tierスキル同梱のASVS 5.0.0。以下はローカル教材への適用判断で、ASVS認証や一般公開への適合宣言ではない。章内のL2/L3は今回のTier目標に含めない。

| 章・主なL1 ID | 適用と確認 |
| --- | --- |
| V1: v5.0.0-1.2.1/1.2.2/1.2.4/1.2.5 | html/templateで保存済みtitleもescape（専用test）。生成URLのIDは固定形式、SQLはparameter化。運用CLIはsubprocessのargv配列。JS生成/HTML editor/eval/XMLは使わないため該当L1は対象外 |
| V2: v5.0.0-2.2.1/2.2.2/2.3.1 | 合成actorのallowlist、正のbook ID、貸出ID形式、本文上限、service権限とDBの状態制約。拒否/競合試験 |
| V3: v5.0.0-3.2.1/3.2.2/3.4.2/3.5.1/3.5.3 | 文脈別Content-Type、CSP/nosniff、escape、CORS許可なし、CSRF＋Origin、更新はPOSTのみ。preflightに認可を依存しない |
| V3: v5.0.0-3.3.1/3.4.1、V12のL1 | localhost HTTP・認可fixtureのためSecure-prefix cookie、HSTS、公開TLS証明書は適用しない。HTTPを公開してよいという判断ではない。外部公開前にはHTTPSとTierを再設計 |
| V4: v5.0.0-4.1.1 | HTML/CSS/errorのContent-Typeと文字コード。WebSocket/GraphQLなし |
| V5のL1 | upload/download機能なし。CLIのsnapshotは固定パスで運用者が扱い、HTTPからpathを受けない |
| V6/V9/V10のL1 | 実認証/password/JWT/OAuth/OIDCを実装しないため対象外。合成user switchは認証方式の教材ではない |
| V7: v5.0.0-7.2.1〜7.2.4/7.4.1 | server session、crypto/randの動的token、切替時のtoken更新と旧session破棄、期限後は無効。切替後の旧CSRF拒否と、旧sessionからの切替再実行による増殖拒否試験。account無効化/削除機能は対象外 |
| V8のL1 | 権限表はrequirements/design。実行権限はservice、データ権限はSQL WHERE(id,member_id)。別利用者操作のHTTP試験 |
| V11のL1 | 暗号化・hash用途を自作しない。session/CSRF/loan IDにはGo標準CSPRNG。公開鍵・保存時暗号の機能なし |
| V13: v5.0.0-13.4.1 | runtime imageはバイナリと専用data directoryだけ、.git/source/envを含めない |
| V14のL1 | 実在の個人情報・秘密データは扱わず、cookie/tokenをログに出さない。Cache-Control:no-store、Referrer-Policy:no-referrer |
| V15: v5.0.0-15.1.1/15.2.1/15.3.1 | version/checksum固定、最小DTO、依存更新の方針は下記。外部脆弱性DBscanは未実施で、脆弱性不存在の保証はしない |
| V16/V17 | V16のL1項目なしでも共通基準によりerrorの秘匿・ログを実装。WebRTCなし |

依存更新方針: 各学習再開時に採用versionと既知の脆弱性情報を確認。実行経路に影響するHigh/Criticalが判明したら次の利用前に修正版へ更新・全検証を再実行する。通常更新は教材の区切りで判断し、未対応があれば理由と期限をここに残す。自動更新・公開配布は行わない。

## 未確認

本人の画面操作、キーボード/配置の確認、AIなしの説明・変更演習は未確認。今回のPlaywrightはユーザーが明示承認した一回限りのホスト実行で、隔離VM相当ではなく、共有のブラウザー方針も変更しない。自動assertionとスクリーンショットは本人の操作・理解を証明しない。画像とJSON結果はignored `.cache/playwright-ui-*`に保存し、READMEにはUI画像として埋め込んでいない。AWS/Terraformの実行もしていない。

## 規約の再確認（2026-12-14）

CLAUDE由来の共通規約をrootと01のAGENTS.mdへ反映。[規約と検査の対応](https://github.com/maton369/architecture-practice/blob/main/docs/CODING_STANDARDS.md)に由来・設定・修正範囲を記録した。可読性検査の追加で検出された6件を、閾値緩和や除外なしで修正した。未使用フィールド除去とtemplate/CSS整形も実施し、`make check`で再確認した。

**総合判定は未完了。** 技術チェックとlockfileのGit記録（Q04）は完了。本人の実操作（Q01）と理解・変更演習（Q09）は未確認。補助検査の「lockfile OK」は存在確認であり、commit自体の証拠とは区別する。

TDDの証拠について、初回のtoolchain/依存不足による失敗を業務上のRedとは数えない。restore拒否とsession再実行については振る舞いのRed→Greenを確認済みだが、初期の貸出実装すべてでその順序を追跡できる記録は残っていない。規約どおりの開発過程を全履歴について証明したという報告はしない。今後の振る舞い追加ではRed/Greenの実行結果を記録する。

## 蔵書CRUDの追加（2026-12-14）

R7〜R9と[ADR 0002](adr/0002-book-crud.md)に基づき、登録・詳細参照・title/author編集・履歴なしの削除を追加。既存schema・Go依存・単一プロセス構成を維持する。貸出履歴ありは返却済みでも409で拒否し、貸出所有者条件と返却の不変性も維持する。

HTTP試験は実装前の`go test ./internal/web -run 'TestBook' -count=1`で、登録・詳細・削除ルート404のRedを確認。実DB試験も未実装APIのコンパイル失敗を確認してから実装し、全体をGreenにした。追加試験は空・上限/上限超過・制御文字・不正UTF-8、未選択/見学者と権限偽装、CSRF、不存在、返却前後の削除拒否、編集後の貸出状態/所有者維持、独立DB接続間の貸出/削除競合を含む。

`make check`で全Go検査・race/shuffle・secret scan・依存方向・Tier補助を通過。Dockerの更新imageをhealthyにし、拡張した`make smoke`で一時蔵書の登録→参照→編集→削除、見学者拒否、返却済み履歴の保護、従来の貸出導線を確認した。rootはPython10試験、ruff、計画・参照検査が合格。UIの実描画と本人の理解は未確認。

## 単一GitHubリポジトリへの統合（2026-12-14）

`Architecture_Practice`全体をpublicな `maton369/architecture-practice` として管理する方針に変更。ルートをGit初期化し、01のソースはsubmoduleではなく通常のディレクトリとして含める。01にあったGit管理情報にはコミット履歴がなかったため、復旧用にsession領域へ保管し、source treeからは外した。初回commitにgo.sum、整形用package-lock.json、ルート計画、検査ツール、教材と参照Terraformを含める。cache、.runtime、DB、node_modules等はignoreされ、staged treeのsecret scanでleakなしを確認した。

## ER図・コメント検査の最終確認（2026-12-15）

追加したschema-docsから実アプリと同じmigrationを一時DBへ適用し、tblsの生成物を標準checkで照合する。生成器のmissing binary・非zero終了、migration失敗、古い/余分/欠落file、cleanupの試験を実行した。Go/Pythonの全named宣言とtestの存在・形式検査、Ruff、31件のroot Python試験を含む`make check`が合格した。

PR #1のhead `bfce11ce66316fb5ab78b7a627317192f58f12fa`に対する[Hosted CI](https://github.com/maton369/architecture-practice/actions/runs/49459962662)で検査とno-opの両jobがsuccess。CIはAWS/deployを実行していない。新tenant baselineは未実装でQ03未達、Q01/Q09の本人確認も未完了。Q10の形式合格だけでTier 1総合完了とは判定しない。今回host browserを実行していない。

## main.goを見本にした説明形式（2026-12-16）

ユーザーが追記したcmd/library/main.goに合わせ、01のGo・補助Python/JS・template/CSSの概要を責務・呼出元・依存方向・処理経路・副作用の段落へ揃えた。必要な関数契約、DB transactionと履歴保護、認可・CSRF・session、暫定の制限値の理由も実装と照合した。template単体試験とHTTP/DB試験を混同する説明はしない。

01のmake check（既存の検査環境）でGoのvet/lint/race/shuffle・ER同期・secret scan・doc comment・依存方向・Tier補助、root Python31件とRuffが成功した。Docker内Go 1.26.12で全20 Go fileのコメント/位置を除くASTとcompiler directiveを比較し、実行内容の一致を確認。Pythonの実行AST、補助JSのtoken、template/CSSのコメント外の内容も一致した。01のアプリやbrowserを起動する変更は含めない。

今後の正本は[コメント形式](../../../docs/COMMENT_STYLE.md)。規約の形式合格と内容のreview、本人の理解確認は分け、総合Tier 1の未達を維持する。GitHub上の検証結果は、この変更のPRから参照する。

## Goテスト規約の実践（2026-12-16）

[テスト教材](testing.md)に読む順番と実行条件を集約した。名前付きtableと独立fixture、T/B/TB.Helper、実SQLiteを使う貸出・返却のOutput付きExample、package一時領域のTestMain、B.Loopの3冊/30冊benchmarkを追加した。業務コード・schema・認可・依存方向は変更していない。

実golangci-lintへHelper欠落とExample出力欠落のfixtureを渡し、既存設定で2ケースが拒否されないRedを確認した。thelper/testableexamples追加後は正常例を通し、不正例を拒否した。T/B/TBすべてのhelper名が診断に現れることも検証した。新規fixture lifecycleの全作業がtest-firstだったという証明とは区別する。

Docker内make checkでvet・lint 0 issues・整形・race/shuffle・Example・coverage・benchmark・ER・Go/Python doc・共通Python48件・計画・境界・Tier補助が成功した。初回のtidyが必要とした推移依存はimage build中に取得し、実検査はnetworkなしで行う。旧host cacheのtoolを使った成功とは扱わない。

statement coverageは全体66.7%、library 87.5%、web 83.0%、store 54.4%、schema-docs 63.6%、検査scripts 75.0%。cmd/libraryは通常のgo testでは0.0%で、main/shutdown/signal等とDBの異常経路が残る。今回のprofileはcoverpkg未指定で各package自身のtestを集計し、別packageのtestからの呼出しを合算していない。通常testの範囲であり、従来の実HTTP smokeやプロセス起動確認まで含む率ではない。率を上げるための除外・閾値緩和はしていない。

最初のbenchmark観測はGo 1.26.12/Linux arm64、dev container 2CPU/2GiB、race/coverageなし、100ms×3回。3冊は約30.5〜34.4µs/op・48 allocs/op、30冊は約56.6〜62.8µs/op・186 allocs/opだった。capacityや性能保証ではなく、再計測時は新しいraw reportと条件を読む。生成物は`.build/reports/`へ保存し、Gitへ含めない。CIは4種のreportだけを7日間保存する。

本人による説明・AIなしの変更は引き続き未確認。今回の検査はブラウザー自動操作・AWS利用を行わない。

Linux CIのreport所有者差も合成volumeで確認した。UID1001所有の0755領域は固定UID1000で書込拒否、UID1001で成功した。dev imageのUID/GIDをhostへ合わせるbuild引数を導入し、出力先をworld-writableにせず非rootで書く。
