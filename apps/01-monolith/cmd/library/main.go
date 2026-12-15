package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	// 実行イメージが FROM scratch でタイムゾーンのファイルを持たないための対策と考えられる。
	// ただし現在のコードは time.FixedZone しか使わず、この import が必要な処理は見当たらない。導入理由は未確認。
	_ "time/tzdata"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
	"architecture-practice/01-monolith/internal/web"
)

/*
このファイルは図書館アプリの起動と運用コマンドを提供する、アプリ全体の入口（composition root）。

依存を組み立てる唯一の場所で、store（SQLite の永続化）→ library（業務ルール）→ web（HTTP）の順に
部品を作って渡す。下の層は上の層を知らない。

-mode で処理を切り替える:
  - serve: HTTP サーバーを起動する。Docker の ENTRYPOINT から呼ばれる。
  - health: 稼働中のサーバーの /healthz を呼び、アプリと SQLite の応答を確かめる。compose.yaml の healthcheck から呼ばれる。
  - inspect・backup・restore: 学習者がローカルで状態を確認・保存・復元するためのコマンド。

外部への副作用: DATA_DIR の SQLite ファイルの読み書き、HTTP の待ち受け、標準出力への JSON ログ（収集は Docker に任せる）。
*/

// main は JSON 形式のログを設定し、起動に失敗した場合は記録して異常終了する。
func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("library stopped", "error", err)
		os.Exit(1)
	}
}

// envOr は環境変数に値があれば返し、未設定または空の場合は既定値を返す。
func envOr(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}

// run は指定されたモードに応じて、図書館アプリの処理を開始する。
//
// health は HTTP 経由で DB の応答を確認するため、通常の DB 接続を開かずに実行する。
// restore は snapshot で DB ファイルを置き換えるため、DB を開く前に実行する。
// それ以外のモードは DB を開き、処理後に Close する。処理と Close の両方が失敗した場合は、
// どちらのエラーも呼び出し元へ返す。
func run() (runErr error) {
	// 優先順位は「引数 > 環境変数 > ここの既定値」。Dockerfile は HTTP_BIND=0.0.0.0:8080 を設定し、
	// compose.yaml がホストの 127.0.0.1:18001 だけに公開する。ホストで直接動かすときも既定は 127.0.0.1 で、
	// 同じマシンからしか接続できない。
	mode := flag.String("mode", "serve", "serve, health, inspect, backup or restore")
	listen := flag.String("listen", envOr("HTTP_BIND", "127.0.0.1:18001"), "HTTP bind address")
	dataDir := flag.String("data", envOr("DATA_DIR", ".data"), "directory owned by this app")
	flag.Parse()
	// Ctrl+C と docker stop の SIGTERM で即座に終了せず、serve が処理中のリクエストを終えてから止まれるようにする。
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if *mode == "health" {
		return health(ctx, *listen)
	}
	databasePath := filepath.Join(*dataDir, "library.db")
	snapshotPath := filepath.Join(*dataDir, "backup.sqlite")
	if *mode == "restore" {
		return store.RestoreSnapshot(ctx, databasePath, snapshotPath)
	}
	database, err := store.Open(ctx, databasePath)
	if err != nil {
		return err
	}
	defer func() { runErr = errors.Join(runErr, database.Close()) }()
	switch *mode {
	case "inspect":
		books, active, err := database.Counts(ctx)
		if err != nil {
			return err
		}
		return json.NewEncoder(os.Stdout).Encode(struct {
			Books       int `json:"books"`
			ActiveLoans int `json:"active_loans"`
		}{books, active})
	case "backup":
		return database.Backup(ctx, snapshotPath)
	case "serve":
		return serve(ctx, *listen, database)
	default:
		return fmt.Errorf("unknown mode %q", *mode)
	}
}

// health は HTTP サーバーの healthz を通じて、アプリと SQLite の応答を確認する。
//
// healthz は SQLite の Ping に成功した場合だけ 204 を返す。
// 正常時は nil、接続できない場合や 204 以外の応答ではエラーを返す。
func health(ctx context.Context, listen string) error {
	// listen が 0.0.0.0:8080（待ち受け用のアドレス）でも接続先には使えないので、ポートだけを取り出して
	// 同じコンテナの 127.0.0.1 へ接続する。
	_, port, err := net.SplitHostPort(listen)
	if err != nil {
		return err
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, "http://127.0.0.1:"+port+"/healthz", nil)
	if err != nil {
		return err
	}
	// サーバーが応答しないとき healthcheck のプロセスが止まり続けないよう、全体に制限時間を付ける。
	// 3 秒は暫定値（根拠となる計測は未記録）。
	client := http.Client{Timeout: 3 * time.Second}
	response, err := client.Do(request)
	if err != nil {
		return err
	}
	defer func() { _ = response.Body.Close() }()
	if response.StatusCode != http.StatusNoContent {
		return fmt.Errorf("health status %d", response.StatusCode)
	}
	return nil
}

// serve は図書館の HTTP サーバーを起動し、停止信号を受けたら正常終了を試みる。
//
// Compose の停止猶予内に終了できるよう、Shutdown は 5 秒で打ち切る。
// 待ち受け処理の終了通知を Shutdown 処理より先に受け取っても送信側を待たせないよう、
// 結果を 1 件保持できるチャネルを使う。
func serve(ctx context.Context, listen string, database *store.Store) error {
	// web は業務の判断を library に任せ、database は /healthz の Ping にだけ直接使う。
	// 時間と大きさの制限は、遅い・大きいリクエストで接続を占有されるのを防ぐ（Slowloris 攻撃などへの対策）。
	// 値はローカルの教材として置いた暫定値で、計測に基づく根拠は未記録。
	server := http.Server{
		Addr:              listen,
		Handler:           web.New(library.New(database), database, web.Options{}),
		ReadHeaderTimeout: 3 * time.Second,
		ReadTimeout:       5 * time.Second,
		WriteTimeout:      10 * time.Second,
		IdleTimeout:       30 * time.Second,
		MaxHeaderBytes:    8192,
	}
	stopped := make(chan error, 1)
	go func() { stopped <- server.ListenAndServe() }()
	slog.Info("library listening", "address", listen)
	select {
	case err := <-stopped:
		return err
	case <-ctx.Done():
		// Graceful Shutdown（グレースフルシャットダウン）。期限の 5 秒は compose.yaml の stop_grace_period（8 秒。
		// 過ぎると Docker が強制終了する）より短くしてある。シグナルでキャンセル済みの ctx を使うと
		// 待たずに打ち切られるので、Background から期限を作る。
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		// 正常終了が期限内に終わらない場合は接続を閉じ、両方の失敗を残す。
		if err := server.Shutdown(shutdownCtx); err != nil {
			return errors.Join(err, server.Close())
		}
		// Shutdown で止めたときの ErrServerClosed は、意図した停止なのでエラーとして返さない。
		err := <-stopped
		if errors.Is(err, http.ErrServerClosed) {
			return nil
		}
		return err
	}
}
