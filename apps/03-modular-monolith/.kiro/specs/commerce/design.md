# Design Document

2026-12-17。要件とGo＋SQLiteでの設計着手はユーザー承認済み。ユーザーが「この設計と実装順序で進める」と承認済み。その後、ユーザーがバックエンドをRust＋Axum＋rusqliteへ変更した。商品100件capを要件2.6へ転記した。承認済みの10段階をtasksへ対応させ、TDDで実装する。

## Overview

業務設定は[小規模文具卸の事業仮説](../../../docs/discovery/README.md)。2026-12-17にagentが既存要件との対応をレビューし、追加機能0・既存設計維持と判断した。SDDの段階判断はユーザーから委任済みで、次の段階へ進むための確認待ちを挟まない。課金・広告の仮説は実装契約に加えない。

1つのRust/Axum HTTP appにcatalog・inventory・ordersと、それらを調整するcommerceを置く。identityはローカルログインの補助モジュールとし、別認証serviceやOIDC基盤にしない。ログイン1枚＋業務2種類。HTML formとtemplateを使い、画面をReact SPAへ分離しない。

依存方向とテーブル所有権を先に決め、公開module API・実SQLiteのtransaction・違反fixtureで境界を確かめる。方針の理由は[ADR 0001](../../../docs/adr/0001-go-http.md)、[0002](../../../docs/adr/0002-module-transactions.md)、[0003](../../../docs/adr/0003-local-login.md)、[0004](../../../docs/adr/0004-docker-runtime.md)へ集約する。

## Architecture

```mermaid
flowchart TB
    Web[HTTP middleware / HTML] --> Auth[identity 公開API]
    Web --> C[commerce ユースケース / 読取の合成]
    C --> U[uow transactionとScoped APIの生成]
    U --> P[catalog 公開API]
    U --> I[inventory 公開API]
    U --> O[orders 公開API]
    P --> PS[catalog内部SQL]
    I --> IS[inventory内部SQL]
    O --> OS[orders内部SQL]
    Auth --> AS[identity内部SQL / session]
    PS --> DB[(単一SQLite)]
    IS --> DB
    OS --> DB
    AS --> DB
```

論理モジュールはコンテナに分けない。catalog/inventory/ordersを別crateにし、内部storeをprivate moduleとして公開APIだけを使う。言語のprivacyとCargo依存検査で境界を守る。Rustへの変更は[ADR 0005](../../../docs/adr/0005-rust-backend.md)を正とする。

uowはrusqlite ConnectionからTransactionを作り、同じTxに束縛したcatalog/inventory/ordersの公開操作をScopeへ格納する。commerceへTransaction・Executor・任意SQL実行口を渡さない。Scopeは高階のcallbackの借用寿命だけ有効にし、外への持出しをコンパイルエラーにする。各moduleは自分のSQLだけを実行し、commit/rollbackしない。uowのmodule APIへの依存は意図した結合である。

依存検査はCargo manifestの許可graphとsyn ASTを使う。module間の直接依存・private import・循環、web/commerceのSQL実行、uow以外からのTx束縛、他moduleのtable参照を違反fixtureで拒否する。業務SQLは各moduleのstore.rs内の固定literalと値バインドへ限定する。migrationの複合FKは明示した例外であり、業務SQLで他moduleを読む許可にはしない。解析だけで意味まで証明したと扱わず、所有表と実試験も照合する。

## Components and Interfaces

以下はRust実装の責務とAPI。同期DB/KDFは上限付きspawn_blockingに閉じ、Tx/lockをawait越しに保持しない。

| 要素 | 入口・主な操作 | 責務・呼出先 |
|---|---|---|
| web binary | serve / init-auth / inspect / backup / restore / health / smoke | config、DB、moduleとHTTPの組立て。HTTP handlerへDBを渡さない |
| web | login/logout、商品/注文のGET/POST | timeout/本文上限→session/Origin/CSRF→identity認証・認可→commerce。入力金額やtenantを権限にしない |
| identity | Auth.login / actor / logout、Actor.require_read / require_edit | hash検証・所属照合・session回転/失効。Actorのtenant/role/sessionは非公開field。zero/失効Actorを拒否する |
| commerce | Commerce.create_product / update_product / archive_product / adjust_stock / place_order / cancel_order / hide_order / catalog | 複数moduleの呼出順と業務失敗を調整。SQLなし。すべての入口でActorを要求する |
| uow | within(db, actor, mode, callback) | Tx開始、Scoped公開APIの組立て、成功時commit・失敗時rollback。callback外でScopeを保持しない |
| catalog | Api.create / get / list_bounded / update / archive | 自社商品とversion・SKU一意性。inventory/ordersのSQLを読まない |
| inventory | Api.initialize / get / list_bounded / adjust / reserve / release | 商品ごとの在庫・version・0〜10,000条件付き更新。catalogの情報は公開契約の検証済み入力で受ける |
| orders | Api.find_key / create / get / search / cancel / hide | snapshot、冪等payload、状態/versionと履歴非表示。価格や在庫を自分のSQLで取得しない |
| db / migration / schema-docs | open / migrate / seed / generate | 接続設定・schemaと合成fixtureの管理、実migration由来のER/DDL。業務処理は所有moduleへ残す |

**一覧を合成する方法:** 商品名/categoryと在庫状態を同時filterしてからpageを切る必要がある。03では販売停止分を含め商品をtenantごと最大100件に制限するとし、catalogが最大100件、inventoryが同じID群の最大100件を返す。commerceがsnapshot内で結合・filter・sort・pageを行い、返却は最大50件にする。cap到達時の新規登録は409、SKUの再利用や黙った打切りはしない。この上限は承認済みの設計条件であり、承認済みの要件2.6に反映した。

これで他moduleへのSQL JOINや新しいprojectionを増やさず、filter後の件数/pageを正確にする。代償は全商品を読むことと小さい登録上限で、大規模検索向けの設計ではない。ordersの一覧は自身のsnapshotだけをSQLで検索・sort・LIMIT/OFFSETし、現在の商品情報へJOINしない。

画面はGET /login、GET /commerce?view=productsまたはorders、GET /orders/{id}。商品編集・在庫補正は管理画面内の対象formだけ展開する。変更はPOST /login、/logout、/products、/products/{id}、/products/{id}/archive、/products/{id}/stock、/orders、/orders/{id}/cancel、/orders/{id}/hideに限定する。成功は303で表示へ戻す。失敗の登録formは許可した有効項目だけをescapeして戻し、password・tenant/role・古いversionを新しい値へ差し替えない。

## Data Models

| 所有者 | 表・主な制約 |
|---|---|
| identity | users: unique username、algorithm/version/cost/salt/hashを含むPHC string（[ADR 0006](../../../docs/adr/0006-password-hash-format.md)）。memberships: usernameごと1店舗のPK/FKとtenant/roleのallowlist。tenant/roleはseedの固定定義から選ぶ |
| catalog | catalog_products: (tenant_id, local_id) PK、(tenant_id, sku) UNIQUE、name/category/price、archived、version>0 |
| inventory | inventory_stock: (tenant_id, product_id) PK/FK、available_quantity 0〜10,000、version>0 |
| orders | orders: (tenant_id, local_id) PK、(tenant_id, request_key) UNIQUE、product_id、提示product_version、quantity、商品名/単価/合計snapshot、ordered/cancelled、hidden、version>0、UTC作成時刻 |

SKUと注文keyは通常削除しない。CHECKで整数/範囲と、hiddenはcancelledのみ、合計=確定単価×数量を守る。外部キーにtenantを含める。商品名等のUnicode文字数は入力境界でも検証する。商品IDはtenant内で採番し、SKUとは区別する。

業務seedは冪等とし、A/Bの同じ商品/注文IDに異なる内容、B専用ID、ページ送り用の商品を用意する。既存編集を上書きしない。passwordはソースやREADMEへ固定しない。初回のinit-authをDockerの対話入力で行い、合成editor/viewerのpasswordを非表示入力してhashだけを保存する。未初期化時は業務を開始できないことを案内する。試験は独立DBへ専用の合成passwordをメモリから設定し、普段のpasswordを取得しない。

sessionは上限付きプロセスメモリ。CSPRNGの32byte ID、ログイン前のCSRFとログイン成功後のID/CSRF回転、30分絶対期限、最大128session。logoutで既存Actorも無効にし、再起動では全sessionが失効する。業務DBをrestoreしてもsessionは引き継がない。

### 原子的な注文と再送

```mermaid
sequenceDiagram
    participant H as HTTP
    participant A as Identity
    participant C as Commerce
    participant U as UoW / SQLite
    participant P as Catalog
    participant I as Inventory
    participant O as Orders
    H->>A: sessionから認証・所属/roleを照合
    A-->>H: 非公開fieldのActor
    H->>C: PlaceOrder actor / product / qty / version / key
    C->>U: BEGIN IMMEDIATE
    C->>O: FindByKey actor / key
    alt 同じpayloadの成功済みkey
        O-->>C: 保存済みの同じ注文
    else 未使用key
        C->>C: 新規注文flagを確認
        C->>P: FindSellable actor / id / version
        P-->>C: server側の商品名と単価
        C->>I: Reserve actor / id / qty
        I->>U: 自社在庫の条件付き減算
        C->>O: Create actor / snapshot / key
        O->>U: 注文とpayloadを一体保存
    end
    C->>U: 成功ならCOMMIT、途中失敗ならROLLBACK
    C-->>H: 確定結果または安全な失敗
    H-->>H: 成功時だけ303
```

同じkeyでもpayloadが違えば409。冪等記録は注文そのものに置き、別serviceや別cacheへ分散しない。flag/現在の商品versionの確認より先に成功済みkeyを照会するため、価格変更・販売停止・flag停止後でも同じ再送は既存注文を返す。

取消しも同じTxで注文と在庫を更新する。cancelledの同操作再送は既存結果で、在庫を増やさない。orderedからの取消しは期待注文versionを照合し、在庫上限超過なら両方をrollbackする。hiddenは取消済み注文を一覧から隠す操作で、keyと詳細snapshotは保持する。

## Error Handling

400: 形・文字・範囲・未知field/query、401: 認証なし/失効/誤password、403: role/所属/Origin/CSRF、404: 自社から見えないID、409: SKU/key競合・在庫不足・状態/version・商品cap、413: 本文超過、429: 試行/資源上限、503: DB故障/新規注文flag停止。未知内部例外はSQL/stack/入力を含めず503にする。

SQLiteのbusyは有限のbusy_timeoutで扱い、再送可能な競合/一時失敗を成功と混同しない。アプリが要求全体を黙って自動再実行することはせず、ユーザーは同じ注文keyで再送する。故障試験は専用の起動mode/テスト用依存で在庫減算後にerrorを返し、実Txをrollbackする。通常HTTPのquery/headerから故障を注入しない。

## Security

- 認可: identityがpassword/sessionとDB membershipを確認する。内部でだけ生成できるActorをmodule APIへ要求し、各APIと保存層でもActorの期限/失効/roleを検査する。業務SQLは必ずActor由来tenantをWHERE/PKへ含める。zero/失効Actorを拒否する。HTTP入力からActorを復元しない。所属やroleの編集UIは作らず、所属不一致は403、他社専用IDは404。任意のX-Tenant-IDを信頼しない。
- 返す項目: SKU、商品名、category、価格、在庫、状態/version、操作用local IDと自社注文snapshotだけ。password/hash/salt、session ID、他社件数は返さない。session cookie/CSRFは用途を限定し、passwordは再表示しない。
- 取得量の上限: page20/最大50/page1000。catalog合成は上記の最大100件。body8KiB、password設定8〜128文字/512byte（照合時の短い誤入力は通常の不一致）、rate/session/hash同時実行を制限する。SQLは値引数、sortは固定マッピング。unknown fieldとmass assignmentを拒否する。
- passwordは[ADR 0003](../../../docs/adr/0003-local-login.md)のArgon2id。未知利用者もdummy hashを検証する。本人が入力したpasswordはtoken/HTML/ログ/初期化成果物へ残さない。
- login/logoutを含む全変更はOrigin＋CSRF、CookieはHttpOnly/SameSite=Strict、no-store、HTML escape、CSP/nosniff/referrer-policyを設定する。02で実formを妨げたno-referrerの設定を持ち込まない。localhost HTTPのSecure/HSTS非適用と公開TLSとの差を明記する。
- request IDはserver生成。ログはrequest ID・固定操作種別read/change・statusに限定し、tenant、body、Cookie、password、CSRF、SQLを出さない。hash検証数は計数できても値をログへ出さない。

## Invariants and Impact

- **不変条件:** tenant/SKU/keyを移動・再利用しない。在庫非負、注文と在庫の同時確定、同key同payloadは同じ注文、取消しの在庫返却は一度だけ。確定snapshotを商品更新で変えない。各条件を実DBとHTTPの拒否側まで検証する。
- **影響範囲:** 03、共通起動/検査ツールの03対応、Rust規約に従う検査設定、CIの03 job、教材と状態表示。01/02の業務コードを変更せず、04以降のアプリは実装しない。全23計画へのlogin契約参照は別の文書/検査変更として保持する。
- **代替案:** moduleごとに別DB、任意SQL Executorの共有、横断JOIN、CQRS projectionは今回採らない。SQLiteの単一writer、uowの型への結合、100商品capは学習用の代償として説明する。Kubernetes/ORM/DIは加えない。
- **AWS:** 既存03 TerraformのEC2/EBSとSSM経路を引き継ぐ。認証は同じappと専用diskに収まり、Cognito等の有料依存や新しいAWS資源を追加しない。将来配備時には別の明示承認と公開/認証の再設計が必要。

## Testing Strategy

以下の順序は承認済みで、tasksへ受入条件番号を対応させた。Redを実行してから機能を実装する。各段階で型相当/formatter/lintを実行する。

1. Docker dev/runtime・Cargo manifest/lock・実compiler/lint・コメント/依存検査の違反fixture・root/CIへの接続を用意する。runtimeの起動は02停止後だけ。
2. migration/seed・値バインド・tenant複合key・制約を実SQLiteで試験し、ER/DDLの生成と同期検査を作る。
3. identityのKDF・不正hash/未知利用者・Actor偽造/失効・session/rateの試験、対話初期化とlogin/logoutを実装する。時計を注入して期限を確認し、待機sleepへ依存しない。
4. catalogのCRUD/100件上限とinventoryのversion/条件付き操作を、各moduleの公開APIと実DBから試験する。
5. ordersのsnapshot/key/状態を試験し、uowとcommerceで登録時の初期在庫・注文・取消し・非表示を結合する。独立2接続の競合と途中故障のrollbackを必ず確認する。
6. 公開APIでcatalog/stockを合成する検索・filter・sort/page、orders単独の照会を作り、誤ったfilter後pageや他社件数漏れを拒否する。
7. HTTP middleware・formと3画面を実装する。login必須、CSRF、全POSTの拒否後呼出し0回/DB不変、password非反射、成功済みkeyとflag停止を入口から試験する。
8. 起動/保持/停止/削除、合成DBのsnapshot/restore、書込不能からの回復、host HTTP/実TCP smokeを専用データで確認する。
9. 一時DBの実MCPでlogin→商品CRUD→注文→取消し→logout、誤password/重複/狭幅/keyboardを確認する。画像はGit除外、操作/AXと未確認を記録する。
10. Code Tour/構成・AWS・sequence/ADR/debugging/演習・品質対応を実コードへ揃え、Docker内make checkとGitHub CI、自己レビューを通す。本人の説明・AIなし変更は別の未確認として残す。

Rustではnamed table cases、共通fixture、実行/compile_fail doctest、主要操作の安定版benchmark、LLVM coverageを含める。nextestとdoctestを別に実行する。Goのrace detector・t.Helper・TestMainを模倣しない。テスト数やcoverageを人の理解の証明としない。
