# AWS対応のTerraform参照定義

学習はローカルで完結する。このTerraformは25教材のAWS資源を読むために作成した。AWSへ接続・作成・配備はしていない。**アプリ、AMI、container、mount、migrationの実装は含まない。** Terraform applyだけで教材アプリは起動しない。

読む順: [全体計画](../../docs/PLAN.md) → [移植契約](../../docs/PORTABILITY.md) → [ADR 0003](../../docs/adr/0003-local-first-aws-portability.md) → 対象rootのlocals.tf → main.tf → modules内のresources → outputs.tf。各rootへのリンクは[比較表](../../docs/COMPARISON.md)にある。

## 構成と入力

`labs/<教材slug>/` が独立root・将来の独立state。24教材は `modules/lab-hosts`、12は `modules/image-function` を呼ぶ。同時に全rootを起動する仕組みはない。providerは東京固定、allowed_account_idsで入力した学習accountに限定。credentialsをTerraformへ渡す変数はない。

| 入力 | 使用root | 意味 |
| --- | --- | --- |
| aws_account_id | 全部 | 将来承認される12桁account ID。コードへ実account情報を埋めない |
| resource_prefix | 全部 | 教材ごとの一意prefix。タグ・名前で撤収範囲を識別 |
| ami_id | 12以外 | 東京のarm64、Docker/SSM Agent入りのレビュー済みAMI。AMI作成は未実装 |
| availability_zone | 12以外 | 東京の単一AZ。同じ教材内は同一AZでHA保証なし |
| bucket_name | 12 | globally uniqueなprivate bucket名 |
| package_path / package_sha256_base64 | 12 | 将来buildするGo arm64 ZIPとそのhash。現時点ではartifactなし |

既定のaccount・AMI・ZIPは入れず、実資源を作るための入力を要求する。EC2はt4g.small、CPU creditsはstandard、root8GB gp3、必要groupだけdata8GB gp3。すべて暗号化。追加IOPS/throughput、Spot、NAT、ALB、DNS、snapshotは作らない。diskは空で、format/mountは将来の実装課題。

group別SGはlocalsの有向edgeだけをingress/egressへ展開する。ほかにSSM用のHTTPS egressのみ。public IPv4はSSMの外向き接続のためで、public ingressはない。SSMのoperator権限やローカルCLI/pluginは含めない。EC2 instance profileはSSM managed policyのみで、アプリデータ権限を付けない。metadataはIMDSv2必須・hop limit1。

12はS3 private/block-public/encryption、1日保持Logs、Lambda512MB/10秒/予約並行1、prefix限定IAM。public URL・S3通知・API Gatewayは作らない。account quotaで予約並行1が許されない場合、勝手に制約を消さず計画を見直す。

## ローカルでできる検査

新規パッケージ不要、AWS接続なし:

```sh
python3 scripts/check_plan.py
python3 -m unittest discover -s scripts -p 'test_plan_checks.py'
python3 -m compileall -q scripts
# 既存環境にruffがある場合
ruff check scripts
ruff format --check scripts
```

上記はrepository rootから実行する。構造・安全側の設定・図とedge表・教材網羅を確認する補助検査で、HCLの完全な型検査やprovider schemaの代替ではない。

Terraform本体とproviderが**既に使える環境で**行う次のチェックは、今回は未実施。CLI本体は未選択、AWS provider・tflintも未導入であり、依存導入を行わないという範囲を守った。`.terraform.lock.hcl`は作りものを置かず、将来のinit時に実hashとともに生成・固定する。required_versionはTerraform1.11.x、AWS providerは6.x制約。

```sh
terraform fmt -check -recursive infra/terraform
# 次のinitは将来provider導入を許可した検証時だけ。AWS資源は作らないが、取得を伴う。
terraform -chdir=infra/terraform/modules/lab-hosts init -backend=false
terraform -chdir=infra/terraform/modules/lab-hosts validate
terraform -chdir=infra/terraform/modules/lab-hosts test
terraform -chdir=infra/terraform/modules/image-function init -backend=false
terraform -chdir=infra/terraform/modules/image-function validate
terraform -chdir=infra/terraform/modules/image-function test
```

各rootも同様にinit/validateしてmoduleの配線を検証する。全rootが対象。tflintは `tflint --chdir=infra/terraform --recursive`。同梱設定は組込みterraformルールのみで、新しいpluginの取得は前提にしない。provider固有のschema検査はvalidateで行う。

moduleの `tests/security.tftest.hcl` はmock_providerと `command = plan` だけを使用する。実リソースを作るapplyテストは置かない。このmockはTerraformの検査用で、アプリ教材のDB/brokerの実体験を置き換えるものではない。検査未実行を合格と扱わない。

## 将来AWS利用を決めた場合だけ

事前に[料金・撤収](../../docs/AWS.md)と入力値、AMIの実在・arm64対応、資源数、operator権限を確認し、planの作成／レビュー、作成と配備の明示承認を得る。今回は通常のterraform planも実行していない。initだけでAWSを作成しないことと、通常planがproviderのAPI読取・credentialsを必要とし得ることを区別する。

1root1stateとしlocal state/planをGitに保存しない。将来のinitでlockfileを固定する。複数人や継続運用へ変更するときはbackend/lock/暗号化を先に再設計する。CI・自動applyは作らない。

撤収時は対象rootだけのdestroy planを読み、承認された削除を行う。EBSを含む合成データは削除する前提なのでprevent_destroyは置かない。S3はforce_destroy=falseのため、明示的に空にしてからdestroyする。root EBSはterminateで削除、別EBSはTerraformの管理対象としてdestroy、SSM role/profile/policy・SG・route・IGW・subnet・VPCも同stateで削除。snapshot/AMI/他stateの資源は作成しない・巻き込まない。移植準備のため別途AMI等を作った場合は、別途一覧化して撤収する。

未検証: Terraform fmt/validate/mock test/tflint、実AMI、provider lock、EC2上のruntime、disk mount、アプリのAWS動作、本人の理解。アプリは未実装なのでビルド・UIの検証も未実施。

参考: [AWS provider EC2定義](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)、[SG ruleの扱い](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/security_group.html.markdown)、[Terraform mock provider](https://developer.hashicorp.com/terraform/language/tests/mocking)。
