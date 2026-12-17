# ADR 0002: 共有sessionと一定の行lock順序

- 状態: accepted（2026-12-17、委任されたagent判断）

## 背景

両serviceで同じ利用者/tenantを認可し、HR停止時も既存sessionで勤怠を継続したい。退職と出勤が別プロセスで同時実行される。

## 検討した選択肢

- 共有DBのopaque sessionと社員FOR UPDATE: passwordをHRだけへ送り、AttendanceはsessionをDBで確認する。失効が即時反映されるがDBへ依存する。
- HRへ認証/在籍をHTTP照会: 契約は明確だがHR停止でAttendanceも停止するため今回の実験と合わない。
- JWT/社員cacheと後追い補正: 有効期限と退職反映の遅れを増やし、04の原理に不要な整合性モデルを導入する。

## 決定

Argon2id v19、memory19456KiB/time2/parallelism1/hash32/salt16。保存はPHCのみ、session IDはランダム32byte、DBにはそのSHA-256だけを保存する。CSRFは別のランダム値、30分絶対期限、未認証5分、総数256。HRのloginでID/CSRF回転、logoutはDBから削除し両serviceで拒否する。

出勤と退職はいずれも同じ社員行を先にFOR UPDATEする。退職時に未終了打刻があれば409。打刻の変更も社員→打刻の順に固定し、逆順のdeadlockを避ける。partial UNIQUEが二重出勤の最後の防壁となる。poolは各最大4接続、取得待ち2秒、statement3秒/lock1秒をローカル演習用の暫定予算として設定する。HTTPキャンセルだけで同期thread/DB処理が止まるとは扱わない。

## 影響

serviceのコードを呼ばずとも共有tableの列・lock順・session仕様へ依存する。runtime roleは共有の非owner DML roleで、DB権限によるHR/Attendance間の隔離は今回の保証外。tenant認可は両service/SQL/複合制約と拒否試験で確認し、RLSは05で比較する。ローカルHTTPのSecure/HSTS非適用、HR停止中の新規login不可、DB停止時の両service失敗を教材へ残す。
