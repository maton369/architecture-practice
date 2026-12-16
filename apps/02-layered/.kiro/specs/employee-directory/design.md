# Design Document

状態: accepted（2026-12-15ユーザーが設計と実装順序を承認）。2026-12-15の実装指示とTypeScript/Node.js/Hono/SQLiteの選択、Docker必須の指示を反映する。既存39条件の業務契約を維持し、2026-12-16のUI改善で6.5〜6.7を追加した（計42条件）。

## Overview

一覧と登録・編集フォームの2画面を、単一NodeプロセスとSQLiteファイルで提供する。01はGo、02はTypeScriptの型付き契約とHonoを使う。開発用/実行用の両方をDockerにし、ホストにNode/npm依存を導入しない。市場検証・課金は追加しない。

## Architecture

```mermaid
flowchart LR
    Browser[学習者のブラウザー] --> P[presentation HonoとHTML]
    P --> S[service 業務判断]
    S --> R[repository 明示SQL]
    R --> DB[(SQLite 専用volume)]
    Cmd[cmd 組立て] -.-> P
    Cmd -.-> S
    Cmd -.-> R
```

ソース依存はpresentation→service→具体repository。contractsは層間の値・検証schema・安全なerrorの共有先で、HTTP/SQLをimportしない。DIコンテナ・repository interface・ORMは加えない。層を別コンテナに分けない。

## Components and Interfaces

| 構成要素 | 責務と契約 |
|---|---|
| src/cmd/directory.ts | configを検証しDB・repository・service・Honoを組み立てる。serve/health/inspect/backup/restoreを選択。期限付き終了 |
| src/contracts/ | TenantContext、Employee、入力schema、AppError。未知キー/不正な文字列を拒否し、内部DB errorを外へ出さない |
| src/presentation/app.ts | HTTPルート、session確定、CSRF、8KiB上限、Origin、rate limit、応答コード、request_id付きログ |
| src/presentation/views.ts | Hono html helperによるescape付きHTML。権限/状態に応じたフォーム。ブラウザー側の判断を認可の根拠にしない |
| src/service/directory.ts | CRUD・状態遷移・部署変更拒否・versionの業務判断。具体repositoryを呼ぶ |
| src/repository/directory.ts | 全read/writeのtenantとmembership条件、安定sort、番号一意、条件付きUPDATE、採番Tx |
| src/repository/database.ts | migration・冪等seed・接続。SQLの外部公開APIは作らない |

入口はGET /employees、GET /employees/new、GET /employees/:id、POST /employees、POST /employees/:id、POST /employees/:id/:action。actionはretire/reinstate/archive/restore。GET /healthは合成データを返さずDBの応答だけを見る。POST /fixture/sessionはサーバーのmembershipに照らして合成利用者を切り替える。ログアウトもPOSTとする。

## Data Models

- tenants、users、memberships、employees。employeeの主キーは(tenant_id, local_id)、社員番号は(tenant_id, employee_number)で一意。A/Bのlocal_id=1を異なる内容でseedし、B専用IDも作る。
- statusはactive/retired、archivedは独立boolean。CHECKで在籍中のarchiveを拒否し、versionは正整数。tenant/番号は更新SQLのSET対象にしない。
- 新規採番はBEGIN IMMEDIATE内のMAX(local_id)+1とINSERT。更新はtenant/local_id/version/読み取った状態をWHEREに入れ、高々1行の更新とversion+1を一つのSQLで行う。
- sessionは有効期限とCSRF tokenを持つ上限付きのプロセスメモリ。再起動で失効する。実認証ではなくlocalhostのfixture。権限はDBのmembershipから得る。
- backupは停止後のSQLite snapshot。restore前に整合性・schema・外部キー・fixture構成を検証してから置換し、壊れたsnapshotを本DBへ反映しない。

## Error Handling

400は入力/不正な検索条件、401はsessionなし、403はrole/所属/CSRF/Origin、404は自社から見えないID、409は番号重複/禁止遷移/stale version、413は本文超過、429はrate limit、503はDB利用不可。内部例外のSQL・ファイルパス・氏名を応答/ログへ出さない。保存失敗時は成功redirectを返さず、DB状態の不変を検査する。

正常imageへの復旧は既存8.3の契約として扱う。checkpointは稼働appのcontainer IDを特定し、そのcontainerのhealth成功後に実image IDをbaselineへ保存する。buildだけで変わり得るlatestを正常確認済みとみなさない。rollbackは復旧用imageのtagを準備してからappを停止し、baselineがなければ稼働appを保持して失敗する。DBは巻き戻さない。

## Security

- 認可: presentationでsessionを確定し、serviceでeditorを要求、repositoryでも有効なmembershipとtenant-qualifiedなSQLを強制する。外部のtenant/role/headerを権限として採用しない。越境は404。
- 返す項目: 自社の番号・氏名・部署・状態・version・操作用local IDだけ。session/CSRFはそれぞれcookie/当該フォームに限定し、ログへ出さない。
- 取得量の上限: page=1〜1000、既定20/最大50、body=8KiB、session数と期限、リクエスト数、HTTP timeoutを制限する。sortをallowlist化しSQL値はparameter化。
- cookieはHttpOnly/SameSite=Strict。localhost HTTPのためSecureは対象外。CSRFはtoken一致＋許可Origin。fixture切替も保護する。HTML escape、CSP、no-store、frame拒否を設定する。
- 実行コンテナは非root、read-only rootfs、専用volumeだけ書込可能、loopback公開、capability削除、512MiB/1CPU。外部サービスへの実行時通信は不要。

## Invariants and Impact

- 不変条件: tenantと番号は不変、退職/保存状態は別、退職済み部署変更禁止、archiveは退職者だけ、restoreは退職のまま、すべての書込がversion条件付き。実SQLiteとHTTPの拒否側試験で確かめる。
- 影響範囲: 02、共通launcherのNode実行対応、TypeScript規約、CIへの02検査追加、計画/比較表。01の業務コードや他教材の実装は変更しない。
- 代替案: Go継続/Rust/Python、React SPA/HTML、外部SQLiteドライバー/Node標準、ホスト実行/DockerをADRで比較。AWS図と既存Terraformは参照のままで作成/配備しない。

## Testing Strategy

TDDの順序は、1)契約とSQLiteのtenant/一意/Tx試験、2)業務状態/version試験、3)HTTP経由のCRUD/認可/CSRF/入力上限試験、4)実TCPのsmoke、5)停止/保持/backup/restore/故障復旧、6)ドキュメントとQ01〜Q10の証拠。各段階でRedを記録してからGreenへ進む。

型検査、ESLint Flat Configの3層（組込み・recommendedTypeChecked・独自AST規約）、Prettier、全named宣言の日本語TSDocとモジュール概要block comment、依存方向、migration由来のER図同期、gitleaksをDocker内のmake checkで実行する。匿名のテストcallbackは日本語のシナリオ名を必須とし、named helperにはTSDocを要求する。Reactを使わないためhooksルールは対象外。

2026-12-16の明示指示でホストの既存MCPを一時context・合成DBで使用する。HTTP/HTMLの自動検査と実描画を区別し、画面操作の証拠はdocs/ui-ux-review.mdへ記録する。本人の理解/変更演習は別の未確認事項である。

### localhost公開の不具合修正（2026-12-16）

Docker Engine 29.9.2でinternal networkだけに接続したappは、PortBindingsの指定があっても実際の公開portが空になり、hostから18002へ到達できなかった。ユーザー承認済みのlocalhost操作を満たすため、appは02専用の通常bridgeへ変更し、公開先は127.0.0.1だけに固定する。外部APIへの依存は追加しない。外向き通信のnetwork強制遮断は保証しない。proxyやprivileged firewallは教材のために増設しない。

smokeはhost側の固定localhost healthを上限付き・timeout付きで確認した後、container内のCRUD確認へ進む。host疎通失敗をhealth成功や学習完了として扱わない。業務schema・認可・既存DB・browser containmentは変更しない。

CIのchecks02にも起動→host疎通/CRUD smoke→常時停止を追加し、compiler/testだけでは発見できない公開経路を検査する。

### 初回と新規登録の表示改善（2026-12-16）

認証前の一覧は401のままrenderWelcomeで利用者選択を案内し、社員を表示しない。登録のAppError 400/409だけを同じformへ戻す。registrationDraftは既存Zod schemaで各許可項目を独立検査し、有効な社員番号・氏名・部署だけをescape付き表示に渡す。未知キー、不正値、tenant/role/CSRFは復帰値へ含めない。保存の認可・入力検査は再送時にもserviceで実行する。

更新のversion競合・認可・CSRF・保存障害の共通拒否経路は維持し、古いversionの入力を黙って新しいversionへ置き換えない。DB/schema・service・repositoryへの変更はない。一覧の横スクロール領域にfocusと説明を付け、viewerには読取用の文言を使う。レスポンシブ表の全面刷新やJavaScriptは追加しない。
