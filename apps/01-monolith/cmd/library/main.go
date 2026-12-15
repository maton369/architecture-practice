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

// main は構造化ログを設定し、コマンドの失敗をプロセス終了コードへ反映する。
func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("library stopped", "error", err)
		os.Exit(1)
	}
}

// envOr は環境変数が空の場合に既定値を返し、起動設定の優先順位をまとめる。
func envOr(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}

// run はmodeに応じてHTTP起動、health確認、DB集計、snapshot操作を実行する。
// DBを開いた場合は、処理エラーとcloseエラーの両方を呼び出し元へ返す。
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

// health はlisten先と同じportのhealth endpointを短いtimeoutで確認する。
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

// serve はHTTP serverを起動し、context終了時は期限付きgraceful shutdownを行う。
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
