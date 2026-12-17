# Code Tour

入口→認証→業務→保存→応答を次の順で読む。static checkerの成功と本人の理解は別に確認する。

| 順 | 読む場所 | 役割・呼出し先 |
|---|---|---|
| 1 | [Caddyfile](../Caddyfile) | 固定pathからHR/Attendanceを選ぶ。認可を行わない |
| 2 | [HR app](../src/workforce/hr/app.py) / [Attendance app](../src/workforce/attendance/app.py) | form/queryを検証し、serviceへ主体・ID・versionを渡す |
| 3 | [Web](../src/workforce/common/web.py) | asyncでbodyを8KiBまで読み、同期route内でCSRF/sessionを照合。safe errorとSSR/PRGへ戻す |
| 4 | [Identity](../src/workforce/common/identity.py) | 共有DBのsession/membershipからActorを作る。passwordはHRだけへ送る |
| 5 | [HR](../src/workforce/hr/service.py) | 社員CRUD。退職前に社員lockと未終了確認。Attendanceのコードを呼ばない |
| 6 | [Attendance](../src/workforce/attendance/service.py) | 社員→打刻のlock順、partial indexとTxで状態を確定する |
| 7 | [Database](../src/workforce/common/db.py) / [migration](../migrations/0001_workforce.sql) | poolの取得/返却、commit/rollback、固定schemaとseed。DBの動的rowはserviceのPydantic DTOへ検証して返す |
| 8 | 各serviceのtemplates | Jinja2のHTML autoescape。tenantや保存状態の判断をHTMLだけに任せない |

型検査は関数間の契約を確認するが、SQLの構文・返す列・業務上の認可は保証しない。実PG/HTTP試験とschema同期を併用する。共通dbのRowはdriver境界の動的値であり、serviceの外へ未検証で返す設計にはしない。

最初の変更演習は社員名の上限変更。requirements→共通入力検証→DB CHECK→test→UI maxlengthの影響を調べる。元のmigrationを書き換えず、次の版のmigrationとして設計する。
