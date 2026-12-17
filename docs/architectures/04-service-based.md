# 04 サービスベース：個別学習計画

品質目標: **Tier 1**。[実装・技術検証と本人の未確認](../../apps/04-service-based/docs/quality.md)を区別する。[共通の完了基準Q01〜Q10](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 配置・分割。[全体計画](../PLAN.md)の順に進める。2026-12-18にPython版を実装。[Code Tour](../../apps/04-service-based/docs/code-tour.md)が実ソースの入口。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

本教材ではRichards/Fordの用語法に従い、粗粒度業務サービスを独立配置し、単一の共有DBを使う。SOAやサービス一般の同義語にはしない。

この厳密な名称での企業本番採用は一次資料で未確認。Country Roadの連携事例は企業連携の関連例で、共有DB型の実証には用いない。定義は書籍公開部分を根拠とする。

参考: [Richards/Ford 第13章（公開部分）](https://www.oreilly.com/library/view/fundamentals-of-software/9781492043447/ch13.html)、[Country Roadの企業内連携事例](https://aws.amazon.com/blogs/architecture/how-country-road-group-built-a-pattern-driven-integration-solution-on-aws/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

人事・勤怠管理。人事の在籍情報を勤怠も参照するため、プロセス分離と共有schemaへの結合が現れる。

## 3. 設計上の特徴とコードの読み順

`hr.service.HR.retire`がemployees更新。`attendance.service.Attendance.clock_in`が共有employeesをFOR UPDATEで確認し打刻保存。`clock_out`は開いている打刻を閉じる。実経路とlock順は[構成図](../../apps/04-service-based/docs/architecture.md)。

ソースの依存契約: 両サービスは共有DBschemaに依存しコードの相互importは禁止。employees書込はhr、attendanceは参照・ロックのみ。service間APIがなくてもDB経由で結合することを示す。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

employeeとattendanceのCRUD相当、department/status/date検索、date/ID順pageを加える。clock-in/outは打刻状態を変えるdomain operation。tenantはHRとattendanceの両serviceでmembershipから確立し、共有PostgreSQLのすべてのqueryに適用する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 在籍社員、打刻一覧。社員退職、出勤・退勤。1社員の未終了打刻は1件、退職済みは新規出勤不可。給与・労務法規は扱わない。

## 5. 技術・データ・実行環境

Python3.14/FastAPI/Psycopg/Jinja2のhr/attendanceの2 app、PostgreSQL18、Caddy。先行3教材と異なるbackendを使う。runtimeの上限合計は約1.2GiB（bootstrap含む）、toolsは別枠で最大2GiB。Docker VM/OSの余裕は別。入口18004。全version/digestはDockerfile/uv.lockで固定する。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> P[ローカルproxy]
    P --> H[HR service]
    P --> A[Attendance service]
    H --> DB[(共有PostgreSQL)]
    A --> DB
```

AWS図は[Terraform root](../../infra/terraform/labs/04-service-based/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            hr["EC2: hr"]
            attendance["EC2: attendance"]
            postgres["EC2: postgres"]
            postgres --> disk_postgres[("専用EBS: postgres")]
            edge -->|TCP 8080| hr
            edge -->|TCP 8080| attendance
            hr -->|TCP 5432| postgres
            attendance -->|TCP 5432| postgres
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 打刻画面
    participant A as Attendance
    participant D as 共有PostgreSQL
    U->>A: 出勤
    A->>D: BEGIN / employee FOR UPDATE
    D-->>A: 在籍
    A->>D: 打刻INSERT・COMMIT
    A-->>U: 打刻済み
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 出勤・退勤後にhrだけ停止し、在籍済み社員の打刻が共有DB経由で動くことを確認。
2. DB停止では両サービスが失敗すること、退職と出勤の同時要求が社員行ロックで順序付けられることを確認する。
3. employeesの列名変更を互換migrationの前後で試し、片方の独立更新が他方へ与える影響を記録する。

## 9. 学習完了条件

独立プロセスでもDBが共有結合点になることを説明できる。二重出勤なし、退職後の出勤拒否。10とのDB所有の違いを図示できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

`apps/04-service-based/` で `make up` → `make init-auth` → `make check` → `make down` → `make destroy`。実行例・backup/restore・複数imageのrollbackは[README](../../apps/04-service-based/README.md)。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。

固有の対象: hr/attendance/dbを個別停止可能にする。destroyで当該PG volumeとproxyを撤収。

## 11. 再現限界とAWS利用判断

ホスト障害は同一Macなので分離できない。共有DBをサービスごとへ分けると10の学習になってしまう。AWS実行不要。
