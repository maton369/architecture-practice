# 調査と故障の追い方

`make status`で4serviceの状態、`make inspect`で52社員/6打刻・初期化件数を確認する。秘密の値は取得しない。HTTPのX-Request-ID、返却status、対象serviceと同じ時刻のCompose logで経路を追う。URL query/body/Cookie/PHCの全文logは取らない。

1. HTTPが403ならOrigin/CSRF/role、404なら自社scope内のID、409ならversion/退職/未終了を調べる。エラー本文から他社の存在を推測しない。
2. 503ではPG停止・pool待ち・statement/lock timeoutを確認する。HTTPの終了だけで開始済み同期処理が止まるとは扱わない。
3. 行lockの実験は`make test`のtest_concurrency.pyを使う。thread barrierと別接続で競合し、失敗側のTxがrollbackすることを確認する。
4. schema変更の実験はtest_schema_evolution.pyだけで行う。専用schemaの列名変更→両reader失敗→互換view→旧writerと新reader→contract失敗→元へ戻す順。通常DBへALTERを流さない。

`make down`はvolumeを保持する。停止後の`make backup`はpg_dumpを`.build/workforce.dump`へ600で保存する。`make restore`は一時DBで制約/版/digestを検証後、通常DBへtransaction restoreする。復元後のupでruntime roleのgrantを再適用する。`make checkpoint`は4image/DB契約/Caddy設定を保存し、rollbackはそれらを検証してから再起動する。DBの巻戻しとimageの巻戻しは別操作。

snapshotには合成認証hashが含まれ得るためGitへ追加しない。destroyはvolumeと生成物を消し、backupも削除対象になる。実験を終えたら通常fixtureの再生成を確かめる。

ログの例は `{"request_id":"相関用ID","service":"hr","tenant":"A","status":200}`。未認証ならtenantはnull、DB失敗ならstatus503となる。X-Request-IDで応答と同じJSON行を探す。ユーザー名・path/query/body・認証値は出さない。proxyの到達失敗502はbackendの応答ではなく、appのrequest IDが付かない場合がある。

実processの停止/再開は[演習記録](exercise-log.md)のreview専用volumeで行う。通常のbootstrapはmigration/seedだけだが、review bootstrapはpassword初期化も行うので、HR単体の復旧にCompose全体のstartを使わない。DB停止直後や再接続時の過渡503を、永続的なデータ消失と混同しない。
