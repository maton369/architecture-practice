# AWS参照構成と任意実機演習

2026-12-14確認。**今回は調査・計画のみ。AWS資源の作成、アカウント操作、デプロイ、CLI実行は行っていない。** 明示承認前に作成しない。

## ローカル完結とTerraformの位置付け

AWSは使用せず、このPCで学習を完了させる。Terraformは追加依頼に基づいて作成した比較用の資源定義であり、実行予定は置かない。全25教材に独立rootを置き、24教材は同じアプリ・PostgreSQL・NATSをEC2へ写す。12はLambda/S3/Logsへ対応する。

[移植契約](PORTABILITY.md)は、同じコードを使える部分、設定・データ移行が必要な部分、マネージドサービス固有で再現できない部分を分けている。[Terraform README](../infra/terraform/README.md)に読む順、入力、検証、未実装範囲、撤収手順を記載した。

## Terraformと対応するAWS全体図

```mermaid
flowchart LR
    PC[学習者PC] -->|SSM session| SSM[AWS Systems Manager]
    subgraph AWS["学習アカウント / 東京"]
        subgraph VPC["教材ごと専用VPC / 単一AZ"]
            IGW[Internet Gateway / default route]
            subgraph SUBNET["public subnet / public ingressなし"]
                A[EC2 arm64: 実行group A / SG A]
                B[EC2 arm64: 実行group B / SG B]
                DA[(専用encrypted EBS A)]
                DB[(専用encrypted EBS B)]
                A --> DA
                B --> DB
                A -->|許可edgeのTCP portのみ| B
            end
            A -->|outbound HTTPS 443 / public IPv4| IGW
            B -->|outbound HTTPS 443 / public IPv4| IGW
        end
    end
    IGW --> SSM
    SSM -.->|セッション経由でHTTP port転送| A
```

1教材1VPC/1subnet/1route table/1IGW。1実行group1EC2/1SG、所有データがあるgroupだけ別EBS。root volumeも暗号化。各EC2はSSM接続のためpublic IPv4とHTTPS egressを持つが、外部からのingressは作らない。NAT Gateway・有料interface endpoint・SSH key・ALBは不要。SSM AgentとDockerを含むレビュー済みarm64 AMIを将来入力する。

個別図の矢印は**接続を開始する側→宛先**。イベント配信の論理的な流れと逆向きに見える場合も、NATS clientがbrokerへ接続することを示す。SGは `locals.tf` のconnectionsにある組だけを許可する。Silo/Cellのapp間へ横方向の許可は置かない。専用VPCは教材の独立撤収のためで、全25個を同時起動する計画ではない。

AWSのホスト・disk定義までをTerraformに含め、アプリ自動配備、AMI作成、OS設定、diskのformat/mount、Compose override、DB migration/seedは含めない。これらはアプリ実装時に用意して実測する計画。本段階のTerraformをapplyしてもアプリは起動しない。RDS/SQS/SNS/S3への任意のサービス置換は直接移植の既定にせず、必要ならadapterと保証を別途検討する。12以外のS3/RDS/SQS/SNSは作成しない。

全EC2はSingle-AZ、セルも同一AZでありHAではない。VPC間peeringなし、常設監視なし。HTTPS egressはSSM用だが、宛先単位の完全な外部通信遮断ではない。アプリから外部APIを使わないという実装契約は別に守る。

## 将来の参考: 12 サーバーレス画像変換

ローカルでhandler契約と変換は学べる。AWSが必要なのは、実際の関数初期化・IAM・実行制限・課金を観察するときだけ。現在の計画では実施しない。将来、本人がクラウドでの確認を希望した場合にだけ以下を用いる。cold startは毎回発生するとは保証しない。負荷試験と自動scale性能測定はしない。

最小構成案:

- Lambda1関数、Go arm64 Linux ZIP（provided.al2023系は実装時にサポート状況を再確認）、512MB、timeout10秒、追加ephemeral storageなし、Provisioned Concurrencyなし、VPC接続なし。
- 非公開S3 Standard bucket1個、input/output prefix、合計保存100MB以内、公開fixtureまたは自作合成画像のみ。Versioning・Object Lock・レプリケーション・S3イベント通知なし。
- IAM実行role1個: 対象inputのGet、outputのPutと最低限のLogs権限。専用customer managed KMS keyは使わずS3既定暗号化。ログに画像・資格情報を出さない。
- CloudWatch Logs log group1個を明示管理し保持1日、取り込み合計10MB以内。ダッシュボード、独自metrics、Logs Insights、alarmsは作らない。
- 呼出入口はローカルAWS CLIの同期Invoke。外部API依存をアプリに作らず、ローカルUIからAWSを常時呼ばない。API Gateway、公開Function URL、CloudFront、ECR、DB、キューは不要。
- 合計1000回以内、保存期間1日以内、結果取得のインターネット転送100MB以内。まず10回、必要なら最大1000回。公開エンドポイントやイベント源を作らない。

[ZIP配備](https://docs.aws.amazon.com/lambda/latest/dg/configuration-function-zip.html)、[Lambda制限](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html)、[reserved concurrency](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)。reserved concurrency=1を設定できるaccount quotaなら利用し、緊急停止は0にする。quotaで予約できない場合は同時実行を手動直列に限定し、設定できない事項を記録する。これらは費用の絶対上限ではない。

## 東京リージョンの単価と課金条件

USD、税・為替・無料枠・クレジット・割引を適用しない。AWS公式Price Listの `current/ap-northeast-1/index.json` <!-- doc-refs: ignore --> をread-onlyで取得して確認した。これは外部から取得する価格データで、repositoryには保存しない。`current` は可変なので実施前に再取得する。単価の最小tierと対象usagetypeを記録する。

| 項目 | 東京単価 | 確認した条件／SKU |
| --- | --- | --- |
| Lambda arm duration | $0.0000133334 / GB秒 | APN1-Lambda-GB-Second-ARM、第1tier、ZSE7CMBEBTMPH8ET |
| Lambda Invoke requests | $0.20 / 100万回 | APN1-Request、3BE8DYKG4FYSZGDW |
| S3 Standard保存 | $0.025 / GB月 | 最初の50TB、CCBFTMENTDWZHXHX |
| S3 PUT/COPY/POST/LIST | $0.0047 / 1000回 | APN1-Requests-Tier1、XAKHUSC46NWC9PPM |
| S3 GET等 | $0.00037 / 1000回 | APN1-Requests-Tier2、9C7873KU3ZQBD6BJ |
| Logs Standard取込 | $0.76 / GB | APN1-DataProcessing-Bytes、CWB2GTZJXNX3TA6H |
| Logs保存 | $0.033 / GB月 | APN1-TimedStorage-ByteHrs、42CVQU4BPES8AWHC |
| 東京→Internet | $0.114 / GB | 最初の10TB有料tier、9ESU2G5WSY6FMZR3。無料転送量も試算に含めない |

価格データ: [Lambda](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSLambda/current/ap-northeast-1/index.json)（publicationDate 2026-12-10T23:59:12Z）、[S3](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/ap-northeast-1/index.json)（2026-12-10T17:55:31Z）、[CloudWatch](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/ap-northeast-1/index.json)（2026-12-11T17:45:47Z）、[Data Transfer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/current/ap-northeast-1/index.json)（2026-12-10T23:28:59Z）。

課金の説明は[Lambda料金](https://aws.amazon.com/lambda/pricing/)、[S3料金](https://aws.amazon.com/s3/pricing/)、[CloudWatch料金](https://aws.amazon.com/cloudwatch/pricing/)も参照。Lambdaは回数とメモリ×課金実行時間（初期化等を含む請求対象時間、ミリ秒単位）が基本。設定した512MBは0.5GBとして計算する。リトライも回数・実行時間へ含める。Provisioned Concurrencyは使わない。S3 Standardに固定の最低月額はないが、保存とAPIリクエストは課金される。ログも関数停止後に保持していれば保存料金が続く。無料枠が残っていることを前提にしない。

## 小規模演習の試算

同じfixtureの反復を含め1000回、課金時間1秒/回、メモリ0.5GB、S3保存0.1GBを1日、PUT/LIST合計2000回、GET1000回、ログ取込0.01GB・保存0.01GBを1日、Internet転送0.1GB。保存日割りは簡易に30日/月とし、実請求の時間・容量単位で差が出る。

| 内訳 | 計算 | USD概算 |
| --- | --- | --- |
| Lambda計算 | 1000 × 0.5 × 1 × 0.0000133334 | 0.006667 |
| Lambda要求 | 1000 × 0.0000002 | 0.000200 |
| S3保存 | 0.1 × 0.025 ÷ 30 | 0.000083 |
| S3 PUT/LIST | 2000 ÷ 1000 × 0.0047 | 0.009400 |
| S3 GET | 1000 ÷ 1000 × 0.00037 | 0.000370 |
| Logs取込・保存 | 0.01 × 0.76 ＋ 0.01 × 0.033 ÷ 30 | 0.007611 |
| Internet転送 | 0.1 × 0.114 | 0.011400 |
| 合計 | 上記合計 | 約0.036 |

1000回がすべて10秒に達するなら、他の量が同じ場合は約$0.096。これは保証上限ではなく入力条件付きの概算。削除のLISTなどの追加要求、ログ量、同じaccountの他資源は別。画像合計100MB制限は1回1MB制限とは別に守る。

実施前に**上記資源だけ・1日・1000回・費用目安$1以内**の承認を得る。$1は自動停止の仕組みではない。10回終了時と実験終了時にInvoke回数・Duration・S3容量・ログ量を確認し、Billingの反映遅延も踏まえて回数/サイズで制限する。メール禁止のため通知用メールサービスは足さない。費用超過が疑われたら呼出しを止め、関数予約同時実行を0にできれば設定し撤収する。予算通知だけで課金が止まるとは説明しない。

## 承認後に行う体験の順序

1. ローカルの同じ合成fixtureとhandlerが動くこと、資源名一覧・IAM policy・予定削除対象をレビューする。最新東京価格とaccount quotaを確認する。
2. 明示承認後だけ最小資源を作り、fixtureを置く。アプリにAWS資格情報を保存しない。
3. 初回と反復Invokeのログを比較し、実行ID・初期化情報・課金時間を観察する。cold startを出せなければ未観測と記録する。
4. policyで許可していないinput/outputへの操作がAccessDeniedになること、timeoutの応答、再送時に同じ出力keyになることを確認する。
5. 総回数・容量・経過時間を記録し、その日のうちに削除する。ローカルの保存adapterとの差と未観測をexercise-logに残す。

## 削除・課金停止確認

承認時に関数名、bucket名、log group、role/policyを実名で記録し、その一覧だけを削除対象にする。無関係な既存資源へ操作しない。

1. ローカルInvokeを停止。イベント源・公開URLが存在しないことを確認。可能ならreserved concurrency=0で呼出停止。
2. S3のinput/outputを削除。multipart uploadが残ればabort。versioningは既定で無効だが、もし有効化されていたら全version/delete markerも確認してからbucketを削除。
3. Lambda関数（作っていればalias/versionも）を削除。ZIPはローカル生成領域から削除。
4. CloudWatch log groupを明示削除。関数削除だけではlog groupは消えない。
5. roleへ付けた専用policyを外して削除し、専用roleを削除。既存managed policy自体は消さない。
6. APIのGet/Listで関数・bucket・log group・roleが残っていないことを確認。Billing/Cost Explorerの反映後にも新規使用量が続かないことを確認する。削除直後の請求表示0を完了条件にしない。

IAM以外の資源は停止だけでなく削除する。S3とログの保持を残さない。ECR/VPC/EC2/EBS/RDS/SQS/SNSはこの実機演習では作成しないため、残存確認一覧にも「未作成」と記録する。

## EC2/EBS参照定義の費用と撤収

現在は実行しないため実費は$0。将来、12以外を実際に動かす場合は、rootのhost数n・data disk所有者数d・実行時間hから次の項目を見積もる。全rootの同時実行は計画しない。

- EC2 t4g.small Linux On-Demand: 東京の参考値$0.0216/時間。[非公式の地域別集計](https://www.ec2db.com/instances/t4g.small)で確認した値で、今回AWS公式の該当SKU価格までは取得できていない。実行前に[公式EC2料金](https://aws.amazon.com/ec2/pricing/on-demand/)で再確認する。
- public IPv4: 各稼働hostに1個、$0.005/時間。[公式VPC料金](https://aws.amazon.com/vpc/pricing/)。専用Elastic IPは作らない。停止・再起動でpublic IPが変わってもprivate endpointを使う。
- EBS gp3: root8GB×n＋data8GB×d。東京の参考値$0.096/GB月。[地域別集計](https://cloudkeep-io.github.io/ebs-pricing/)を参照。今回公式SKUの検証は未完了のため、実行前に[公式EBS料金](https://aws.amazon.com/ebs/pricing/)で再確認する。追加IOPS/throughput・snapshotは作らない。
- インターネット転送、AMIやイメージを別途作成・保存した費用は別。SSM標準セッションを使い、paid advanced featureは設定しない。常設CloudWatch Logsもこのhost moduleでは作らない。

参考の式は `n × h × (0.0216 + 0.005) + 8 × (n + d) × 0.096 × h / 730`。月730時間で簡易日割り、無料枠なし、転送を除く。n=1/d=1/h=1なら約$0.029、n=5/d=3/h=1なら約$0.142。ただし上記の参考単価は一部非公式であり、予算承認用の確定見積もりではない。実際の秒単位・最低課金条件は作成前に公式で再確認する。

停止だけでは別EBSの保存課金は続く。撤収は対象rootのstateだけでdestroy planを読み、承認対象のEC2・root/data EBS・volume attachment・SG rules・SG・SSM IAM/profile・route・route association・IGW・subnet・VPCを削除する。別途作ったAMI/snapshot/artifactはTerraform外の一覧で確認する。自動で全accountを削除するスクリプトは作らない。
