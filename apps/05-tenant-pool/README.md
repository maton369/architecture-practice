# 05 マルチテナント Pool

ソフトウェアアーキテクチャを小規模なアプリで学ぶ教材です。2026-12-18に**事業仮説と技術選定の準備を開始、アプリは未実装**です。品質目標はTier 1で、達成済みという意味ではありません。

- [この教材の個別計画・構成図・AWS図・シーケンス](https://github.com/maton369/architecture-practice/blob/main/docs/architectures/05-tenant-pool.md)
- [学習順序と共通制約](https://github.com/maton369/architecture-practice/blob/main/docs/PLAN.md)
- [Tier 1の完了条件](https://github.com/maton369/architecture-practice/blob/main/docs/QUALITY_TIER1.md)
- [Terraform参照定義](https://github.com/maton369/architecture-practice/blob/main/infra/terraform/labs/05-tenant-pool/main.tf)
- [リポジトリ管理・clone手順](https://github.com/maton369/architecture-practice/blob/main/docs/REPOSITORIES.md)

読む順は[事業仮説と13図](docs/discovery/README.md) → [市場/採算](docs/discovery/economics.md) → [技術ADR](docs/adr/0001-distinct-stack.md) → [kickoff準備](docs/kickoff.md)。C#/.NET 10 LTS＋ASP.NET Core Razor Pages＋Npgsql＋CockroachDB single-nodeを採用候補とし、01〜04のbackend言語/FW/DB製品を避けます。Docker/Composeは必須として継承します。

実面談/購入/継続は0件。TAM/SAM/SOMや価格は学習用の仮値で、事業化は保留です。RLS/ARM64/メモリ/poolをDocker内で検証してから技術案を確定し、steering/spec/L1/TDDへ進みます。現時点で起動できる05のアプリや検証済みの実装結果はありません。同時稼働は1教材だけです。AWSの作成・配備は別途明示承認が必要です。
