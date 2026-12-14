# 0005: 単一GitHubリポジトリで管理する

状態: 採用。2026-12-14、ユーザーがArchitecture_Practice全体を一つのGitHubリポジトリで管理することを決定。

## Context

ルートには25教材の計画、共通の起動・検査ツール、Terraform参照資料があり、01だけが実装済み。以前のADR 0004では教材ごとの独立リポジトリとsubmoduleを採用していたが、実装・共通ツール・計画の変更を複数repoへ分割する運用より、フォルダ全体を一つのrepoとして扱う方針が指定された。

## Decision

ルート全体を `maton369/architecture-practice` として管理する。`apps/01-monolith` は通常の追跡対象ディレクトリとし、02〜25も計画資料の範囲で同じrepoに置く。過去のsubmodule分割・gitlink更新手順は使用しない。

## Consequences

clone、branch、commit、pushはルートrepoから行う。01の変更も共通計画・検査ツールと同じ履歴に記録される。01の既存ローカルrepoにはコミット履歴がなかったため、そのGit管理情報は統合後の復旧用として作業領域外に保管し、ソースファイルをルートrepoへ取り込む。GitHub上の旧個別repoが存在しても、本判断だけを根拠に削除しない。

公開対象は従来どおりソース・合成fixture・教材・参照Terraformに限る。ローカルDB、snapshot、cache、秘密、認証情報、Terraform state/plan、個人設定は公開しない。公開repoの作成・pushはローカル検査とsecret scanの後に行う。GitHub公開はAWS配備、一般向けサービス提供、binary配布、Tier 2達成の承認ではない。02〜25を実装済みとは扱わず、同時稼働は1教材の制約を維持する。
