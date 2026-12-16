# 02 レイヤード：社員名簿

状態: TypeScript版を実装。Dockerでの技術検証を[品質記録](docs/quality.md)へ記録する。本人の操作・理解確認とTier 1総合完了は別に判定する。

既存の[個別計画](../../docs/architectures/02-layered.md)に従い、presentation → service → repositoryの責務と、1要求が保存先まで進む経路を学ぶ。物理的な3台構成やマイクロサービス化は行わない。

[02のレイヤード構成図](docs/architecture.md#02のレイヤードアーキテクチャ)では、3層を縦に並べ、実ファイル・主要関数と責務を対応させている。

SQL・middleware・認可・CSRF・escape・ログの規約と検証の対応は[セキュリティ監査](docs/security-audit.md)を参照する。

## 実画面とUI/UXの確認

既存MCPの一時browserと合成DBで操作した結果は[UI/UXレビュー](docs/ui-ux-review.md)に記録する。再現手順・修正した不具合・改善候補・未確認を参照できる。2026-12-16のユーザー指示で、掲載用途にかかわらずscreenshotsフォルダ全体をGit管理対象外とし、READMEには画像を埋め込まない。画像はローカルだけに保持する。

読む順番は本書 → [構成図](docs/architecture.md) → [Code Tour](docs/code-tour.md) → [要件](.kiro/specs/employee-directory/requirements.md)・[設計](.kiro/specs/employee-directory/design.md) → [演習](docs/exercises.md) → [品質記録](docs/quality.md)。選定の経緯は[キックオフ](docs/kickoff.md)・[ADR](docs/adr/0001-typescript-hono.md)を参照。

[事業検証の図表・市場/採算の簡易サンプル](docs/discovery/README.md)も用意した。架空値の計算演習であり、市場/採算の仮説は事実として扱わない。実装の要件・設計・順序はユーザー承認済み。

コメントは[01のmain.goを見本にした形式](../../docs/COMMENT_STYLE.md)で、moduleの役割と経路、必要な契約・判断理由を説明する。TypeScript宣言はTSDocで検査する。

## 起動と検査

ホストにはDocker・Make・起動制御用の既存Python 3だけが必要。Node/npm/Python packageの導入、build、型/lint/testはDocker内で行う。依存の初回取得にはregistryへの接続が必要だが、実行時に外部API・CDN・認証基盤は使わない。appは専用bridge上で動き、公開portは127.0.0.1だけへbindする。外向き通信のnetwork強制遮断は保証しない。

```sh
cd apps/02-layered
make setup
make check
make up
make smoke       # PC側の公開health → container内の主要操作を確認
```

接続先は **http://127.0.0.1:18002**。最初は401のまま「学習用の利用者を選んで開始」と切替欄を表示する。会社A・更新担当と会社Aを選んで「切り替える」。会社Bの利用者を使う場合は会社もBへ変更する。所属しない組合せは403になる。実認証ではなく、このPCだけの合成fixtureである。

画面は一覧と登録・編集フォームの2種類。登録、氏名/部署変更、退職/復職、退職者の論理削除/取消しができる。削除取消しだけでは復職しない。社員番号は削除後も再利用しない。検索は氏名部分一致・部署完全一致、状態/削除filter、整列・offsetページ。退職者の部署変更は409、古い画面の再送も409になる。新規登録の400/409では有効な許可項目だけをformへ戻し、修正して再登録できる。

[共通必須機能の実装・試験・実UIの対応](docs/quality.md#共通必須機能の対応)に確認範囲をまとめた。集計・CSV・一括処理などは全教材の必須ではなく、担当教材で扱う。

```sh
make down       # app/networkを停止。DBとsnapshotは保持
make up         # 冪等seed。既存の編集を上書きしない
make inspect    # ローカル運用用の全合成tenantの件数・状態
make down
make backup     # 停止中だけ。一貫したdirectory.snapshot.sqliteを専用volumeへ保存
make restore    # 停止中だけ。schema・整合性・fixtureを確認して置換
make up
make destroy    # 02のapp/network/専用volumeとhost生成data/buildだけを削除
```

別教材が動いていれば起動/検査を拒否し、自動停止・削除しない。関係のないDockerサービスを操作しない。開発検査の一時containerも同じ教材として排他管理する。destroyはDocker全体のpruneを行わず、build cache/imageも自動削除しない。完全撤去が必要なら停止・destroy後に、02のimage名を`docker image ls`で確認して個別に削除する。

## 開発と故障復旧

```sh
make typecheck
make lint
make test
make format      # コンテナ内のPrettierでソースを整形
make erd         # migrationからER/DDLを再生成
make build       # 固定runtimeのapp imageをbuild。変更後はmake upで作り直す
make checkpoint  # 稼働container自身のhealth成功後、その実image IDをbaselineへ保存
```

検査の設定は[ESLint](eslint.config.mjs)、[独自ルールと回帰試験](scripts/rules.test.mjs)、[一括検査](scripts/check.sh)、[ER図](docs/schema/erd.md)。`make pre-commit`もDocker内でgitleaksを実行する。今回のPCのGit hookは既存git-secretsの後にDocker内pre-commitを呼び、元のhookはrepoのignore対象.runtimeへ保存した。setupは他PCのGit設定を自動変更しない。

```sh
DIRECTORY_READONLY=true make up
make smoke       # 実read-only volumeへの書込が503になることを検知
make rollback    # 復旧imageの準備→停止→再起動。DIRECTORY_READONLYをexportしていたら先にunset
make smoke
```

readonly演習は正常稼働とcheckpointの後で行う。通常の`make up`またはrollbackでは環境変数をfalseへ戻し、故障を解除する。rollbackはDBを巻き戻さない。データの復旧には停止付きsnapshot restoreを使う。[debugging](docs/debugging.md)に障害の見分け方を記す。

## 学習の範囲

01はGo、02はTypeScript 6.0.3・Node 26.12.1・Hono 4.13.27・Node標準SQLite。双方とも単一配置のモノリスでもあり、02は内部の層と変更経路に焦点を当てる。別stackなので性能差をアーキテクチャだけの差としない。React/ORM/DI/キュー/DBサーバー/Kubernetesは導入しない。

本番の認証・HA・分散処理は再現しない。sessionは再起動で失効し、rate limitもリセットされる。Nodeの同期SQLiteはevent loopを占有する。app上限512MiB、開発検査上限1GiBで、実測は品質記録を参照。UIはMCPで主要操作とdesktop/狭幅の一部を確認した。全UI・本人の操作/理解は確認済みとせず、範囲はUI/UXレビューへ記録する。

目標は[共通Tier 1基準Q01〜Q10](../../docs/QUALITY_TIER1.md)と02固有の完了条件。テスト成功と本人の理解確認は分けて記録する。

[全体計画](../../docs/PLAN.md)・[Terraform参照定義](../../infra/terraform/labs/02-layered/main.tf)・[リポジトリ管理](../../docs/REPOSITORIES.md)。Terraformの存在はAWS作成・配備の承認を意味しない。
