# 01 小さな図書館 — モノリス

Goの単一バイナリとSQLiteで、蔵書CRUDと貸出・返却を体験する教材です。蔵書一覧、蔵書詳細・編集、自分の貸出詳細の3画面。最初は3冊の架空蔵書と合成利用者だけを使います。

品質目標はTier 1。技術検証と、本人による学習完了を分けて[品質記録](docs/quality.md)に残します。

この教材は[architecture-practice](https://github.com/maton369/architecture-practice)リポジトリの一部です。共通計画・起動管理・検査ツールと一緒にcloneして利用します。

```sh
git clone https://github.com/maton369/architecture-practice.git
cd architecture-practice
cd apps/01-monolith
```

## 起動して操作する

前提: Docker Engine＋Compose、make、起動制御用Python 3.10以降。Go/Node/npm/Python packageと検査toolは固定dev imageに含め、hostへの導入は不要です。初回build時だけ依存を取得します。Apple Silicon/arm64で検証します。

リポジトリから次を実行します。

```sh
cd apps/01-monolith
make up
```

<http://127.0.0.1:18001> を開きます。

1. 「利用者A」を選び「切り替える」。これはローカルの認可試験用fixtureで、本番のログイン機能ではありません。
2. 一覧末尾の「蔵書を登録する」に架空のタイトル・著者を入力して登録。蔵書詳細へ進みます。一覧の書名リンクからも詳細を参照できます。
3. 詳細の「蔵書を編集する」でタイトル・著者を変更し、「変更を保存する」。タイトル200文字・著者100文字までで、空欄は保存できません。
4. まだ借りていないその本を、削除確認にチェックして「この蔵書を削除する」。一覧から消え、詳細URLは404になります。
5. seedの本を「この本を借りる」で借り、貸出詳細へ進む。別タブで一覧を開くと貸出中になります。
6. 「この本を返す」で返却済みにする。一覧で再び貸出可能になります。**貸出履歴がある本は返却後も削除できず、409になります。** 履歴は消しません。
7. 別のブラウザーセッションで「利用者B」を選び、Aの貸出詳細URLを開くと404になります。蔵書は共有なのでA/Bとも管理できます。「見学者」と未選択には蔵書更新の権限がありません。

起動用コマンドは他教材のCompose projectが動いていれば拒否します。同時の起動操作はロックで排他制御します。低水準の `docker compose up` を直接使うとこの検査を通らないため、教材の起動には `make up` を使います。

## 構成を読む

コードのコメントは[main.goを見本にした形式](../../docs/COMMENT_STYLE.md)で、ファイルの役割と処理経路、必要な契約・判断理由を説明する。

![単一Goバイナリ内のweb、library、storeとSQLiteの処理経路](docs/screenshots/architecture.svg)

これは実装の構成図で、UIスクリーンショットではありません。通常の方針ではホストのブラウザー自動化は禁止です。この作業ではユーザーの明示承認を得た一回限りの例外としてPlaywrightでUIを確認しました。画面画像とJSON結果は無視対象の`.cache/playwright-ui-*`にあり、READMEやGitには含めていません。この実行は今後のホスト自動化を許可するものではありません。


データ構造は[生成されたER図とschema文書](docs/schema/README.md)を参照してください。migrationから再生成し、`make check`で差分を確認します。

読む順: [仕様・設計](docs/spec/requirements.md) → [Code Tour](docs/code-tour.md) → [依存と通信の図](docs/architecture.md) → [デバッグ](docs/debugging.md) → [変更演習](docs/exercises.md)。構成の判断は[ADR 0001](docs/adr/0001-single-process.md)、CRUDと履歴の保護は[ADR 0002](docs/adr/0002-book-crud.md)。

## 検証

```sh
make setup     # 固定版Go検査ツール/checksumと、lockfile指定の整形用npm依存を取得
make check     # 型、lint、整形、race、secret scan、ER図同期、規約metadata/Tier補助検査
make erd       # migration適用後の一時DBからER図とschema文書を再生成
make erd-check # 生成物がmigrationから再生成した内容と一致するか確認
make smoke     # 起動中の実HTTPで蔵書CRUD・権限拒否・履歴保護・貸出/返却を確認
make inspect   # DBの蔵書数と有効貸出数。個人情報やsessionは出力しない
```

Playwrightによる追加検証は、home/repo mount・認証情報・個人profileを渡さず、host/LAN/metadataアクセスを遮断した使い捨てVMが前提です。ホストでの`make test-ui`実行は禁止です。`PLAYWRIGHT_HOST_APPROVED`という過去のhelper用flagや新しいcontext、origin制限はVMの代替になりません。今回のコミット準備では実行していません。

VMには明示的に選んだ公開fixtureだけを渡します。VMの用意と対象fixtureの選定は未実施です。過去の画像・JSONレポート・server logはignored `.cache/playwright-ui-*`にあり、本人のQ01操作やQ09理解の証拠とは区別します。

smokeは本1が貸出可能な状態で実行します。自身が作った貸出を返却しますが、返却済み履歴は残ります。CRUD用に追加する架空本は最後に削除します。途中で失敗した場合は追加した本が残ることがあります。本人の演習データがあるときに無条件にリセットしません。

Go依存とtoolchainはgo.mod/go.sum、build imageはDockerfileのversion＋digest、Go検査ツールはsetupスクリプト、整形用npm依存はrootのtools/formatting/package-lock.jsonで固定。npmのinstall scriptは無効化しています。Go・lint・npmのキャッシュもrepoの.cacheへ置き、ホストhomeの設定を変更しません。quality-tier補助スクリプトの場所が見つからなければ `QUALITY_TIER_CHECKER` を設定します。検査失敗を飛ばして合格にはしません。[規約の対応と検査](https://github.com/maton369/architecture-practice/blob/main/docs/CODING_STANDARDS.md)も参照してください。

## 停止・保存・復元・削除

```sh
make down      # appとnetworkを停止・撤収。SQLiteとbackupはvolumeに保持
make up        # 同じデータで再開。sessionは失効するので合成利用者を選び直す
make down
make backup    # 停止中、SQLiteの一貫したsnapshotを同じvolume内に作る
make up        # 操作で状態を変更してみる
make down
make restore   # 停止中、検証済みsnapshotからDBを置き換える
make up
```

backupは `/data/backup.sqlite` を明示的に置き換えます。restoreは以後の変更を捨てます。合成データの操作であり本番backupではありません。snapshotは同じvolumeにあるため `destroy` でDBと一緒に消えます。一般的な障害耐久backupとは異なります。

```sh
make destroy   # 当該app、network、library-data volume、当該.data/.buildだけ削除
make up        # 架空の3冊・有効貸出0件へ戻る
```

所有資源: `arch-01-monolith-app-1`、`arch-01-monolith_default`、`arch-01-monolith_library-data`。共有Docker image/build cache、検査tool cache、ソース・教材・他のprojectは削除しません。`docker system prune` は使用しません。

## 故障から正常artifactへ戻す

```sh
make checkpoint   # healthyな01 imageをローカルbaseline tagへ保存
# 機能変更を試す
make rollback     # データを保持してbaseline imageから起動（buildなし）
```

baselineは1世代です。DB schemaを変える演習ではimageだけのrollbackでは戻せないので、先にsnapshotを取り、必要なら停止してrestoreします。元のソースは演習前にGitでcommitし、作業branchを作成してください。imageのrollbackはGitのソースを戻す操作ではありません。次の `make up` は現在のソースからbuildします。変更のbranch・commit・push手順は[リポジトリ管理](https://github.com/maton369/architecture-practice/blob/main/docs/REPOSITORIES.md)を参照。

AWSの参照図・Terraformは[個別計画](https://github.com/maton369/architecture-practice/blob/main/docs/architectures/01-monolith.md)に対応。AWSを使用する必要はなく、作成・配備は行っていません。

## Goのテストを学ぶ

[Goテスト教材](docs/testing.md)で、名前付きテーブル、T/B/TB.Helper、Example、TestMain、coverage、benchmarkの読む順番と演習を説明する。`make test`はcoverageも保存し、`make bench`は別条件で計測する。結果は`.build/reports/`、CIの保存先は`01-go-test-reports`。
