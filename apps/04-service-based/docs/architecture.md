# 04の構成と処理経路

HR/Attendanceは別image・別process。共有DBのtable、社員行lock、identityの契約が結合点になる。03の単一binaryとは異なるが、10の独立DB構成ではない。

```mermaid
flowchart LR
    B[Browser :18004] --> E[Caddy / edge]
    E -->|HTTP /employees・login| H[HR / FastAPI]
    E -->|HTTP /attendance・entries| A[Attendance / FastAPI]
    H -->|Psycopg pool 最大4| P[(PostgreSQL / shared schema)]
    A -->|Psycopg pool 最大4| P
```

入口edgeだけが外部と接続できるnetworkを持つ。公開portは127.0.0.1:18004だけ。HR/Attendance/dbはinternal network、PGの5432はhostへ公開しない。runtimeとtoolsのPGは別instance/別networkで、toolsはtmpfs・lab_test DBだけを使う。

```mermaid
flowchart TD
    H[hr.app] --> HS[hr.service]
    A[attendance.app] --> AS[attendance.service]
    H --> W[common.web / identity]
    A --> W
    HS --> D[common.db / pool]
    AS --> D
    W --> D
```

HRとAttendanceの相互importを禁止し、各imageには自分のserviceとcommonだけを含める。HRはemployeesを書き、退職時にattendanceの未終了を照会する。Attendanceはattendanceを書き、employeesはSELECT/FOR UPDATEだけにする。実際のSQL所有検査は[scripts/check_contracts.py](../scripts/check_contracts.py)。共通identity/schemaの変更は両imageに影響し、完全な開発・運用上の独立とは呼ばない。

## 出勤と退職の競合

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Attendance
    participant P as PostgreSQL
    participant H as HR
    B->>A: POST /entries + CSRF
    A->>P: session / membershipを照合
    A->>P: BEGIN / employee FOR UPDATE
    H->>P: BEGIN / 同じemployee FOR UPDATE（待機）
    A->>P: activeを確認・未終了INSERT・COMMIT
    P-->>H: employee lockを取得
    H->>P: 未終了を確認・ROLLBACK
    H-->>B: 409（先に退勤が必要）
```

退職が先なら社員をretiredへ確定し、後続の出勤が409になる。打刻変更は社員→打刻の順でlockする。二重出勤はpartial UNIQUEでも拒否する。ID割当だけはtenant単位の短いadvisory lockを使う。これらはmessage queueや分散Txではなく、共有PG内のTxである。

## AWS参照配置

既存[Terraform root](../../../infra/terraform/labs/04-service-based/main.tf)の4nodeと対応する。AWS資源は作成しない。

```mermaid
flowchart LR
    PC[学習者PC] --> SSM[SSM port forwarding]
    subgraph VPC[ap-northeast-1 / 教材専用VPC・単一AZ]
        E[EC2 edge / Caddy] -->|TCP 8080| H[EC2 hr / Python image]
        E -->|TCP 8080| A[EC2 attendance / Python image]
        H -->|TCP 5432| D[EC2 postgres]
        A -->|TCP 5432| D
        D --> V[(専用EBS)]
    end
    SSM --> E
```

同じcontainer/imageと接続契約を運ぶ参照図で、Terraformだけでapp配備が完了するという保証ではない。secret供給・TLS・HA・実instance容量・課金は未実行。ローカルでは全processが同じMacなので、host故障やAZ障害の分離は再現できない。
