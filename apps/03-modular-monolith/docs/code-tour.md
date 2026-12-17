# 03 Code Tour

Rustの基本構文ではなく、このアプリで責務と処理経路を追う順番を示す。全体は[実装構成](architecture.md)、DBは[生成ER](schema/erd.md)。

1. [web/src/main.rs](../crates/web/src/main.rs): settings→Database→Auth/Commerce→WebState→routerの組立て。初期化とKDFはspawn_blocking、通常の受信はAxum。init-authは対話入力、health/inspect/backup/restoreは運用入口。
2. [web/src/lib.rs](../crates/web/src/lib.rs): 登録済みroute→8秒timeout→共通安全header。WebState.runは4個のpermitを持ち、同期DB/KDFをasync workerから分ける。timeout後も開始済みblocking処理はabortされず、permitを処理完了まで保持する。
3. [security.rs](../crates/web/src/security.rs)と[input.rs](../crates/web/src/input.rs): Origin完全一致、Cookie、本文8KiB、厳密UTF8/percent decode、duplicate/未知field、CSRF。拒否にpassword/SQLの値を含めない。各POSTは操作別allowlistを共通form入口へ渡す。
4. [mutations.rs](../crates/web/src/mutations.rs): loginはpasswordを実検証してsessionを回転。業務ではchange→Auth.actor→require_edit→Commerce。入力を身元/roleへ変換しない。viewsは公開DTOをAskamaへ渡し、HTML escapeを保つ。
5. [identity](../crates/identity/src/lib.rs): password.rsでPHCのalgorithm/version/cost/salt/hash長を確認して実Argon2idを検証する。未知userもdummyを検証する。state.rsは最大128session/256bucket、username失敗5/min・IP総試行20/min。KDFは別途最大2個。actor.rsの非公開Grantはlogoutで失効を共有する。
6. [application](../crates/application/src/lib.rs): 商品/初期在庫、注文/在庫減算、取消し/在庫返却を調整する。自分のSQLは持たない。商品一覧は最大100件の公開DTOを同じsnapshotで結合し、filter→sort→pageの順に処理する。
7. [uow.rs](../crates/application/src/uow.rs): 唯一の業務commit所有者。読取はDeferred、書込はImmediate。Scopeに同じTransactionを借用する3つのApiを入れ、callback成功時だけcommitする。途中errorはTransactionのDropでrollbackする。
8. [catalog](../crates/catalog/src/lib.rs)・[inventory](../crates/inventory/src/lib.rs)・[orders](../crates/orders/src/lib.rs): ApiはActor/Transactionの借用だけを保持し、Connectionを外へ返さない。private storeの固定SQLは所有tableとtenantだけを扱う。migrationの複合FKだけが意図した横断schema依存である。

## 注文の一本を追う

POST /orders → form防御 → changeでActor/role → Commerce.place_order → private place_with_hook → uow.within。最初にorders.find_keyを呼び、同じpayloadの成功済みkeyなら既存注文を返す。未使用keyだけflag、catalogの商品状態/version、inventory.reserve、orders.createの順に進む。価格/商品名はcatalogの公開結果からsnapshotへ保存する。

reserve後にerrorを返す故障試験では注文もkeyも保存されず、在庫も元へ戻る。成功済みkeyは、後で価格や販売状態が変わっても再予約しない。取消し再送はstateを見て在庫返却を繰り返さない。

## コンパイラーと追加検査の役割

crate privacyが他moduleのstore importを拒否する。uowのcallbackはfor<'scope>により、戻り値を借用Scopeの寿命から独立させる。[実compiler検査](../scripts/check_compiler_contracts.py)は正例の成功が前提で、実uowを読むScope持出し例とprivate importの失敗理由を確認する。CargoのJSON artifact出力を使い、1.100で変わった内部build layoutに依存しない。

[AST checker](../crates/codecheck/src/main.rs)はprivate/test/helperを含む日本語Rustdocと、禁止依存・所有SQL・Tx確定命令を検査する。doc属性の説明をSQLと誤認しない。固定SQL subsetの静的検査であり、任意のSQL/プログラムの意味を証明するものではない。[Cargo依存検査](../scripts/contracts.py)も併用する。コメントの意味・人の理解は別のレビューが必要。

## 変更の局所性を試す

商品名の表示規則はcatalog側と公開DTOで止められる。一方、在庫予約に期限を追加する変更はinventoryの公開契約と、注文/取消しの調整・不変条件まで届く。依存図に戻り、何を変えずに済んだかを本人が説明する。3つのcrateでも単一binary/DB/配置なので独立deployはできない。
