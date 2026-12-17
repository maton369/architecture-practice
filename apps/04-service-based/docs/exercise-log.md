# 04 演習と検証記録

2026-12-18、MacBook Pro M4/16GB、Docker29.9.2/Compose5.6.1。実装と操作はagent。本人による学習完了ではない。

| 条件 | 操作・証拠 | 結果/残る確認 |
| --- | --- | --- |
| Q01 | make up/inspect/smoke/down、他教材停止、通常volume保持 | 4process healthy、52社員/6打刻/初期化0。本人の再現は未確認 |
| Q02 | test_services/concurrency/schema_evolution、実PG別接続とHTTP | 二重出勤/退職競合/version拒否/失敗rollback、列変更と互換viewを確認 |
| Q03 | test_http/queries、A/B衝突ID/別社専用ID、viewer | 別社への打刻変更404、保存不変。list/search/pageとJST半開区間を確認。export/job/cacheは機能がなく対象外 |
| Q04 | uv.lock/image digest、gitleaks、ignore、通常とreviewのDB分離 | scanとGit差分の確認は品質記録。バックアップのhash/sessionは公開しない |
| Q05 | make check、型不整合fixtureを実mypyへ渡す試験、SQL/ASTの安全例と危険例 | 結果は品質記録。設定ファイルの存在だけで合格にしない |
| Q06 | password/identity/HTTP拒否試験 | [自己監査](security-audit.md)の適用範囲と未実装を参照 |
| Q07 | 実HR停止/再開とDB停止/再開、checkpoint/rollback | [process結果](process-evidence.json)。HR停止で社員502/勤怠200、DB停止で双方503、復旧後双方200。再接続の過渡応答は別記録 |
| Q08 | make down backup、make restore up inspect | pg_dump→一時DB検証→transaction restore成功、seed件数一致。削除再seedは品質記録の結果を参照 |
| Q09 | [Code Tour](code-tour.md)/ER/ADR/構成図/debugging/[UIレビュー](ui-review.md) | 本人の経路説明・AIなし変更は未確認 |
| Q10 | AST docstring/Ruff、main.go由来のコメント形式 | 全named宣言を機械検査。意味の有用性は本人の確認が残る |

## 故障演習の再現

通常DBではなく、compose.yaml + compose.review.yamlで専用review-data volumeを使う。`make local-secrets`/`make setup`後、LOCAL_UID/LOCAL_GIDとBUILDX_CONFIGをMakefileと同じ値で指定する。review bootstrapは公開の合成passwordを設定するため、通常構成へ混ぜない。browser入力には現行の承認範囲を守る。

tests/process_review.pyを04 dev imageでreviewのlocal networkへ接続し、REVIEW_FIXTURE=1で実行する。Docker socketは渡さない。`.build/process-review/ready`が示す段階で別terminalから対象containerを停止/再開し、同名markerを作って再開する。操作順はhr-down（HR停止）→hr-recovered（HR単体起動）→db-down（PG停止）→db-recovered（PG単体起動）。結果は`.build/process-review/result.json`。古いmarker directoryは再利用しない。

最初の試行ではCompose startがreview bootstrapも起動し、password設定によって全sessionが失効した。サービス単体の復旧は`docker start arch-04-service-based-hr-1`で行う。初期のtmpfs構成はPG停止でデータが消えるため、故障演習用の一時volumeへ変更した。最終試行は専用volumeで上記結果を確認し、終了後にreview Composeをdownし、`docker volume rm arch-04-service-based-review-data`で削除した。通常volumeは52/6/初期化0を再確認した。

## 本人向けの次の演習

1. 出勤/退職の競合が両方成功しない理由を、employee行lock・partial index・Txの順で説明する。
2. 社員名上限の変更箇所をrequirement/validator/DB CHECK/template/testから探す。元migrationを書き換えず次版を設計する。
3. HR停止と共有DB停止の影響範囲を図へ書き込み、03と10との違いを説明する。

全データは破棄可能。host/AZ障害、rolling upgrade、TLS、本番負荷/料金は未実施。AWS資源の作成/配備は行っていない。
