# Requirements Document

## Introduction

02レイヤード社員名簿の要件。2026-12-15の実装指示・TypeScript/Node.js/Hono/SQLiteの選択・設計と実装順序の承認を反映する。既存39条件を維持し、2026-12-16の継続実装で初回案内・登録の修正導線・表の操作案内を加えた42条件とする。環境構築から検査・実行までDockerを必須とする。

## Requirements

### Requirement 1
**User Story:** As a learner, I want 社員のCRUD相当を少数の画面で操作したい, so that 層をまたぐ処理を追える。

#### Acceptance Criteria
1. THE SYSTEM SHALL 社員一覧と社員詳細・編集の2画面に、登録、参照、氏名・部署の更新、論理削除と復元の操作を収める。
2. WHEN editorが正しい社員番号・氏名・部署で登録する THE SYSTEM SHALL 自社の社員として保存し、再起動後も参照可能にする。
3. IF 同一tenantに社員番号が既存である THEN THE SYSTEM SHALL archive済みを含め409で拒否し、既存社員を変更しない。別tenantの同じ番号は許可する。
4. IF 不正な入力または不存在IDが指定される THEN THE SYSTEM SHALL 入力違反を400、不存在を404で返し、保存しない。GETによる更新・削除は行わない。
5. THE SYSTEM SHALL 社員番号は前後空白除去後1〜20文字のASCII英数字・ハイフン、氏名1〜100文字、部署1〜80文字とし、後二者はUnicode文字数で判定する。空値、超過、不正UTF-8、制御文字を拒否する。社員番号・所属tenantは登録後変更不可とする。

### Requirement 2
**User Story:** As a learner, I want 退職と削除を区別したい, so that 業務状態と保存状態の不変条件を学べる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 在籍状態をactive/retiredとし、archive状態を独立して管理する。通常の削除は論理削除とし、個別社員の物理削除は提供しない。
2. WHEN editorがactiveの社員を退職、またはretiredの社員を復職させる THE SYSTEM SHALL 明示された状態遷移だけを行い、成功時にversionを進める。
3. IF 退職済みまたはarchive済みの社員への部署変更が要求される THEN THE SYSTEM SHALL 409で拒否し、部署・状態・versionを変更しない。
4. WHEN editorが退職済み社員のarchiveまたはarchive解除を確認付きで要求する THE SYSTEM SHALL 論理削除または復元を行う。archive解除はretiredのままとし、自動的に復職させない。
5. IF 在籍中のarchive、archive中の復職、既に同じ状態への遷移が要求される THEN THE SYSTEM SHALL 409で拒否し、状態を保持する。

### Requirement 3
**User Story:** As a learner, I want 名簿を検索・絞込・整列・ページ取得したい, so that UIからSQLまでの変更経路を学べる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 氏名の部分一致、部署、在籍状態、archive状態で絞り込み、通常一覧からarchive済みを除く。未許可のfilter/sort値は400で拒否する。
2. THE SYSTEM SHALL 氏名順または部署・氏名順を許可し、一意なlocal IDをtie-breakerにして安定した順序を定義する。
3. THE SYSTEM SHALL page方式をoffsetとし、既定20件・最大50件、pageは1〜1000に制限する。深いpageの負担と同時更新時の重複・欠落の可能性を教材に明示する。
4. WHEN 検索・filter・sort・pageを使用する THE SYSTEM SHALL tenant条件を常に別に適用し、件数・関連項目にも他社の値を含めない。氏名全文検索基盤やCSV出力は追加しない。

### Requirement 4
**User Story:** As a learner, I want 他tenantや低権限からの操作を拒否したい, so that 層分割と認可を別の責任として理解できる。

#### Acceptance Criteria
1. THE SYSTEM SHALL tenant A/Bに同じlocal社員IDと異なる内容をseedし、各tenantに合成editor/viewerを用意する。サーバー管理のsession/membershipからTenantContextを確定する。
2. IF 未ログインまたはrole不足の要求がある THEN THE SYSTEM SHALL 未ログインを401、viewerの書込を403で拒否し、副作用を生じさせない。viewerの自社readは許可する。
3. IF 他tenant専用の社員へ参照・更新・archive・復元・部署変更・退職・復職を要求する THEN THE SYSTEM SHALL 404を返し、他社の存在・内容を返さず、永続状態を変更しない。
4. IF query/path/body/headerのtenant値やrole値を改変する THEN THE SYSTEM SHALL それを権限情報として使わず、未所属のtenant選択を403で拒否する。fixture切替は合成userの所属をサーバーで照合する。
5. THE SYSTEM SHALL TenantContextをpresentation → service → repositoryへ渡し、全read/writeをtenantで限定する。contextがない内部呼出しも拒否する。

### Requirement 5
**User Story:** As a learner, I want 更新競合と再送による上書きを防ぎたい, so that serviceの判断とDBの原子性を区別できる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 社員ごとに正のversionを持ち、すべての更新・状態変更で利用者が読んだversionとの一致を検証する。
2. WHEN 同じtenant・社員・versionに対して2件の更新が競合する THE SYSTEM SHALL 高々1件を成功させ、古いversionを409で拒否して成功済みの値を保持する。
3. IF 古い画面の再送、DB書込失敗または条件不一致が起きる THEN THE SYSTEM SHALL 明示的に失敗を返し、部分更新や成功の偽装をしない。
4. THE SYSTEM SHALL tenant条件・version条件・対象状態を保存時にも検査し、別tenantの並行処理へcontextやtransactionを混入させない。

### Requirement 6
**User Story:** As a learner, I want Web入口と資源の上限を確かめたい, so that 小さい教材でも主要な拒否条件を省略しない。

#### Acceptance Criteria
1. IF cookieを伴う更新のCSRF不一致または許可しないOriginがある THEN THE SYSTEM SHALL 403で拒否して状態を保持する。HTML表示はescapeする。
2. THE SYSTEM SHALL 更新本文を8KiBに制限し、超過を413で拒否する。HTTPの待ち時間と合成sessionごとの簡易rate limitを設け、超過を429で返す。
3. THE SYSTEM SHALL 応答を社員番号・氏名・部署・在籍/archive状態・version等の画面に必要な項目へ絞り、session値・内部DBエラー・他tenantの情報を出さない。
4. THE SYSTEM SHALL ASVS L1の適用/対象外・理由・証拠を記録し、ログはrequest_idとtenantを使って入口から保存失敗まで追えるようにする。氏名・本文・認証値をログへ出さない。
5. WHEN 利用者未選択で社員一覧を開く THE SYSTEM SHALL 401と利用者の選択案内を返し、社員データを表示せず、想定した開始状態を操作ミスの見出しで表示しない。
6. IF 新規登録で入力違反または社員番号重複となる THEN THE SYSTEM SHALL 400または409のまま登録formを表示し、有効な許可項目だけをescapeして保持する。未知項目・不正値・内部エラーは反射せず、再送でもCSRF・認可・一意性の検証を省略しない。
7. THE SYSTEM SHALL 社員一覧の横スクロール領域をキーボードでfocus可能にし、操作案内を関連付ける。閲覧者の詳細リンクは編集できると案内せず、表示上の制限とは別にサーバーで認可を行う。

### Requirement 7
**User Story:** As a learner, I want 層の違いをコードと検査で確認したい, so that フォルダー名だけのレイヤードにしない。

#### Acceptance Criteria
1. THE SYSTEM SHALL presentation → service → repositoryを閉じた依存とし、cmdだけで組み立てる。presentationからSQL/具体repository、repositoryからHTTP/serviceへの依存を検査で拒否する。
2. THE SYSTEM SHALL serviceに退職・部署変更等の業務判断を置き、repositoryにtenant-qualifiedな検索と保存の原子性を置く。境界そのものをmockで置き換えた試験だけで完了としない。
3. THE SYSTEM SHALL 全first-party TypeScript moduleに概要block comment、named function/class/method/type/interfaceとnamed test helperに日本語TSDoc（匿名test callbackは日本語シナリオ名）を付け、型・lint・整形・依存・秘密・ER図同期の検査をmake checkで実行する。
4. THE SYSTEM SHALL Code Tourに入口・主要関数・呼出元/先・入力/出力・Tx範囲を5〜8地点で残し、通信図・import図・migration由来のER図を分けて示す。

### Requirement 8
**User Story:** As a learner, I want 自分のPCで独立して起動・撤収したい, so that 01のデータや環境を壊さず比較できる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 開発・依存導入・build・型/lint/test・実行をDockerで行い、02専用のCompose project・network・SQLite volume、localhost:18002を使い、他教材が動作中なら起動を拒否する。停止してから起動し、他教材を自動停止・削除しない。
2. WHEN downと再起動を行う THE SYSTEM SHALL データを保持し、明示的なdestroyだけで02の専用資源を削除し、次回起動で冪等seedを再生成する。
3. THE SYSTEM SHALL 合成DBの整合したexport/restoreと直前の正常状態への復旧手順を示し、DB書込失敗の解除後の回復を実DBで検証する。
4. THE SYSTEM SHALL 実行時の外部API・外部認証・SNS接続・有料SaaSを持たず、AWS資源を作成しない。0.5GBのメモリ予算は実測と区別して報告する。

### Requirement 9
**User Story:** As a learner, I want 検証結果と自分の理解を区別したい, so that AIがいなくても変更できる状態を目標にできる。

#### Acceptance Criteria
1. THE SYSTEM SHALL G01〜G06の適用経路を実HTTP/DBで検証し、存在しないfile/job/event/cache/export経路は理由付きN/Aとする。
2. THE SYSTEM SHALL 正常CRUD相当、退職済み部署変更拒否、番号重複、version競合、越境、DB故障・回復をTDDと故障演習で確認する。
3. THE SYSTEM SHALL 部署検索の条件追加などの変更演習を用意し、修正が必要な層・不要な層を学習者が説明できるようにする。
4. THE SYSTEM SHALL Q01〜Q10ごとの証拠と未達を記録し、本人の起動・主要経路説明・AIなしの変更が未確認ならTier 1総合完了と宣言しない。UI自動操作は最新のbrowser方針に従い、実操作した範囲と未検証を分けて記録する。
