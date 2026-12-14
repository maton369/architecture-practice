# Design

## Overview

HTTP＋HTMLのモノリス1個。3画面、初期3冊、合成会員2人＋読取専用見学者。外部APIなし。CRUD追加は2026-12-14の依頼範囲で、既存のモノリス構造・依存・認可方式を維持する。

## Architecture

cmd/library → internal/web → internal/library → internal/store → SQLite。HTTPからlibraryの具体serviceを呼び、libraryが具体storeのTxを所有。汎用repository、DI container、イベントは導入しない。

## Components and Interfaces

library.BorrowBook(ctx, bookID, Actor)はLoanを返し、ReturnBook(ctx, loanID, Actor)は所有者条件で既存返却を維持。storeはSQLiteの接続と番号付きSQL、webはフォーム・cookie・CSRF・エラー変換。mainは組立て・timeout・shutdown・health/inspect CLI。

CRUDはlibraryのCreateBook(ctx, BookInput, Actor)、Book(ctx, id, Actor)、UpdateBook(ctx, BookUpdate, Actor)、DeleteBook(ctx, id, Actor)。BookInputはtitle/author、BookUpdateはIDとBookInput。webはGET /books/{id}、POST /books、POST /books/{id}、POST /books/{id}/deleteを追加。成功は詳細または一覧へ303。登録は一覧内、編集・削除確認は蔵書詳細内に置く。入力と権限の検証はlibrary、SQLと履歴参照の判定はstore、Txの開始/commit/rollbackはlibrary。

## Data Models

books(id,title,author)、loans(id,book_id,member_id,borrowed_at,returned_at)。有効貸出だけのbook_id一意index、FK、UTC日時。貸出IDはランダム、book IDはSQLiteが採番。schema変更・seed再投入は不要。sessionはプロセス内・上限と期限あり、DBに認証情報を保存しない。編集はtitle/authorを1 SQLで更新し、同時編集は最後の書込を採用する。貸出詳細のタイトルは現在の蔵書名を表示する（貸出時点の書誌snapshotは扱わない）。

## Error Handling

入力400、未選択401、権限403、他人/不存在404、競合409、body413、頻度429、内部500。貸出エラーはrollback、返却再送は成功。異常終了でSQLiteが不整合にならない。

履歴のある蔵書の削除は専用ErrBookReferenced→409。削除は同じimmediate Tx内でNOT EXISTS(loans)条件とFKを使って保護し、不存在404と区別。確認checkboxの未指定は400。後述の不変条件を最優先し、連鎖削除や貸出の取消機能は追加しない。

## Security

cookieはHttpOnly/SameSite=Strict、CSRF tokenはsessionに保持。Host allowlistとCrossOriginProtectionを追加。所有者はSQL WHEREに含める。利用者switchはローカル合成fixtureで、本番認証ではない。フォーム本文8KiB、一覧100件、エラー詳細はUIに出さない。並行session数とrate履歴を有界化。

蔵書は全員に公開する共有教材データ。A/BはCanManageBooks=true、見学者/未選択はfalse。権限はfixture切替でserverが付与し、libraryが全CRUD書込で検査する。readは公開、貸出のmember_id所有者条件は従来どおり。HTMLのmaxlengthは補助で、libraryがUnicode文字数・制御文字を検査。POSTは既存のCSRF/Origin/body/rate境界を通る。

## Invariants and Impact

1冊1有効貸出、他人の貸出にアクセス不可、返却日時は不変。変更範囲は01と共通起動管理/文書に限定。他アプリ・Terraform・AWSを起動しない。

今回の変更は01のweb/library/store、試験、教材文書のみ。貸出履歴を保持し、履歴がない本だけを削除。貸出と削除の並行実行でも「蔵書削除成功＋貸出成功」を同時成立させない。新しい依存・サービス・migrationは導入しない。判断は[ADR 0002](../adr/0002-book-crud.md)。

## Testing Strategy

実SQLiteで貸出/返却/並行要求/永続化、HTTP入口から他者アクセス/CSRF/入力上限/内部障害を検証。native起動・停止・削除と保存復元をsmokeで確認。Dockerはdaemonが使える場合に同じartifactを確認。ホストbrowser自動化はしない。

CRUDも実DB/HTTPから正常系・入力境界・権限・CSRF・不存在・貸出履歴削除拒否をTDDで追加。独立したDB接続間の貸出/削除競合を検査し、実HTTP smokeで一時的な蔵書の登録→参照→編集→削除を確認。既存の利用データはresetしない。
