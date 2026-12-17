# 調査・復旧

全コマンドは03のディレクトリから実行する。別教材・個人データは触らない。

| 症状 | 追う場所と操作 |
|---|---|
| 起動できない | make status、docker compose logs --tail=30 app。設定/port/volume権限と初期migrationを確認。環境値やpasswordを貼らない |
| loginできない | init-authを済ませた利用者か、passwordの空白を変えていないか、rate上限/30分期限かを確認。未知/誤passwordは同じ401。hashを表示して調べない |
| 403 | editor/viewer・現在の所属、Origin、CSRFの順。headerを外して防御を迂回しない。古いformは再表示してから操作する |
| 404 | Actor.tenant→所有storeのtenant WHERE。A/Bの同じIDは別の記録。B専用IDをAの取得で存在確認しない |
| 409 | 商品/在庫/注文の期待version、SKU/key、在庫/状態/100商品cap。古いversionを自動で最新へ差し替えない |
| 503 | DB read-only、busy_timeout、flag停止、実Tx失敗を区別する。注文は同じkey/payloadで結果確認・再送する |
| 一覧件数/順序 | catalog_searchはfilter→sort→page。ordersはsnapshot SQLで同じfilterのcountとpage。最初のpageを切ってからfilterしない |

対象だけを試す例:

```sh
python3 ../../scripts/labctl.py tool 03-modular-monolith -- cargo nextest run -p lab-application --locked --offline
python3 ../../scripts/labctl.py tool 03-modular-monolith -- cargo doc --workspace --no-deps --offline
```

## 故障から戻す

正常時にmake checkpointを作る。書込禁止はmake down後、COMMERCE_READONLY=true make upで再現し、読取と変更拒否を比べる。make down→COMMERCE_READONLY=false make upで戻す。新規注文停止はCHECKOUT_ENABLED=false make upで起動し、履歴閲覧・取消し・成功済みkeyの再送が残ることを確認する。

make rollbackは保存済みの実imageへ戻す。DBを戻すにはmake down→make restore。backupは同じvolume内なのでvolume削除への保険ではなく、学習中の復旧手段である。全合成データを作り直すときだけmake destroy→make up→make init-auth。通常のmake downはデータを消さない。

SQL/stack/body/Cookie/passwordをログへ追加して診断しない。request IDと固定操作/statusから、[Code Tour](code-tour.md)の経路と実DB試験を追う。本人のbreakpoint操作は未確認なので、実施済みとしない。
