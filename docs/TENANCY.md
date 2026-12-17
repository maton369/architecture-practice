# テナント分離の共通設計・体験仕様

2026-12-16のユーザー指示で01は簡素な基準教材として維持する。01には追加tenant要件と本書のG01〜G06を遡及実装せず、既存の所有者/role認可を維持する。01のtenant分離は未実装であり、合格と扱わない。

02〜25に適用するtenant-awareの最低契約と、05 Pool・06 Bridge・07 Silo・11 Cellの方式別の深掘り演習を定義する。適用教材でtenant A/Bと同一local IDの合成データを使い、IDが全体で一意だから偶然安全になる設計を避ける。05/06/07ではviewer/editor、11では各cellに2社ずつ計4社を用意する。

## 適用教材の最低契約

- 03〜25では[共通ログイン契約](COMMON.md#03以降のローカルログイン)で利用者名/passwordを検証した後に、02では既存の合成identity切替から、それぞれmembershipを確認し、信頼済み `TenantContext{TenantID, UserID, Role}` を作る。実際のIdPや外部認証は導入しない。
- 共有データのすべてのread/write、一覧件数、search、filter、sort、paginationへtenant境界を適用する。tenant_idはtenant条件の代わりにならず、clientが任意値で切り替えられない。
- 別tenantのresource IDは存在を示さず拒否し、返却値とDB・file・queue・projection等の副作用がないことを確認する。
- background job、event、file、cacheを持つ教材はtenant contextを伝搬し、処理・読み出し側で再確認する。持たない教材は追加せず、N/Aと理由を記す。
- 01の明示例外を除く計画と実装時テストにG01〜G06を適用する。T01〜T14は下記4方式の追加検査であり、未導入の経路はN/Aにする。

| ID | 操作 | 期待結果 |
| --- | --- | --- |
| G01 | A/Bへ同じlocal IDをseedし、一覧・詳細・検索・次ページを取得 | 各主体は自社の値だけを得て、件数・cursorにも他社情報が出ない |
| G02 | Aでquery/path/body/header内のtenantをBへ差替え、Aに所属しないtenantを選択 | tenant値だけでは切替わらず、未所属の選択は拒否される |
| G03 | AからB専用resourceのGET/UPDATE/DELETE/domain operationを実行 | 404相当。本文にBの存在を含めず、DB状態は不変 |
| G04 | A/Bで同時更新・重複操作を行い、Aの失敗やrollback後にBのデータを確認 | 一方のcontext・lock・transactionが他方へ混入せず、副作用はtenant内に限定 |
| G05 | CSV/export/file/job/event/projection/cache等、実装済みの追加経路でtenantを差替え | 他tenantのデータ・件数・成果物を返さず、経路がなければN/Aを記録 |
| G06 | viewer等の低権限主体が、自社の許可されたreadと禁止writeを実行 | 該当roleがある教材ではreadだけ成功し、禁止writeは拒否・状態不変。roleを使わない教材はN/A理由を記録 |

## 身元から保存先まで

```mermaid
flowchart LR
    U[ログイン済みユーザー] --> S[サーバー側session]
    S --> M[userのtenant所属とrole検証]
    M --> C[信頼済みTenantContext]
    C --> P[Pool: tenant条件 + RLS]
    C --> B[Bridge: allowlistから専用pool/role]
    C --> I[Silo: 固定tenantのappへ]
    C --> X[Cell: 割当cellへ + セル内行分離]
```

セッションIDはサーバー側の合成user/membershipへ対応する。選択中tenantがある場合も、そのuserが所属しているかをサーバーで検証する。path/query/body/headerのtenant_idは認証情報ではない。任意の `X-Tenant-ID` を信頼しない。所属のないtenant選択は403、別社のresource IDは存在を示さず404。viewerの更新は403。未認証は401。エラー本文や一覧件数から他社の情報を返さない。

HTTP入口→use case→repositoryへ型付き `TenantContext{TenantID, UserID, Role}` を渡す。context未設定の処理を拒否するAPIにする。repositoryは内部のjobやexportから呼ばれても同じ条件を要求する。ユーザーIDやresource所有者だけでtenant所属を代用しない。

Silo/Cellの共有入口は本人認証後に、期限・宛先を含む内部contextへ署名する。各appは署名と期限を確認した上で、固定tenant／受入tenant一覧を照合する。clientが同名headerを送っても入口で除去・再設定する。署名鍵は将来ローカル生成し生成専用領域に置き、リポジトリへ保存しない。内部APIをブラウザーに直接公開しない。署名を検証しただけでresource単位の認可を省略しない。

## 方式別の強制点

| 方式 | アプリ・保存 | 強制点 | 誤解しやすい限界 |
| --- | --- | --- | --- |
| Pool | 共通app・共通PG・共通table | 全SQLにtenant条件、RLSのUSING/WITH CHECK、複合PK/FK/一意制約 | 管理者／BYPASSRLSの接続では検証にならない。shared CPUの影響は残る |
| Bridge | 共通app・共通PG、専用schema/role | server管理allowlist→固定pool選択、roleごとのUSAGE/DML | 共通appは両社の接続情報を扱うため、プロセス侵害まで隔離するものではない |
| Silo | 専用app・DB・file volume | router＋固定tenant照合、volume/networkの非共有 | Composeは別アカウント・別カーネル相当ではない。共有入口は共通故障点 |
| Cell | 2社ずつ専用stackに配置 | router割当＋cell受入照合＋SQL tenant条件/複合FK | cell内はPool。セルを分けてもセル内認可を省略できない |

Poolでは専用のmigration ownerと、非ownerかつNOSUPERUSER/NOBYPASSRLSのapp roleを分け、FORCE ROW LEVEL SECURITYを使う。requestのTx開始後に `set_config('app.tenant_id', value, true)` で設定し、commit/rollbackで破棄する。policyはcontextなしなら行を許可せず、別tenant_idへのINSERT/UPDATEも拒否する。sessionレベルのSETで使い回さない。サーバーが信頼済みcontextから値を設定し、SQLの値はparameter化する。RLS設定を変えられるアプリ侵害まで保護すると主張しない。

Bridgeではschema名・role名・DSNはallowlist由来とし、client値を識別子としてSQLへ連結しない。role Aはschema Bの権限を持たず、相互のrole membershipも持たない。public schemaの不要権限を外し、search_pathは固定する。接続poolをテナントごとに分けるので、共通roleをSET ROLEで切り替える実装にはしない。migrationは全社への適用履歴を別々に記録する。

CellのSQLiteにはRLSがない。各repositoryのtenant条件と、tenant_idを含むPK/FKで防止し、越境テストで条件漏れを検出する。Pool教材のRLSがあるかのような説明はしない。

## データ経路ごとの適用

| 経路 | 今回扱う範囲 | 必須設計 |
| --- | --- | --- |
| 一覧・詳細・更新 | 全4教材 | 認可、tenant条件、同名IDでも混同しない |
| CSV出力 | Pool/Bridge | 同じrepository境界、件数・関連行も自社だけ |
| file／本文取得 | Silo | tenant専用mount内、任意path禁止、版/IDからserverで解決 |
| 会話・移動 | Cell | roomとmessageの所属、旧cellの受入停止、移動中書込停止 |
| cache | 今回未導入（N/A） | 将来導入時はtenantをcache keyに含め認可後に参照 |
| 非同期job／イベント | 今回の4教材は未導入（N/A） | 将来導入時は信頼済みtenantを保存して実行時再認可、出力も分離 |
| 検索基盤 | DB検索のみ | DB検索のtenant条件。別索引を追加するなら索引/結果にも同じ分離 |
| ログ | 全4教材 | tenant/request_idは追跡用。本文・認証情報・他社応答をログへ漏らさない |

## 必須の試験表

各試験でA/Bの独立sessionまたはcookie jarを使用する。応答だけでなくDB/fileの副作用も確認する。未導入経路はN/Aと記録し、試験のためだけにインフラを追加しない。

| ID | 操作 | 期待結果 |
| --- | --- | --- |
| T01 | 未認証で一覧・詳細・更新 | 401、データ・副作用なし |
| T02 | Aでログインしbody/query/path/headerのtenantをBへ差替え | 所属不許可は403、またはclient指定を使わずAとして処理。Bの情報は0件 |
| T03 | AがB専用resource IDをGET/UPDATE/DELETE | 404、Bに変更0件 |
| T04 | 同じlocal IDをA/Bにseedし一覧・詳細・更新 | 各sessionは自社の値だけを返す |
| T05 | Aのviewerが自社データを更新 | 403、状態不変 |
| T06 | AのresourceにBの関連IDを割当 | 拒否。関連FK/業務検証を両方確認 |
| T07 | A/Bの要求を100回交互、途中でDB例外とrollback | session・pool・Tx contextが他社へ持ち越されない |
| T08 | CSV・file・会話の直接URLやresource IDを差替え | 他社の本文・件数・出力を返さない |
| T09 | Poolのapp roleでtenant条件を外したSQL／他社tenant INSERT | RLSで他社行不可／書込拒否。管理者roleで代用しない |
| T10 | BridgeのA roleからB schemaをSELECT/UPDATE | DB権限拒否。SET ROLEでBへ移れない |
| T11 | Silo/Cellの入口で意図的に別宛先へ転送 | 宛先appがtenant不一致を拒否。再routingで他社へfallbackしない |
| T12 | Aテナント／cellを停止・単独削除 | Bの許可操作とデータが維持される（Pool/Bridgeは共有DB停止が全社に影響することも確認） |
| T13 | 一意制約違反、検索0件、404の本文を比較 | 他社名や他社resourceの存在を含まない |
| T14 | テナント削除／cell移動後に古いsession・URLを使用 | 削除・移動前の権限や保存先で成功しない。再認可・旧cell拒否 |

テナント境界はアプリ・DB・経路を組み合わせて確かめる。上記が通ることは、本番での完全な侵入耐性や法令対応の証明ではない。

参考: [AWS Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/)、[AWS Securityの分離モデル](https://aws.amazon.com/blogs/security/security-practices-in-aws-multi-tenant-saas-environments/)。
