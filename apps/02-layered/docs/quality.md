# 02の品質と検証範囲

2026-12-15作成、2026-12-16更新。合成データだけ・本人だけのlocalhost教材。目標は[Tier 1 Q01〜Q10](../../../docs/QUALITY_TIER1.md)。実装/自動検証と本人の操作/理解を分ける。実行記録は[exercise-log](exercise-log.md)。

2026-12-16に追加したSQL・HTTP境界の規約に対する[セキュリティ監査](security-audit.md)を実施した。拒否後の業務呼出し・両tenant不変、実driverの値バインド、実TCPの本文上限、HTML属性escapeとログの検証を追加し、raw importを実ESLintで拒否する。監査の範囲・限界・故障を検出できる証拠は監査書へ集約する。本人の操作・理解の未確認は継続する。

後続の[UI/UXレビュー](ui-ux-review.md)で実formの利用者切替が403となる不具合を発見し、Referrer-PolicyとOrigin検査の組合せを修正した。MCPで正常操作を再確認した。画像は後続のユーザー指示でローカル保持・Git除外とし、READMEは操作記録へ案内する。旧記録のUI未実施はそれぞれの作業時点の状態であり、現在の確認範囲と未確認はUI/UXレビューを正とする。

| 条件 | 実装・確認の証拠 | 本人の確認・制約 |
|---|---|---|
| Q01 起動/停止/削除 | Docker dev/runtime、固定digest、排他launcher、専用volume、health、smoke。lifecycleの結果はexercise-log | 本人の手動起動/再起動/削除は未確認 |
| Q02 主要整合性 | repository/service/HTTPの実SQLite試験。番号重複、状態遷移、古いversion、独立2接続、書込失敗と回復 | 網羅的な実業務の検証ではない |
| Q03 認可 | DB membership、全業務SQLのtenant、最大50件/page1000、8KiB、最小DTO。G01〜G06は下表 | 合成利用者切替は実認証ではない |
| Q04 秘密/再現性 | package-lock、固定runtime/scanner、開発Pythonの固定版、ignore-scripts、env除外、gitleaks。npm auditの本番依存は2026-12-16検出0 | ソース/lockは[実装commit cb9b2ff](https://github.com/maton369/architecture-practice/commit/cb9b2ff0dec4f51753c777e9d07f0fb47d1faf3d)と[PR #10](https://github.com/maton369/architecture-practice/pull/10)に記録済み。Gitの記録とscan結果を区別する。auditは将来の安全やOS全体の不存在証明ではない |
| Q05 型/lint/境界 | Docker内make check。tsc、recommendedTypeChecked、TSDoc構文・独自コメント/層、Prettier、違反fixture、実ESLint設定の回帰試験 | 設定存在だけで合格にしない。全体結果は下の記録 |
| Q06 Web防御/上限 | Origin/CSRF、escape、CSP/nosniff/no-store、timeout、120要求/分、128session/30分、512MiB、ログ保存量上限 | 公開TLS・本番認証なし。ASVS適用範囲は下表 |
| Q07 故障検知/復旧 | host公開health＋container内CRUD smoke、read-only volumeの503、同一containerのhealthと実image IDによるcheckpoint、停止前にimageを準備するrollback、safe error/request_idログ | image rollbackはDBを戻さない |
| Q08 合成データ再生成 | 冪等seed、停止付きSQLite snapshot、schema/digest・integrity/FK・fixture照合後の置換、破損/symlink拒否試験 | 全合成データは破棄可能。実データのbackup設計へ転用しない |
| Q09 人の理解 | README、ADR、Code Tour8地点、依存/通信/sequence図、migration生成ER、debugging、変更演習、MCPでの実UI主要導線/desktop・狭幅の記録 | 本人の説明・AIなし変更・本人の操作は未確認。MCPの確認範囲はUI/UXレビューに限定 |
| Q10 コメント | TSのnamed helper/class/method/type/interfaceの日本語TSDoc、moduleの概要block、mjsのJSDoc、匿名testの日本語シナリオ。欠落を実ESLintで拒否。外部ライブラリ/パターン/設定値の理由も使用箇所に補足 | 内容の正確さ/有用性と本人の理解はlintだけで証明しない |

## テナント分離

| 共通条件 | 証拠と適用範囲 |
|---|---|
| G01 同じlocal ID、一覧/詳細/検索/次ページ | repository.test.tsとhttp.test.ts。A/Bのid=1が別内容、件数やpageも自社のみ |
| G02 外部tenant/roleの改変 | HTTPのquery/bodyは未知キー拒否、headerは認可に不使用。所属しないfixture会社は403 |
| G03 他社専用resource | AからB専用900へのread/update/全4状態操作が404、Bの内容/永続状態は不変 |
| G04 並行/重複/rollback | 独立2DB接続の同version保存、並行Fetch要求、Aの失敗後のB状態、採番Tx rollback |
| G05 追加経路 | HTTPのCSV/export/upload/file/job/event/projection/cacheは未実装でN/A。運用snapshotは停止下の全tenant用特権CLIでHTTP非公開。固定パス・symlink/破損/異schema拒否を検証 |
| G06 viewer | 自社read200、登録/更新/全状態操作403、DB不変。内部contextなし/role偽造もrepositoryで拒否 |

Pool/Bridge/Silo固有のT01〜T14は02ではN/A。02の共有SQLiteの行条件を、本番DBのRLSや物理分離と同一視しない。

## ASVS L1の適用

Skills同梱のASVS 5.0.0を照合した選別記録。一般公開/実認証の適合宣言やASVS認証ではない。L2のSameSite/HttpOnly等も教材のcookie保護として実装したが、全L2達成とはしない。

| 章・代表要件 | 適用/対象外と証拠 |
|---|---|
| V1: v5.0.0-1.2.1/1.2.2/1.2.4/1.2.5 | Hono html escape、URLSearchParams/数値ID、parameter化SQL、subprocess argv。HTTPのXSS/SQL文字列試験 |
| V1: 1.2.3/1.3.1/1.5.1 | 実行JSの動的生成、HTML editor、XMLはなし。入力HTMLをraw描画しない。JSONは標準serializer |
| V2: 2.1.1/2.2.1/2.2.2/2.3.1 | 要件の入力契約、Zod/Unicode/範囲、service状態/version、DB制約と拒否試験 |
| V3: 3.2/3.4/3.5、特に3.5.1 | 文脈別Content-Type、CSP/nosniff、POST限定更新、Origin＋CSRF。CORS preflightを認可に使わない |
| V3: 3.3.1/3.4.1、V12 | localhost HTTPのためSecure-prefix cookie、HSTS、公開TLSはN/A。外部公開時にTier/HTTPS/認証を再設計 |
| V4 | HTML/CSS/JSONの文字コードを明示。GraphQL/WebSocketなし |
| V5 | Webのupload/downloadはなし。ローカルsnapshotの通常file/schema/整合性を検査し、HTTPからpathを受けない |
| V6/V9/V10 | password/実認証/JWT/OAuth/OIDCなし。合成fixtureを本番認証と呼ばない |
| V7 | crypto.randomBytes、server session、30分期限、切替/ログアウト時の回転、偽造/失効cookie拒否。sessionは再起動で失効 |
| V8: 8.1.1/8.2.1/8.2.2/8.3.1 | 権限表はrequirements/design、serviceのeditor、SQLのmembership/tenant。G01〜G06試験 |
| V11 | 自作暗号を作らずNode標準CSPRNG/timingSafeEqual。鍵管理/公開鍵暗号/保存暗号は対象外 |
| V13/V14/V15 | 非root/専用volume/環境分離、最小DTO、秘密非出力、版とlock、依存更新時の再検査。OS・依存全体の外部監査は未実施 |
| V16/V17 | L1の範囲に加えて共通条件でgeneric errorと安全なログ。WebRTCなし |

再開時に採用版と既知脆弱性を確認し、影響する修正版が出たら更新・全検証する。auditだけで不存在保証をしない。UIの実描画/操作と本人の理解は別途確認するため、総合Tier 1完了は宣言しない。Git/CIの確定結果は[PR #10](https://github.com/maton369/architecture-practice/pull/10)と演習記録を参照する。

## 自己レビューと過剰設計

2026-12-16にTSDoc構文検査と型検査の拒否試験を追加し、Docker内の50件と共通37件が成功した。設定があるだけで型安全と扱わず、実compiler/実lintの診断を確認する。共通quality-tierのTier 1補助スクリプト7/7と、これらの実検査は別の証拠。技術別dev-tipsのNode Tier 1要件に従い、CIのchecks02でも同じ経路を実行する。その後、[実装commit cb9b2ff](https://github.com/maton369/architecture-practice/commit/cb9b2ff0dec4f51753c777e9d07f0fb47d1faf3d)の[CI #49704421031](https://github.com/maton369/architecture-practice/actions/runs/49704421031)で02 Docker・共通/01・配備なし確認の全3 jobが成功した。追記後の最終headの結果は[PR #10](https://github.com/maton369/architecture-practice/pull/10)で確認する。

serviceは単なる転送だけでなく退職/部署/versionを判断し、repositoryはtenantと原子性を担当する。3層を3台に分けず、キュー/ORM/DI/SPAを増やさない。01にも層に似た分割があること、別stackが性能比較の条件を変えることを教材へ明記した。DB snapshotをユーザー向けexportと混同せず、特権CLIの境界を分けた。テスト成功と人の理解を同じチェックにしない。

## commit時の秘密検査

git-secretsのproviderがSQLの主キー宣言を誤検知する環境では、rootの`.gitallowed`で初期migrationと生成ERの5種類のDDL行だけを、pathと行末まで固定して許可する。別pathや同じ行に追記された値は許可しない。gitleaksとcommit hookは有効なまま維持する。変更対象92ファイルのgit-secrets検査、許可行のpath/行末境界、架空のAWS access key形式の拒否を確認した。02追加時に既存01の許可設定を上書きしたため全ファイル検査に回帰を起こしていた。既存設定を復元し、01・02の許可と別path/追記の拒否を回帰試験へ追加した。既存許可の範囲は広げない。全ファイル（未追跡ソースを含みignore対象を除く）のgit-secrets検査と、架空access-key形式の拒否を確認した。

## host公開経路の追加検証

container内smokeだけでは、Engine 29.9.2のinternal-only networkでhost公開portが生成されない問題を検出できなかった。専用の通常bridgeと127.0.0.1だけへの公開へ修正し、hostのhealth 200とCRUD smokeの成功を確認した。外向き通信のnetwork強制遮断は保証しない。launcherの追加3試験は修正前の2失敗/5 error（subtestを含む）から、既存を含む18試験の成功を確認した。CIにもruntimeの起動・host/CRUD smoke・常時停止を追加した。最終headの結果はPR #10を参照する。

## 共通必須機能の対応

2026-12-16の継続実装。[COMMON](../../../docs/COMMON.md)と[CAPABILITIES](../../../docs/CAPABILITIES.md)に照合した。01はユーザー指示により簡素な基準のままとし、02の最小要件を省略する理由にはしない。業務コードの変更はpresentationだけで、DB schema・tenant・状態/version契約は維持した。

| 必須項目 | コード・自動試験 | 実画面の確認 |
|---|---|---|
| CRUD相当 | serviceのcreate/get/update/transition、repositoryのSQL、HTTP試験。削除は退職者のarchive、復元はrestore | 登録・詳細・部署編集・退職・削除・復元・復職を実操作 |
| 一覧・検索・絞込 | list schemaとrepository.list。氏名部分一致、部署完全一致、status/archived、件数のtenant境界 | 氏名＋部署で1件、退職＋削除中だけで1件、通常一覧から非表示 |
| 整列・上限page | name/department allowlist、ID tie-break、既定20/最大50/page1000、repository/HTTPの拒否試験 | 部署・氏名順の選択、3件表示で次/前、条件保持と行の変化 |
| 合成identity・権限 | Sessions→identify→membership、service editor、repository再認可。security試験は拒否後のDB不変も確認 | A閲覧者の読取、保存buttonなし、所属不一致403、Bへの正当切替、logout |
| tenant分離 | A/Bの同じlocal ID、B専用900のread/write404、副作用不変、全業務SQLのtenant条件 | 同じ詳細URLでA001/B001、B一覧は2件。直接改変の拒否はHTTP/実DBの試験 |
| validation・安全なerror | Zod、Origin/CSRF、escape、番号一意、8KiB、form-recovery試験4件 | 初回401案内、重複409、番号修正で再登録。許可した有効項目だけ保持 |
| 永続化・主要整合性 | 実SQLite、再接続/冪等seed、独立2接続version競合、書込失敗・回復、snapshot | 複数ページ間で変更値を参照。再起動/競合/故障は既存の実TCP・DB演習記録 |
| 固有の業務操作 | 退職部署変更禁止、在籍中archive不可、番号再利用不可、restoreとreinstateの分離 | 復元直後は退職、別操作で復職、各保存でversion更新 |
| 安全な追跡 | server生成request IDとallowlistログ、security試験 | browserのheader/body値は非収集。ログの契約はHTTP試験で確認 |

追加したform-recovery試験はRed 4失敗→Green 4成功。失敗時にも本文/CSRFをassertionへ出さない。実UIは[レビュー](ui-ux-review.md)と[8captureの追加証拠](ui-review-followup-evidence.json)へ対応付けた。集計・CSV・一括処理・queue・cacheを全app必須とせず、担当教材で学ぶ。本人の操作/理解・AIなし変更は未確認のままであり、技術検証と総合Tier 1完了を区別する。

今回の最終Docker内make checkは63試験・共通48試験、型/lint/TSDoc/整形/build/ER同期/secret scan/計画・metadata・Python検査が成功した。今回の差分のGitHub CIは未実行。通常の02へ既存volumeを保持して反映し、host公開healthと実TCP smokeも成功した。smokeは専用の合成社員を通常DBへ追加する既存の契約である。一時UI確認用app/DBは破棄した。

2026-12-16の追加指示で全教材のscreenshotsフォルダを例外なくGit除外にした。READMEから画像の埋込みを除き、操作記録とAXの証拠は維持する。履歴中の画像掲載済みという記述は指示変更前の状態を表す。
