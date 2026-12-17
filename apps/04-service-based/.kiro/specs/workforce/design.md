# Design Document

## Overview

Python/FastAPIをHR/Attendanceの2つのASGI appとして配備し、共有PostgreSQLへPsycopgの同期poolで接続する。業務routeはsync関数としてthreadpoolで動かし、bodyの上限付き読取だけをasync依存へ置く。ORMは使わず、固定SQLと値引数を読む。選定はADR 0001、認証/ロックはADR 0002。段階判断はユーザーから委任済み。

## Architecture

```mermaid
flowchart LR
    B[Browser] --> E[Caddy :18004]
    E --> H[HR / FastAPI]
    E --> A[Attendance / FastAPI]
    H --> D[(Shared PostgreSQL)]
    A --> D
```

コードの依存はhr→common、attendance→common。相互importとservice間HTTPは拒否する。DBのemployeesはHRが書き、AttendanceはSELECT/FOR UPDATEだけ。HRは退職時にattendanceの未終了を参照する。共有schema/identityは独立配備でも変更時の調整が必要な結合点である。

## Components and Interfaces

- `common.db.Database`: bounded poolを所有し、`connection()`のcontextでcommit/rollbackと返却を行う。DB処理はrequestの同期thread内に閉じる。
- `common.identity.Identity`: Argon2id、session生成/回転/失効、membershipからActorを解決。passwordはHRのloginだけへ送られ、AttendanceはsessionのDB照合だけを行う。
- `hr.service.HR`: `create/edit/retire/archive/list/detail`。tenantとversionを引数にし、退職はemployee lock後に未終了打刻を確認する。
- `attendance.service.Attendance`: `clock_in/clock_out/correct/void/list/detail`。全更新でemployee→attendanceの順にlockする。
- `common.web`: bounded body/field、認証/CSRF、safe error/PRG/JST/検索、response headers、request ID。業務SQLを持たない。
- `hr.app`と`attendance.app`: 個別routerとlifespan。Caddyは`/attendance`・`/entries/*`をAttendance、それ以外をHRへrouteし、認可を代行しない。

APIはHTML formのPOST。社員は`/employees`、`/employees/{id}/edit|retire|archive`、打刻は`/entries`と`/entries/{id}/out|correct|void`。一覧/詳細GETは自社条件を必須とする。IDはtenant内整数、更新は期待version、一覧は固定allowlistのsort/filter/pageだけを受け付ける。

## Data Models

users(username, password_hash nullable)、memberships(username, tenant_id, role)、sessions(id_hash, csrf, username nullable, expires_at)、employees(tenant_id, local_id, number, name, department, status, archived, version)、attendance(tenant_id, local_id, employee_id, started_at, ended_at nullable, voided, version)、schema_migrations(version, digest)。NULLのpasswordは未初期化、NULLの終了時刻は未終了を意味する。

tenantとlocal IDの複合PK/FK、tenant/numberのUNIQUE、未終了だけのpartial UNIQUE(tenant, employee_id)、終了>開始/24時間以内/voidedなら終了済みのCHECK。新規社員/打刻のID割当はTx内のtenant別advisory lockで直列化し、worker数増加によるMAX+1競合を避ける。schema migrationのdigestを保持し、起動で書換えを黙認しない。

## Error Handling

不正入力400、未認証401、role/CSRF403、tenant-scoped不存在404、重複/状態/version409、DB timeout/停止503。driver例外/SQL/DSNをHTTPやlogへ出さない。本文8KiB、query長/件数/pageをboundedにし、HTTP/DB/KDFの期限/同時数を固定する。

## Security

- 認可: membership由来Actorを両appで解決し、serviceとSQLでもtenant/roleを確認。PGのruntime roleはshared DMLで、DB権限だけによるservice間隔離とは主張しない。migration ownerとruntime roleは分け、runtimeはsuperuser/ownerにしない。RLSは今回導入せず、05との比較を残す。
- 返す項目: 合成社員/打刻の業務値・versionのみ。PHC/session/Cookie/CSRFをログやsnapshotへ採取しない。HTMLをautoescapeし、responseにCSP/no-store/frame拒否/nosniffを付ける。
- 取得量の上限: 社員100件/社、一覧default20/最大50/page100、session256、KDF同時2、login5回/利用者/分と10回/接続元/分。後者はlocal proxy共有の粗い制御で、分散rate limiterとは扱わない。

## Invariants and Impact

- 不変条件: 退職/削除社員に未終了打刻を作らない。二重出勤なし。lock順は常にemployee→attendance。退職と出勤の競合で一方だけ成功し、失敗はrollback。tenantの複合制約とSQL条件を両方維持する。
- 影響範囲: 新規04とroot launcher/CI/registryの登録だけ。01〜03の業務/データと05以降の実装へ広げない。単一app前提のlauncher snapshot機能は複数imageを同一checkpointで扱える形へ拡張し、旧教材の挙動を回帰試験する。
- 代替案: DBごと分割/社内HTTP照会は10と重なるため採らない。社員状態のcache/replicationも不要。Python/Flask、Java/Spring、ORM、独自proxyの比較はADRへ集約する。

## Testing Strategy

要件1/7は実ComposeのHTTP/停止/再開と依存検査。要件2/3/5は実PG・別pool接続・HTTP経由で、table tests、tenant/role/CSRF、version、FK/partial index、同時出勤・退職順序、lock timeout、rollbackを確認。race試験はsleepだけに頼らずconnectionのlock状態とthread barrierを使う。要件6は実Argon2とlogin/logout/expiry/偽造/上限、両appへの同じcookieの照合。要件4/8は実router・型/lint/SQL/AST・schema同期・一時browserを実行する。coverage値と本人の理解を分け、通常DBで故障実験しない。
