# ADR 0002: 単一SQLiteのTxへ束縛したmodule公開APIを渡す

- 状態: superseded（Rust固有部分は[ADR 0005](0005-rust-backend.md)。業務/認証要件は引継ぎ）
- 日付: 2026-12-17
- quality-tier: 1

## 背景

注文と在庫を原子的に変えながら、他moduleのinternal/テーブルへ依存しない。業務APIを一度作っても依存グラフが密なら境界の効果は出ないという[Shopifyの報告](https://shopify.engineering/shopify-monolith)も比較点にする。

## 検討した選択肢

- 任意SQLを実行できるTx/Executorを全moduleと調整層へ共有: 実装は短いが、所有権を容易に飛び越せる。
- Scoped公開APIをuowが生成: 調整層は任意SQLを使えず、commit/rollbackを一か所にできる。uowは各moduleの型へ結合する。
- moduleごと別DB: 分離は強いが、今回の単一Txが成立せず補償/分散処理の教材になる。
- 横断read projection: 自由に検索できるが、同期・再構築というCQRSの論点を増やす。

## 決定

単一SQLite、modernc.org/sqliteの既存v1.64.0を候補とする。uowだけがTxを所有し、同じTxへ束縛した公開APIをScopeとしてcallbackへ渡す。Scope外の利用を拒否し、業務moduleは自分のSQLだけを書く。ordersのkey/payloadは注文と一体保存する。

接続ごとにFKとbusy_timeoutを設定し、writeはBEGIN IMMEDIATEを使う案。[固定版driverの_txlock](https://pkg.go.dev/modernc.org/sqlite@v1.64.0#Driver.Open)と[SQLiteのwriter/transaction仕様](https://www.sqlite.org/lang_transaction.html)を確認した。実装で採用版と接続設定を試験し、busyを黙って成功へ変換しない。

catalogとinventoryの検索は公開DTOをcommerceが合成する。販売停止を含め100商品/tenantの登録上限を設計案にし、全件取得が有限であることを保証してからfilter/sort/pageする。ordersは自身のsnapshotをDBで検索する。capとその拒否は設計承認後に要件へ記録する。

## 影響

同一DBとFKの結合は残り、各moduleを独立deployできない。型付きScopeでも所有SQL検査・Actor/tenant/状態の実試験は必要。100件上限は大規模EC向けではないが、JOINやprojectionを増やさず検索の正確さを学べる。上限緩和時は横断queryの公開契約を再検討する。
