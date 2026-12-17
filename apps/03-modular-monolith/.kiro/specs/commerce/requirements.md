# Requirements Document

## Introduction

2026-12-17追記: [学習用の事業設定](../../../docs/discovery/README.md)を後から補足した。小規模文具卸の代理受注・在庫管理として既存45条件を維持し、課金等を追加しない。今後の段階判断は[委任運用](../../../../../docs/SDD_WORKFLOW.md)でagentが行い、以下の過去のユーザー本人の承認履歴と区別する。

03「モジュラーモノリス: EC」の実装要件。2026-12-16の03着手指示と既存計画、2026-12-17の03以降のログイン必須指示を引き継ぐ。2026-12-17、ユーザーが「この要件案とGo＋SQLiteで設計へ進める」と承認した（当初44条件、設計承認の2.6追加後は45条件）。その後のユーザー選択でRust＋Axum＋rusqliteへ変更した。業務・認証要件は承認済みのまま引き継ぐ。対象は店舗A/Bの合成データで動くローカル教材。要件承認をdesign/tasksの承認や実装完了とは扱わない。

## Requirements

### Requirement 1
**User Story:** As a learner, I want 業務モジュールの公開境界を追いたい, so that 水平な層分割と業務分割を比較できる。

#### Acceptance Criteria
1. THE SYSTEM SHALL catalog・inventory・ordersの内部実装を非公開とし、呼出元は公開APIだけで連携する。単一process・単一SQLite・単一配置を保つ。
2. THE SYSTEM SHALL 各モジュールの所有テーブルと許可依存を文書化し、他モジュールのinternal import・直接SQL参照・循環依存を拒否する検査と、その違反fixtureを用意する。
3. WHEN 注文または取消しが複数モジュールを更新する THE SYSTEM SHALL 一つのtransactionで確定または全rollbackし、各モジュールで独立commitしない。
4. THE SYSTEM SHALL tenantと操作主体を公開APIで必須とし、SQL・認可・versionの保証をHTTP表示や型だけへ委ねない。全業務共通のentity/汎用DI基盤は作らない。

### Requirement 2
**User Story:** As a learner, I want 商品を登録・参照・編集・販売停止したい, so that CRUDと履歴保護の境界を確かめられる。

#### Acceptance Criteria
1. WHEN 自店舗のeditorが商品を登録する THE SYSTEM SHALL tenant内で一意のSKU、商品名、category、整数円の単価と初期在庫を保存し、商品・在庫の片方だけを残さない。
2. THE SYSTEM SHALL SKUをASCII英数字/ハイフン1〜20文字、商品名1〜100文字、category1〜40文字、単価1〜1,000,000円、初期在庫0〜10,000個として検証し、文字項目はtrim後の空・制御文字・不正Unicodeを拒否する。
3. WHEN editorが商品を編集する THE SYSTEM SHALL 商品名・category・単価だけを期待version付きで変更する。SKUとtenantは変更できず、古いversionは409として保存状態を変えない。
4. WHEN editorが商品を削除する THE SYSTEM SHALL 販売停止として保持し、新規注文を拒否する。SKUは再利用せず、既存注文の参照・取消しは維持し、通常操作で商品や在庫を物理削除しない。
5. THE SYSTEM SHALL 注文確定時の商品名・単価・数量・合計を注文側へ保存し、後の商品編集や販売停止で過去の内容を変えない。

6. THE SYSTEM SHALL 販売停止分を含め商品を1tenant最大100件に制限し、到達時の登録を409で拒否する。公開APIで商品/在庫を合成する一覧の取得量を有限にし、黙った打切りやSKU再利用は行わない。

### Requirement 3
**User Story:** As a learner, I want 単品注文と取消しを操作したい, so that CRUD相当と在庫の原子性を体験できる。

#### Acceptance Criteria
1. WHEN editorが一つの商品を1〜99個注文する THE SYSTEM SHALL 現在の商品versionとサーバー側単価を確認し、在庫が足りる場合だけ減算と注文作成を同時確定する。入力の金額・tenant・状態は保存の根拠にしない。
2. IF 在庫不足・販売停止・古い商品version・金額範囲違反がある THEN THE SYSTEM SHALL 400/409相当の明示的な失敗を返し、在庫・注文・冪等記録の部分更新を残さない。
3. WHEN editorが注文を取り消す THE SYSTEM SHALL orderedからcancelledへ遷移し、在庫を一度だけ戻す。同じ取消しの再送は二重加算しない。別更新とのversion競合は409で拒否する。
4. WHEN editorがcancelledの注文履歴を削除する THE SYSTEM SHALL 履歴を非表示にする。orderedの削除は409で拒否し、内容・冪等記録を物理削除しない。注文のupdate/delete相当は取消し/非表示で満たし、確定数量や金額の直接編集は提供しない。
5. THE SYSTEM SHALL 在庫のversion付き補正を提供し、0〜10,000個を守る。取消しで上限を超える場合は409として取消しと加算の両方を行わない。注文・取消し・補正の競合後も在庫を負にしない。

### Requirement 4
**User Story:** As a learner, I want 再送と競合で二重注文しないことを確かめたい, so that モジュール間でも一貫した結果を保てる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 注文keyをtenant内で一意にし、keyと商品ID・数量・提示商品versionの組を注文と同じtransactionで保存する。keyは1〜64文字のASCII英数字/ハイフンとし、教材destroyまで保持する。
2. WHEN 同じtenantの同じkeyと同じpayloadを再送する THE SYSTEM SHALL 既存の同じ注文を返し、在庫を再度減らさない。現在の価格や販売状態が変わっていても確定した結果を維持する。
3. IF 同じkeyを異なるpayloadへ再利用する THEN THE SYSTEM SHALL 409で拒否し、既存注文と在庫を変更しない。他tenantの同じkeyを衝突と扱わない。
4. WHEN 独立した実DB接続から残在庫1へ異なるkeyで同時注文する THE SYSTEM SHALL 高々1件だけを成功させ、在庫非負と注文件数の一致を実DBで確認できる。
5. WHEN 在庫減算後・注文保存前に故障する THE SYSTEM SHALL 全rollbackする。同じkeyで故障解除後に再試行でき、保存失敗を成功redirectとして返さない。

### Requirement 5
**User Story:** As a learner, I want 検索・絞込・並び替え・ページを画面で使いたい, so that CRUDだけに留まらず読取経路とtenant条件を追える。

#### Acceptance Criteria
1. THE SYSTEM SHALL 商品/注文の一覧を切り替える管理画面と注文詳細の業務画面2種類に、ログイン画面を1枚加える。商品登録・編集・販売停止・在庫補正は管理画面内の小さいformで行い、顧客向けカート画面は作らない。
2. THE SYSTEM SHALL 商品名部分一致、category完全一致、在庫有無・販売状態filter、name/category/priceの許可sortと商品IDのtie-breakを提供する。在庫情報も公開APIで取得し、画面から他モジュールのSQLを読まない。
3. THE SYSTEM SHALL 注文の商品名snapshot検索、ordered/cancelled・履歴非表示filter、作成日時/合計金額sortと注文IDのtie-breakを提供する。照会で古い商品snapshotを書き換えない。
4. THE SYSTEM SHALL 一覧を既定20件・最大50件、offset page1〜1000に制限し、条件とsortを次/前pageで維持する。未知filter/sortを400で拒否し、空結果と未認証を別の案内にする。
5. THE SYSTEM SHALL 登録エラー時に許可した有効項目だけをescapeして再表示し、保存成功/拒否を画面で区別する。削除/取消しには確認を求め、狭幅・keyboardの主要導線も操作記録へ残す。

### Requirement 6
**User Story:** As a learner, I want 店舗と役割の境界を守りたい, so that モジュールや経路を変えても他店舗へアクセスできないことを確かめられる。

#### Acceptance Criteria
1. THE SYSTEM SHALL tenant A/Bと各editor/viewerを合成seedし、同じlocal product/order IDを別内容にする。tenant内の業務データは店舗共有とし、実顧客や個人所有の注文は導入しない。
2. WHEN 利用者がログインする THE SYSTEM SHALL パスワード検証後のserver-side sessionとDB membershipで所属を確定し、未認証は401、所属不一致・viewerの書込は403として副作用なしで拒否する。別主体へはログアウトと再ログインで切り替え、任意user IDの選択だけで認証しない。
3. IF Aの利用者が別テナントB専用の商品・在庫・注文を取得・更新・削除・注文・取消ししようとする THEN THE SYSTEM SHALL 404で拒否し、応答に他店舗のデータや存在を含めず、両店舗の保存状態を変えない。
4. THE SYSTEM SHALL list/detail/search/page/countとすべての公開module API・SQLでtenant条件を強制し、query/body/headerのtenant・role改変を認可に使わない。G01〜G06を入口経由で検証する。
5. THE SYSTEM SHALL POSTのOrigin/CSRF、8KiBの本文上限、許可項目/形式、値バインドSQL・識別子allowlist、HTML escape、安全なerror/logを共通規約どおり適用する。拒否後は下流呼出し0回と保存状態不変も確認する。

### Requirement 7
**User Story:** As a learner, I want ローカルで停止・復旧・撤収したい, so that 外部依存や不要な費用なしで失敗を体験できる。

#### Acceptance Criteria
1. THE SYSTEM SHALL 依存取得・build・静的検査・試験・実行をDocker内に閉じ、単一appと専用SQLite volumeをlocalhost:18003で使う。runtime上限0.75GiBを目安とし、M4/16GBで実測と限界を記録する。
2. THE SYSTEM SHALL 冪等seed、再起動での状態保持、独立した起動/停止/削除、合成データの再生成と復旧、別教材との起動排他を提供する。03以外のvolumeや無関係なcontainerを削除しない。
3. WHEN 新規注文flagを無効にする THE SYSTEM SHALL 新規注文の受理だけを停止し、既存注文のread/取消しと、成功済みkeyの同一再送は維持する。flagを認可やtenant分離の根拠にしない。
4. THE SYSTEM SHALL DB書込失敗や意図的なtransaction故障を安全な503等で検出し、解除後の回復を実操作で確認する。故障設定を通常のHTTP入力や公開endpointから切り替えられないようにする。
5. THE SYSTEM SHALL 外部API・有料SaaS・外部認証・AWS実利用を不要とし、AWS構成図と既存Terraformは参照に留める。リソース作成/配備は別の明示承認なしに行わない。

### Requirement 8
**User Story:** As a learner, I want AIなしで理解・変更できる教材を残したい, so that 試験成功だけを学習完了にしない。

#### Acceptance Criteria
1. THE SYSTEM SHALL ソフトウェア構成・import依存・AWS配置・主要操作のsequenceを区別し、公開API・Tx境界・SQL所有者・呼出元/先を実コードとCode Tourの5〜8地点へ対応させる。
2. THE SYSTEM SHALL 01のmain.goと同じ説明形式の日本語doc commentをnamed宣言/test helperへ適用し、理由・契約・副作用を記す。Rustではnamed table cases・共通fixture、実行/compile_fail doctest、代表benchmark・LLVM coverageをDocker/CIで実行し、Rustdocを用いる。Go固有のt.Helper/TestMain/race detectorを実施したとは扱わない。
3. THE SYSTEM SHALL migrationから実DBを生成してER/DDLを再生成・差分検査し、formatter・型相当検査・lint・依存違反fixture・secret scanと主要正常/拒否試験をmake checkとCIへ接続する。設定の存在だけで合格としない。
4. THE SYSTEM SHALL 内部実装変更と公開契約変更を比較する演習、故障の追跡と復旧、Q01〜Q10の証拠と未確認を残す。本人の起動/停止/削除・経路説明・AIなし変更が未確認ならTier 1総合完了と宣言しない。

### Requirement 9
**User Story:** As a learner, I want ローカルのpassword loginを体験したい, so that 認証とtenant/role認可の違いを実際に追える。

#### Acceptance Criteria
1. THE SYSTEM SHALL seedしたA/Bのeditor/viewerの利用者名・パスワードを検証し、成功時だけ業務画面へ進める。外部IdP・固定利用者の選択によるshortcut・自動loginを使わない。新規会員登録・メール・password reset・MFAは対象外とする。
2. THE SYSTEM SHALL 個別salt付きのpassword KDFを保守されたライブラリで利用し、passwordの平文保存・単純SHA hash・自作暗号を使わない。入力を128文字/512byte以内に制限し、trim/切詰めで別passwordに変えない。passwordと認証tokenを再表示・URL・ログ・教材へ出さない。
3. IF 未知利用者または誤passwordでログインする THEN THE SYSTEM SHALL 同じ401と一般化した失敗文言を返し、認証済みsessionや業務データを作らない。未知利用者も同じKDF検証経路を通し、ログイン試行回数・hash同時実行・追跡項目数を制限する。
4. WHEN ログインが成功する THE SYSTEM SHALL server生成のsession IDとCSRFを回転する。絶対期限30分・最大128sessionを上限とし、ログアウト・期限切れ・app再起動で失効する。古いcookieやログイン前のsession IDを認証済みとして再利用できない。
5. THE SYSTEM SHALL login/logoutを含む変更操作をPOST限定にし、許可OriginとCSRFを確認する。session cookieにHttpOnly/SameSiteを設定し、localhost HTTPでのSecure非適用を記録する。認証用routeを含む8KiBの本文上限・no-store・escapeを維持する。
6. THE SYSTEM SHALL 正常login・誤password・未知利用者・試行上限・session固定化/偽造・期限切れ・logout後の再利用拒否を実HTTP/実DBで試験し、実browserでもlogin→許可業務操作→logout→保護画面の拒否を確認する。下流呼出しと業務DBの副作用も照合し、認証試験のために認可を省略しない。
