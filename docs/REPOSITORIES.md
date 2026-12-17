# GitHubリポジトリ管理

Architecture_Practice全体を単一のpublicリポジトリ [maton369/architecture-practice](https://github.com/maton369/architecture-practice) で管理する。共通計画・起動/検査ツール・Terraform参照資料・各教材は同じ履歴に含める。`apps/` 配下は通常のディレクトリであり、submoduleではない。教材一覧と実装状態は [repositories.json](../repositories.json) を参照。

01は実装・技術検証済みだが、本人の操作・学習確認は未完了。02は追加の実装/設計承認によりTypeScript/Docker版を実装し、[品質記録](../apps/02-layered/docs/quality.md)へ証拠を残す。03はユーザーのRust選択で店舗管理ECを実装し、[品質記録](../apps/03-modular-monolith/docs/quality.md)へ技術検証と本人の未確認を分けて残す。04はPython/FastAPI/PostgreSQL版を実装し、[品質記録](../apps/04-service-based/docs/quality.md)で技術検証と本人の未確認を区別する。05〜25は計画段階であり、コードや架空の合格記録を作らない。全教材を取得しても同時起動はしない。

## cloneと起動

```sh
git clone https://github.com/maton369/architecture-practice.git
cd architecture-practice/apps/01-monolith
make setup
make check
make up
```

各教材は共通の起動・検査ツールとの相対配置を保ったまま、このrepo内で使う。01の起動・停止・データ保護手順は[01 README](../apps/01-monolith/README.md)を参照。

## 日々の変更

すべての変更はrepoルートから通常のbranch・commit・pushで管理する。実装変更は仕様→試験→実装→静的検査・教材更新を行い、実際のRed→Greenと設計判断を記録する。未commitの編集を確認せず捨てたり、force pushや履歴書換えをしたりしない。

```sh
cd architecture-practice
git switch -c feat/example
# 変更と対象の検査後に、関連するファイルをstageしてcommit
git add README.md docs/
git commit -m "docs: update architecture guide"
git push -u origin HEAD
```

01のコード変更後は `apps/01-monolith` で `make check` を実行する。ルートの計画変更後は `python3 scripts/check_plan.py` と `python3 -m unittest discover -s scripts -p 'test_*.py'` を実行する。AWS作成・配備、他教材の実装、外部CI/SaaS導入は別途明示承認なしに行わない。

## 公開範囲

公開対象はソース・合成fixture・教材・参照Terraformのみ。実DB、snapshot、cache、`.env`、鍵、Terraform state/plan、個人設定は含めない。push前にignore対象を確認し、secret scanを実行する。GitHubへのソース公開は、実サービス公開・binary release・AWS配備・Tier 2達成の承認ではない。本人の学習確認が済むまでTier 1全体の完了を宣言しない。

個別repo/submodule方式を採用していた過去の判断は[ADR 0004](adr/0004-product-repositories.md)に残し、現在の単一repo方針は[ADR 0005](adr/0005-single-repository.md)で定める。
