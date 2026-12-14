# 0004: プロダクトごとのGitHubリポジトリ

状態: superseded by [ADR 0005](0005-single-repository.md). 2026-12-14時点では採用されていた。

## Context

01は実装済み、02〜25は計画段階。これまでGitを初期化していなかったため、依存ファイルのコミットと、教材ごとの変更履歴が不足していた。共通計画・起動管理の説明を25箇所へ複製せず、個々のプロダクトを独立した履歴で管理したい。

## Decision

所有者は接続済みのmaton369。親をarchitecture-practice、各教材をarchitecture-practice-{番号}-{slug}とする。すべてpublic。親に共通計画・Terraform参照定義・起動/検査ツールを残し、apps配下の25プロダクトはそれぞれ独立したGit submoduleとして参照する。[リポジトリ一覧と手順](../REPOSITORIES.md)を正とする。

選択肢は(1)単一repo、(2)各repoへ共通資料とツールを複製、(3)親repoと個別repoをsubmoduleで結ぶ、を比較。(1)は個別repoという依頼を満たさず、(2)は共通説明・実装の重複を増やすため(3)を採用する。01は既存のコード・試験・教材を保存し、未実装24本はREADMEで個別計画と状態を示す。空の完成済みアプリや偽の合格記録は作らない。

## Consequences

各教材は独立してcommit/pushし、その後親repoのgitlinkを更新する。実行時は親のapps配下の配置が必要で、単体cloneだけで動く自己完結repoではない。初回は親をrecurse-submodules付きでcloneするか、必要な教材だけsubmodule initする。起動・停止・削除の契約は維持する。

今回の初回commitは現状のsnapshotであり、過去のRed/Green履歴を後から再現したものではない。今後は実際の差分をその時点で保存する。公開対象はソース・合成fixture・教材・参照Terraformのみ。ローカルデータ、秘密、cache、state、plan、個人設定は含めない。アプリ公開・バイナリrelease・AWS配備・ライセンスの自動付与は今回の範囲に含めない。
