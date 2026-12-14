# ローカルからAWSへの対応契約

現在は計画とTerraform資源定義だけを作成する。全教材の学習はM4/16GB内で完結させ、AWS実行を完了条件にしない。将来移植する場合も業務モデル・ユースケース・イベント契約を維持し、実行環境の設定を分ける。

## 「置き換えられる」の範囲

| ローカル | 最初のAWS対応先 | 維持するもの | 必要な移植作業 |
| --- | --- | --- | --- |
| Go/TS/Javaの実行group | arm64 EC2、同じruntime/container | アプリコードとプロセス境界 | Linux arm64 build、イメージ転送、group別Compose設定 |
| 専用Compose volume | 所有group専用encrypted EBS | DB/file所有、保存schema | format/mount、UID、保存先設定、停止して整合したbackup/restore |
| PostgreSQL container | PostgreSQLを置く専用EC2 | RLS、schema、role、SQL | 接続先/TLS/ローカル生成資格情報。RDSへの変更は別の選択 |
| NATS JetStream | 専用EC2のJetStream | subjects、consumer、ack、retention | broker接続先とvolume。SQS/SNSへの直接交換はしない |
| Compose network | 教材専用VPC＋group別SG | 許可する通信の方向とport | service名→private endpointの設定、不要なhost公開portの撤去 |
| localhostの画面入口 | SSMからEC2のHTTP port転送 | 画面URLのlocalhost利用 | operator用SSM権限・Agent・将来のSession Manager plugin |
| テナントsession | 同じローカル認証実装 | 合成ユーザー、membership、認可 | cookie/接続設定だけ。外部認証基盤は追加しない |
| RIE handler＋FileStore | Lambda handler＋S3Store | 画像変換core、入力event形式 | 12だけ保存adapter・env、ZIP/実行IAM。自動scaleは同等ではない |

GoはMacバイナリをEC2へコピーせずLinux arm64へbuildする。TSは同じmodule成果物をLinuxの対応Nodeで動かす。Java/FFmpeg/Igniteもarm64と依存runtimeの互換性を実装時に確認する。現時点ではアプリartifactもComposeも作成していない。

## 実装時に用意する設定境界

将来、各アプリ内で `HTTP_BIND`、依存先のbase URL、`DATABASE_URL`または`DATA_DIR`、`NATS_URL`等を組立て入口で読み、domain/use case内にlocalhostやAWS endpointを埋め込まない。値の名前は採用する教材のAPIに合わせて固定し、`config`から組立てる。存在しない依存のenvは増やさない。

ローカルprofileはCompose service名と生成専用volumeを使う。AWS profileではgroup内だけのComposeを動かし、group間はTerraform出力のprivate IPへ接続する。HTTPは各groupの8080、PG5432、NATS4222、Ignite10800/47100/47500を契約とする。ホスト公開の18001〜18025はローカル入口の番号であり、AWSの全hostへ公開するportではない。

DB接続情報や内部context署名鍵は実装時にローカル生成し、state・ソース・平文のtfvars・user_dataへ入れない。TerraformはDB内のuser/schema/policyを設定しない。それらは同じmigration/seedで作り、app用とmigration用roleを分離する。EC2 instance roleはSSM接続だけに使い、アプリから不要なAWS権限を利用しない。

データを持つgroupには専用disk1個、持たないgroupにはroot diskだけ。Siloではtenant-a/bが各自のdiskだけをmountし、Cellではcell-a/bが各自のdiskだけをmountする。VMのdevice名はNVMeで変わるため `/dev/sdf` を直接filesystem名として決め打ちせず、EBS volume IDから識別する。ローカルのDocker volumeを無条件でコピーせず、SQLite/PG/JetStreamの手順に従って停止付きで移す。

## Terraformが作るもの・後続作業

24教材の共通host moduleはVPC/subnet/route/IGW/SG、SSM role/profile、EC2、所有者別EBSとattachment。12はprivate S3、public access block、暗号化、log group、Lambda、最小IAM。どのmoduleにもprovisioner、remote-exec、local-exec、アプリのshell bootstrapは置かない。

将来のアプリ実装で、レビュー済みAMIの選定、volume mount、group別Compose override、artifact転送、migration/seed、設定注入を具体化する。それまでは「資源定義を用意した」状態であり「AWSでも動作確認済み」にはしない。今のTerraformがアプリを自動起動しないことは意図した範囲制限。

図とrootは同じgroup/edge表で対応する。[対応台帳](aws-topology.json)は文書検査用で、Terraformが実行時に読み込む設定ではない。Terraformの正式入力は各rootの `locals.tf`。台帳・図・localsを変更した場合は同時に整合検査する。

## AWSネイティブへ替える場合の追加判断

- PostgreSQL→RDS: SQLとRLSの多くは維持できても、管理者権限、role、拡張、接続TLS、backup/削除課金は異なる。role検証とmigrationを再確認する。
- JetStream→SQS/SNS: subject/filter、独立durable、ack、retention、順序、再配信、DLQの契約を写し直す。単なるURL差替えとは呼ばない。必要時にport/adapterと契約テストを追加する。
- file→S3: atomic renameやfilesystem lockは同じでない。成果物keyと公開確定を設計し直す。12は既にこの差分を含めた小さい演習とする。
- EC2→ECS/Lambda: process寿命・状態・disk・並行性の制約が変わる。今回のTerraformへ自動で追加しない。

## ローカルで完了する対応確認

AWSアカウントなしで、学習者が「このCompose serviceはこのEC2、このvolumeはこのEBS、この接続はこのSG rule」と図・Terraformを照合できればよい。各方式のコード差分も同じ境界に対応していることを説明する。12のcold start/IAM/課金、セルの実AZ障害、gridの実ホスト分断は未再現欄へ記載する。未再現を埋めるためにクラウド利用を必須化しない。
