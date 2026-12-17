# 04 サービスベース

Python/FastAPIの人事・勤怠を別imageで起動し、共有PostgreSQLのtableと行lockへ依存する教材です。01〜03と異なるbackend stackを使います。実装とローカル技術検証を実施し、本人の確認・CIを含む状態は[品質記録](docs/quality.md)で区別します。

- [この教材の個別計画・構成図・AWS図・シーケンス](https://github.com/maton369/architecture-practice/blob/main/docs/architectures/04-service-based.md)
- [学習順序と共通制約](https://github.com/maton369/architecture-practice/blob/main/docs/PLAN.md)
- [Tier 1の完了条件](https://github.com/maton369/architecture-practice/blob/main/docs/QUALITY_TIER1.md)
- [Terraform参照定義](https://github.com/maton369/architecture-practice/blob/main/infra/terraform/labs/04-service-based/main.tf)
- [リポジトリ管理・clone手順](https://github.com/maton369/architecture-practice/blob/main/docs/REPOSITORIES.md)

読む順番は[kickoff](docs/kickoff.md) → [要件](.kiro/specs/workforce/requirements.md) → [構成・sequence・AWS図](docs/architecture.md) → [Code Tour](docs/code-tour.md) → [ER](docs/schema/erd.md)。

## Dockerでの実行

他教材を停止し、このdirectoryで実行します。ホストへPython packageを導入しません。

```sh
make up
make init-auth
make inspect
make smoke
make check
make down
```

入口は http://127.0.0.1:18004/login 。`init-auth`は4つの合成利用者a-editor/a-viewer/b-editor/b-viewerへTTYの非表示入力でpasswordを設定します。seedには固定passwordを入れず、Argon2idのPHCだけを保存します。通常は初期化前のためloginできません。実在の個人情報や個人のpasswordを使わないでください。

社員画面で登録・検索・編集・退職・論理削除、打刻画面で出勤・退勤・時刻訂正・無効化を行います。未終了の打刻がある社員は退職できません。viewerは自社の閲覧だけです。表示はJST、時刻訂正はタイムゾーン付きISO形式です。給与計算・法令判定・実勤怠管理には使いません。

## 検査と演習

`make check`はRuff/mypy strict、実PG/Argon2/HTTP/競合、SQL/AST境界、ER同期、secret scan、rootの計画・Python検査を実行します。`make test`で試験だけ、`make erd`で実catalogからER/metadataを再生成、`make sql-check`でPostgreSQL方言のSQL規約を確認します。SQLの意味・認可・人間の理解はlint合格で代用しません。

故障と変更の手順は[debugging](docs/debugging.md)と[演習記録](docs/exercise-log.md)。通常DBへ故障用ALTERを流さず、`tests/test_schema_evolution.py`で共有列の変更と互換viewを試します。[セキュリティ自己監査](docs/security-audit.md)と[実ブラウザーレビュー](docs/ui-review.md)に検証範囲・改善候補を残しました。

## 保持・復旧・削除

`make checkpoint`は4つの実image ID・DBのmigration digest・Caddy設定を`.build/`へ保存します。`make rollback`はその契約を確認してimage/設定だけを戻します。停止後の`make backup`/`make restore`はPGのdumpと一時DBでの復元検査を使い、DB復旧をimage復旧と分けます。

`make down`は通常volumeを保持します。検査用DBを止める場合は`docker compose -f compose.tools.yaml down`。`make destroy`は当該projectのpostgres-data volume・container/networkと`.data/`・`.build/`を削除し、生成DB秘密/backup/checkpointも消します。ソース・教材・他project・共有imageは削除しません。

AWSは既存Terraformとの対応図だけで、作成/配備は行いません。スクリーンショットはGit除外です。本人の操作・経路説明・AIなし変更は未確認です。
