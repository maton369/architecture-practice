# ADR 0003: Go検査と計測を固定dev containerへ移す

状態: 採用。2026-12-16。ユーザー指定のDocker必須とGoテスト規約の実践に対応する。

## 背景

01の従来のmake checkはhostのGo/Node/Python/tool cacheを利用していた。coverage・benchmarkを再現可能に記録し、arm64のPCとamd64のCIで同じ規約を適用する必要がある。runtimeの単一Goバイナリ・SQLiteという設計は維持する。

## 選択肢

- host toolを継続: 既存cacheは使えるが、OSごとのbinaryと環境差・hostへの依存導入を引き継ぐ。
- 02のdev imageを共有: Node教材とGo教材のtoolchain・更新が結合し、単独の理解と撤去が難しくなる。
- 01専用の固定dev imageと一時Compose container: build時に依存と検査toolを取得し、networkなしで同じmake checkを実行できる。

## 決定

01専用のDockerfile.tools/compose.tools.yamlを採用する。Go/Node imageは既存の固定digest、Go検査toolは既存installerのversion/checksum、整形依存は既存lockを使う。tidyが参照する推移依存もbuildで取得する。hostへはMake/Docker/起動制御Pythonだけを要求する。

ソースはcmd/internal/scriptsとlint設定をread-onlyで渡し、実DB・home・認証情報・Docker socketは渡さない。schema生成先と.buildは明示した出力先として渡す。compiler/lint cacheは01用の専用volumeへ置く。dev imageの数値UID/GIDをbuild時にhostへ合わせ、Linux CIのreport/schema書込をroot権限やworld-writable化に頼らず行う。cacheを別UIDの環境へ持ち越す場合はtools用volumeを再生成する。launcherの単一教材lockを使い、dev予算は2CPU/2GiBとする。

通常testはrace/shuffle/atomic coverage、benchmarkはrace/coverageを外して別実行する。出力を4ファイルに限定し、CIで7日間保存する。速度・coverageの一律閾値は追加しない。TestMainは学習とpackage一時領域の後始末に限り、DB状態を共有しない。

## 影響

runtime image・業務コード・schema・認可・本番資源は変えない。初回のdev buildとGo compileには取得時間・cache領域が必要になる。旧host cacheは削除せず使わない。検査用cacheの完全撤去は01停止後に`docker compose -f compose.tools.yaml down --volumes`で行う。runtimeのDB volumeはこのtools用Composeに含まれない。image/build cacheは既存方針どおり自動pruneしない。
