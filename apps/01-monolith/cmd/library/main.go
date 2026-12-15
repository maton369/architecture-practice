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
	_ "time/tzdata"

	"architecture-practice/01-monolith/internal/library"
	"architecture-practice/01-monolith/internal/store"
	"architecture-practice/01-monolith/internal/web"
)

/*
このファイルは図書館アプリの起動と運用コマンドを提供する。

serve は HTTP サーバーを起動し、health は稼働中のサーバーと DB を確認する。
inspect・backup・restore は、学習者がローカルで状態を確認・保存・復元するためのコマンド。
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
	mode := flag.String("mode", "serve", "serve, health, inspect, backup or restore")
	listen := flag.String("listen", envOr("HTTP_BIND", "127.0.0.1:18001"), "HTTP bind address")
	dataDir := flag.String("data", envOr("DATA_DIR", ".data"), "directory owned by this app")
	flag.Parse()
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
	_, port, err := net.SplitHostPort(listen)
	if err != nil {
		return err
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, "http://127.0.0.1:"+port+"/healthz", nil)
	if err != nil {
		return err
	}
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
	server := http.Server{Addr: listen, Handler: web.New(library.New(database), database, web.Options{}),
		ReadHeaderTimeout: 3 * time.Second, ReadTimeout: 5 * time.Second, WriteTimeout: 10 * time.Second, IdleTimeout: 30 * time.Second, MaxHeaderBytes: 8192}
	stopped := make(chan error, 1)
	go func() { stopped <- server.ListenAndServe() }()
	slog.Info("library listening", "address", listen)
	select {
	case err := <-stopped:
		return err
	case <-ctx.Done():
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		// 正常終了が期限内に終わらない場合は接続を閉じ、両方の失敗を残す。
		if err := server.Shutdown(shutdownCtx); err != nil {
			return errors.Join(err, server.Close())
		}
		err := <-stopped
		if errors.Is(err, http.ErrServerClosed) {
			return nil
		}
		return err
	}
}
