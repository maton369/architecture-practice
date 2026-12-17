# ソフトウェアアーキテクチャ学習計画

MacBook Pro M4・16GBで、25方式の小さな教材を独立実行して学ぶための計画です。学習計画・図・AWS対応のTerraform定義に加えて、01のGo図書館モノリス、02のTypeScript社員名簿、03のRust店舗管理ECを実装しました。AWSは使用しません。

- [01 図書館モノリス: 起動・操作・コードの読み方](apps/01-monolith/README.md)
- [02 レイヤード: TypeScript社員名簿](apps/02-layered/README.md)
- [03 モジュラーモノリス: Rust店舗管理EC](apps/03-modular-monolith/README.md)
- [全体計画と学習順序](docs/PLAN.md)
- [25教材の機能・パターン対応表](docs/CAPABILITIES.md)
- [共通resource・tenant契約](docs/COMMON.md)・[テナント境界演習](docs/TENANCY.md)
- [全プロダクトのTier 1完了基準](docs/QUALITY_TIER1.md)
- [開発規約と静的検査の対応](docs/CODING_STANDARDS.md)
- [単一GitHubリポジトリの管理手順](docs/REPOSITORIES.md)
- [方式・実行環境・費用の比較](docs/COMPARISON.md)
- [ローカルからAWSへの対応](docs/PORTABILITY.md)
- [Terraformの読み方と未実装範囲](infra/terraform/README.md)
- [調査資料](docs/SOURCES.md)・[検証結果と未検証事項](docs/VALIDATION.md)

ローカル検査（追加依存・AWS接続なし）:

```sh
python3 scripts/check_plan.py
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 -m compileall -q scripts
```

初回は `git clone https://github.com/maton369/architecture-practice.git` で取得します。計画・共通ツール・各教材はこの単一リポジトリ内の通常ディレクトリです。25本を取得しても同時起動はしません。

01は `cd apps/01-monolith` → `make setup` → `make up` で起動し、<http://127.0.0.1:18001> から操作できます。`make check` と `make smoke` を検証済み。本人の操作・コード理解は未確認のため、Tier 1総合完了とは判定していません。Git/lockfileの状況は[品質記録](apps/01-monolith/docs/quality.md)を参照。02は[Docker版社員名簿](apps/02-layered/README.md)を実装し、localhost:18002で操作できます。開発から検査・実行までDockerを必須とします。03は[Rust店舗管理EC](apps/03-modular-monolith/README.md)で、実passwordログインと店舗/役割の分離、商品・在庫・注文の公開module APIと単一Txを学べます。技術検証と本人の確認は[03品質記録](apps/03-modular-monolith/docs/quality.md)で区別します。04以降は未実装です。Terraformのfmt/validate/mock test/tflintは実行環境不足で未検証です。
