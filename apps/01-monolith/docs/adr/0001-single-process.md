# ADR 0001: 単一バイナリ・具体Store・SQLite

状態: 実装済み（2026-12-14）。本人だけ・合成データ・ローカル教材としてTier 1を適用。

## 背景と選択肢

1. Go標準HTTP/HTML＋SQLite。1バイナリで処理とTxを追える。
2. TS SPA＋API＋PostgreSQL。画面とDBの管理が増え、今回のモノリスの観察には不要。

SQLite driverはCGO不要のmodernc.org/sqliteを選択。mattn/go-sqlite3はCGOとplatform依存が加わる。Goは導入済み1.26.3から、同系列の修正済み1.26.12をtoolchainでrepo cacheへ取得する。SQLiteはv1.64.0に固定。検査ツールはgolangci-lint2.16.0、gitleaks8.30.1を公式releaseのchecksumと照合する。

## 決定

1を採用。web→library→具体Storeで十分。モノリスでも責務は分けるが、DI framework、interface一般化、外部認証やキューは加えない。貸出の重複はDBの部分一意index、返却再送は同じloan IDへのCOALESCEで扱う。日時はUTCの固定nanosecond表現に揃え、比較とJST表示を分ける。

## 影響

1つのserviceとDB、1つのCompose projectとして起動・停止する。合成利用者switchはserver sessionを使うが、本番用認証ではない。CSRF・Host・認可はfixtureでも省かない。本人の操作・コード理解が未確認なら学習完了とはしない。

Dockerは当初停止していたが、利用者が起動後に接続できたため当初計画どおりComposeを正式経路とした。native buildはデバッグ用artifactだけに留め、別の常駐起動managerは追加しない。共有launcherは教材の起動排他だけを担当し、アプリframeworkにはしない。

## 制約と返済条件

schema version1、backupは同じvolume内の学習snapshot、sessionはメモリ内で再起動時に失効。公開・実データ・実認証の追加時は設計とTierを見直す。schemaを変えて旧imageへ戻す場合はデータsnapshotも必要。失って困るデータは持ち込まない。
