# 02 キックオフ

日付: 2026-12-15。後続の実装開始・別stack選択・設計/実装順序の承認により、現在はTypeScript/Node/Hono/SQLiteとDockerで実装中。最新の[品質記録](quality.md)を参照。以下は最初の要件レビュー段階の記録。今回の依頼は02の開発開始とproduct-kickoff、SNSによる直近の声の調査可能性の確認。

## 既に決まっていること

- 対象は現行計画の02「レイヤード：社員名簿」。03のECモジュラーモノリスと混同しない。
- 事業検証: 対象外。アーキテクチャに則った開発過程の学習で、ドメインはユーザー指定済み。business-validationを実施しない。
- 合成データ、最低2tenant、信頼済みtenant context、CRUD相当、一覧の検索・絞込・整列・ページ、退職・復元・論理削除・楽観的versionを扱う。根拠は[個別計画](../../../docs/architectures/02-layered.md)・[機能対応表](../../../docs/CAPABILITIES.md)・[共通契約](../../../docs/COMMON.md)。
- Go標準HTTP/HTML＋SQLite、presentation → service → repositoryの閉じた3層、組立てはcmdのみ。サービスは具体repositoryへ依存し、13 Cleanとの比較点にする。
- M4/16GB、同時起動1教材、単一app、0.5GBのメモリ予算、localhost:18002。AWS図とTerraform参照定義は既存計画を引き継ぎ、AWS資源は作成しない。
- Tier 1目標は承認済み。実装・合格・本人の理解が完了したという意味ではない。

## 今回用意したもの

steering 3文書と[社員名簿の要件案](../.kiro/specs/employee-directory/requirements.md)を作成した。氏名・部署の長さ、社員番号のテナント内一意性、削除と退職の区別、復元後の状態、version競合の扱いを具体化した。これらの詳細を新たに承認済みとは記録しない。

要件案は、退職とarchiveを別状態にし、削除操作は退職済み社員の論理削除、archiveの復元は退職状態のまま、とする。社員番号はarchive後も予約する。これにより退職済み社員への部署変更拒否と、業務状態を意図せず変更しない復元を別々に体験できる。

## SNS調査の結果と採否

[調査記録](../../../docs/research/02-social-research.md)に出典・検索条件・取得時刻・制約を記載した。Mastodonの公開タグAPIで直近投稿5件を取得できたが、02の要件を変える当事者の困りごとは採用0件。Bluesky検索は403で停止。検索エンジンのReddit結果には古い議論があり、リアルタイムの声とは扱わない。

古い議論からは「単なる転送になる層」「interfaceの増やし過ぎ」「domain別のまとめ方との違い」を検討課題として拾う。多数派の意見として採用せず、Fowlerの責務分離とGo公式の構成資料で照合する。具体的には、serviceで退職状態・versionを判断し、repositoryでtenant条件・原子的更新を扱うことを、後続の設計レビューの確認点にする。

SNS調査は開発時だけの読み取り専用作業。社員名簿にSNS接続・API key・収集ジョブ・外部認証を実装しない。調査のための有料契約、プラグイン導入、ブラウザー操作も行っていない。

## 次の段階

追加依頼により[図表13種類とTAM/SAM/SOM・LTV/CPA/CACの簡易サンプル](discovery/README.md)を作成した。調査の限界と学習用modeを明示し、docs/businessへは置かない。料金や獲得経路をアプリ要件へ追加せず、下記の進行状態は維持する。

product-kickoffとkiro-sddの段階に従う。既存の範囲・Tier・stackを再質問せず、今回具体化した要件を確認する。

1. 要件案の承認後にdesignを作り、層ごとの契約・schema・認可・図・試験をレビューする。
2. design承認後にtasksを作り、受け入れ条件の対応とRed → Greenの順序を確認する。
3. 土台・検査・app固有AGENTS/CLAUDEを整備し、適用するkickoff/Tier補助検査の未達を解消してから機能を実装する。

学習用の例外により、GitHub Projects・クラウド設定・不要な雛形を目的なく導入しない。既存の単一repo運用・CI・起動排他を利用し、GitHub上の新しい外部変更が必要な場合は、対象と既存承認範囲を確認する。

## 現在の未達

requirementsはレビュー待ち。design・tasks・コード・依存・ER図・起動コマンドは作成していない。kickoff gateと02のmake checkは未実施で、Tier 1は未達。UI自動操作に必要な隔離VMもなく、画面確認・スクリーンショット・本人のCode Tourは未実施。

## 今回の文書検証

2026-12-15にrootの計画検査、Python単体テスト31件、Ruff lint・整形検査、git diffの空白検査を実行し成功した。追加文書の相対リンクとsteering参照、番号付きEARS条件39件の存在・重複なしも確認した。

spec_checkはdesign.md・tasks.mdがないためexit 1で、未完了を正しく検出した。requirementsレビュー段階なので後続文書を先回りして埋めず、kickoff完了・実装可能・Tier合格の証拠には使わない。コードを追加していないためGoのbuild/vet/lint/testと02のmake checkは対象外・未実施。

追加で実行したrepository全体のcheck_doc_refsは、変更していない18-event-sourcing計画の未生成DBパス2箇所を検出しexit 1だった。02の追加参照に欠落はないが、repository全体の参照検査成功とは報告しない。18の将来のDBを検査のためだけに作らず、別教材の実装にも着手していない。

## 後続の実装承認

2026-12-15、ユーザーがTypeScript＋Node.js＋Hono＋SQLiteとDocker必須を選択し、design.mdの設計と実装順序を承認した。tasks.mdへ39条件を対応させ、Docker内L1ゲートの通過後にTDDで実装した。Go計画からの変更はADRとsteeringへ記録。事業検証対象外・03以降未着手・AWS配備なしは維持する。
