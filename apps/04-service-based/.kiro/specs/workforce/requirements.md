# Requirements Document

## Introduction

人事と勤怠を独立配置し、共有PostgreSQLを介した結合・ロック・pool・故障を体験する。2026-12-17の04開始/新stack指定と共通Tier 1/login/CRUD契約に基づき、agentが段階判断を行う。実在の人事データは扱わない。

## Requirements

### Requirement 1
**User Story:** As a 学習者, I want 業務serviceを別配置する, so that 03との違いを追える。
#### Acceptance Criteria
1. THE SYSTEM SHALL Python/FastAPIのHR/Attendanceを別プロセス/別imageとして起動し、共有PostgreSQL1台へ接続する。サービス相互のimport/HTTP呼出しを作らない。
2. THE SYSTEM SHALL Caddyの単一入口18004だけをlocalhostへ公開し、DBと業務serviceはCompose内へ閉じる。
3. THE SYSTEM SHALL HRがemployees、Attendanceがattendanceを書き、相手のtableは必要な照会/社員lockだけに使う。共通identity/schemaへの依存を明示する。
4. THE SYSTEM SHALL Docker内で依存/build/check/実行を行い、同時1教材を守る。

### Requirement 2
**User Story:** As a editor, I want 社員を管理する, so that 在籍と退職を区別できる。
#### Acceptance Criteria
1. WHEN editorが社員を登録する THE SYSTEM SHALL tenant内の社員番号・氏名・部署を検証し、一意なlocal IDとactive状態を永続化する。1社100件までとする。
2. WHEN editorが社員を編集する THE SYSTEM SHALL 氏名/部署を期待version付きで変更し、tenant/社員番号は変更しない。
3. WHEN editorが退職を要求する THE SYSTEM SHALL 社員行をFOR UPDATEし、未終了打刻がない場合だけretiredへ移す。
4. WHEN editorが退職済み社員を削除する THE SYSTEM SHALL 論理削除して通常一覧から隠し、社員番号・過去打刻を保持する。
5. IF version競合・重複番号・未終了打刻・不正入力がある THEN THE SYSTEM SHALL 400/409相当を返し、部分更新しない。

### Requirement 3
**User Story:** As a editor, I want 出退勤を記録する, so that 二重出勤と退職後の出勤を防げる。
#### Acceptance Criteria
1. WHEN editorが出勤する THE SYSTEM SHALL 同じTxで社員行をlockし、active/非削除だけへ未終了打刻を作る。
2. THE SYSTEM SHALL partial unique indexで1社員の未終了打刻を1件に制限し、並行2接続でも二重作成しない。
3. WHEN editorが退勤する THE SYSTEM SHALL 社員→打刻の順にlockし、未終了打刻を一度だけ閉じる。
4. WHEN editorが終了済み打刻を訂正する THE SYSTEM SHALL versionと時刻区間を検証し、UTCで保存してJST表示する。終了は開始より後、区間は24時間以内とする。
5. WHEN editorが終了済み打刻を削除する THE SYSTEM SHALL 無効化して通常一覧から隠し、社員との関連を残す。未終了打刻の訂正/無効化は409で拒否する。
6. IF 出勤と退職が競合する THEN THE SYSTEM SHALL 社員行lockで順序付け、一方を確定し他方は409にする。失敗時は保存状態を変えない。

### Requirement 4
**User Story:** As a 利用者, I want 2画面で記録を探す, so that 最小UIで状態を確認できる。
#### Acceptance Criteria
1. THE SYSTEM SHALL 在籍社員と打刻一覧の2業務画面に登録/詳細/編集/操作formを持ち、別にlogin画面を1枚持つ。
2. THE SYSTEM SHALL 両一覧で氏名search、部署/status等のfilter、許可sort、安定tie-breaker付きpageを提供する。default20/最大50件、page上限100とする。
3. THE SYSTEM SHALL 打刻一覧へ日付filterと社員filterを追加し、JSTの指定日をUTCの開始包含/終了除外へ変換する。
4. THE SYSTEM SHALL 入力label、確認付きの退職/削除/無効化、固定集合の成功/失敗表示、狭幅で読めるHTMLを提供する。検索条件を保持してPRGで戻る。

### Requirement 5
**User Story:** As a 利用者, I want 自社の許可範囲だけを操作する, so that 他社のデータを触らない。
#### Acceptance Criteria
1. THE SYSTEM SHALL A/Bのeditor/viewerと、衝突するlocal ID/他社専用IDをseedし、server-side sessionのmembershipからtenant/roleを確立する。
2. IF 他tenantのresourceをGET/UPDATE/DELETE/打刻操作で指定する THEN THE SYSTEM SHALL 404で拒否し、本文に他社を含めず、他社と自社のDB状態を変更しない。
3. IF viewerが更新しようとする THEN THE SYSTEM SHALL 403を返す。未認証の保護画面/APIは401相当とし、本人のlogin導線を示す。
4. THE SYSTEM SHALL 全queryのtenant条件・複合FK/一意性・固定SQL/placeholderを維持し、任意のtenant/role/header/sortを認証やSQL断片に使わない。

### Requirement 6
**User Story:** As a 利用者, I want ローカルpasswordで認証する, so that 固定選択だけの認証を避ける。
#### Acceptance Criteria
1. THE SYSTEM SHALL 固定passwordをseedせず、対話初期化で設定したArgon2id PHCだけを保存する。設定は8〜128 Unicode文字/512byteまで、照合時もtrim/切捨てしない。
2. THE SYSTEM SHALL server-side sessionを共有DBで検証し、login時にID/CSRFを回転し、logout/30分期限後に両serviceで再利用を拒否する。未認証sessionは5分とする。
3. THE SYSTEM SHALL CookieへHttpOnly/SameSiteを付け、login/logoutを含む更新へOrigin/CSRF・8KiB上限・strict UTF8・未知field拒否を適用する。
4. IF 未知利用者/誤password/偽造cookieを受ける THEN THE SYSTEM SHALL 同じ安全な説明で拒否し、passwordを再表示しない。試行数・KDF同時数・session総数を制限する。

### Requirement 7
**User Story:** As a 学習者, I want 実DBの故障と互換性を体験する, so that 共有の代償が分かる。
#### Acceptance Criteria
1. THE SYSTEM SHALL 各serviceの接続poolを上限4・取得待ち2秒にし、statement/lock timeoutで無期限待機を避ける。例外は安全な503へ変換し、回復後に再操作できる。
2. WHEN HRだけを停止する THE SYSTEM SHALL 既存sessionで勤怠の読取/打刻を継続できる。DB停止では両serviceの業務失敗を確認する。
3. THE SYSTEM SHALL 一時DBで列名の非互換変更による両serviceへの影響と、expand/migrate/contractの互換viewによる段階移行を実行し、実験後に元へ戻す。
4. THE SYSTEM SHALL 起動/停止/保持/削除/再seed、DB backup/restoreと正常imageへの戻し方を提供し、対象外の教材/データを変更しない。

### Requirement 8
**User Story:** As a 学習者, I want AIなしで追える教材と検査を持つ, so that 修正・調査を自分でできる。
#### Acceptance Criteria
1. THE SYSTEM SHALL ソフトウェア/依存/AWS図・sequence・ER・ADR・Code Tour・故障/変更演習を実コードへ対応させ、既存04 Terraformを参照する。AWSは作成しない。
2. THE SYSTEM SHALL Ruff/mypy/pytest/coverage・代表benchmark・SQL/AST/secret/doc検査とCIを用意し、実toolの違反拒否と実PGの整合性/tenant/HTTP試験を確認する。
3. THE SYSTEM SHALL 全first-party named宣言/testへ日本語Google docstring、SQLへ共通の書式/責務/判断コメントを付ける。
4. THE SYSTEM SHALL 実施/未実施/本人の理解を区別して記録し、agentの試験成功だけで学習完了としない。
