# 04の品質と検証

目標Tier 1。2026-12-18、実装・ローカル技術検証を実施した。本人の操作・理解を含む総合完了は未達。技術選択/SDD判断は委任されたagent判断で、本人の理解を代行しない。hosted CIとmergeの証拠は本変更のPR checksへ記録する。

## 実施結果

- product-kickoff L1/specの検査を実装開始前に通過。Python3.14.11/FastAPI0.166.0/Starlette1.10.0/Pydantic2.14.4/Psycopg3.3.10/pool3.3.4、PostgreSQL18.7/Caddy2.11.9をuv.lock/image digestへ固定。
- `make check`：38試験、Ruff/format/mypy strict（32file）、SQLFluff/AST/ER同期/gitleaks、Tier静的7/7、rootの計画・docstring・54試験・Ruff/formatが成功。実型違反を実mypyが拒否することも確認した。
- 実PG・実KDF・HTTPでCRUD相当、別接続の二重出勤/退職競合、rollback、tenant/role/CSRF、session回転/期限/logout/上限、検索/JST半開境界、検索保持/固定通知、HTML escape、schema互換viewを検証。
- coverageの総合表示75%（statementとbranchを合わせた値）。CLIはpytest計測では0%であり、運用コマンドの実行は別の証拠。高い一律coverage目標や全経路網羅の達成とは扱わない。XMLは`.build/reports/coverage.xml`、CI artifactへ保存する。
- `make bench`は実PGで出勤→退勤を100回逐次実行。結果は`.build/reports/benchmark.json`。HTTP/認証/初期化を除く局所測定で、他方式の性能比較には使わない。
- 通常4container healthy、公開login200/health200/未認証勤怠401、52社員/6打刻/初期化0。checkpoint/rollback、停止付きbackup/restore、destroy→再起動のseed復元を確認。通常passwordを設定せず、reviewでの合成passwordは別DBだけで使用した。
- 実process停止/再開は[演習記録](exercise-log.md)と[status証拠](process-evidence.json)。実browser操作・6枚の撮影・使い勝手の観察は[UIレビュー](ui-review.md)。画像はGit除外、review volumeは削除した。

実際のRedは初期の未実装module、更新後のPRG400、import拒否fixtureの見逃し、request logの欠落、root補助検査が04のlock欠落を見逃す試験で確認した。すべてのassertionが個別にRedを経たとは主張しない。

## 判断と制約

StarletteのTestClientが旧httpxへ出した非推奨警告は抑制せず、採用版が要求するhttpx2へ変更した。internal networkだけでは公開portが作られなかった初期構成を修正し、edgeだけへingressを追加して実HTTPを確認。reviewのtmpfsはPG停止で消えるため専用の一時volumeへ変更し、最終実験後にそのvolumeだけを削除した。

実schema試験は旧reader/writerと新しい列を読むSQLの比較で、appの無停止rolling deployではない。RLS/DB roleによるservice間の書込隔離、TLS、実個人情報/法的勤怠判定、host/AZ障害、AWS配備/課金、網羅的な脆弱性scanは対象外または未実施。[自己監査](security-audit.md)にASVS項目の適用/例外を記録した。既存Terraformは参照し、今回AWS資源は作成していない。

本人のREADME再現、処理経路の説明、AIなし変更、コメントの意味品質は未確認。Q01〜Q10の証拠/未確認はexercise-logを正とする。CIの成功も人間の理解の証拠にはしない。
