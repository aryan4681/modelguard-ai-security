// Command gateway is the ModelGuard API server. It accepts model uploads,
// records them in Postgres, and enqueues scan jobs onto Redis for the Python
// scanner worker to process. It also serves scan results back to the UI.
package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/chi/v5/middleware"
	"github.com/go-chi/cors"
)

func getenv(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

func main() {
	ctx := context.Background()

	dbURL := getenv("DATABASE_URL", "postgresql://modelguard:modelguard@localhost:5432/modelguard")
	redisAddr := getenv("REDIS_ADDR", "localhost:6379")
	queueKey := getenv("QUEUE_KEY", "scan_jobs")
	addr := getenv("LISTEN_ADDR", ":8080")

	store, err := NewStore(ctx, dbURL)
	if err != nil {
		log.Fatalf("connect postgres: %v", err)
	}
	defer store.Close()
	if err := store.InitSchema(ctx); err != nil {
		log.Fatalf("init schema: %v", err)
	}

	queue := NewQueue(redisAddr, queueKey)
	defer queue.Close()

	shutdownTracing, err := initTracing(ctx, getenv("OTEL_EXPORTER_OTLP_ENDPOINT", ""))
	if err != nil {
		log.Printf("[gateway] tracing disabled: %v", err)
	}
	defer func() { _ = shutdownTracing(ctx) }()

	api := &API{Store: store, Queue: queue}

	r := chi.NewRouter()
	r.Use(middleware.RequestID)
	r.Use(middleware.RealIP)
	r.Use(middleware.Logger)
	r.Use(middleware.Recoverer)
	r.Use(middleware.Timeout(30 * time.Second))
	r.Use(cors.Handler(cors.Options{
		AllowedOrigins: []string{"*"},
		AllowedMethods: []string{"GET", "POST", "OPTIONS"},
		AllowedHeaders: []string{"Accept", "Content-Type"},
	}))

	r.Get("/healthz", api.Health)
	r.Handle("/metrics", metricsHandler())
	r.Route("/scans", func(r chi.Router) {
		r.Post("/", metricsMiddleware("create_scan", api.CreateScan))
		r.Get("/", metricsMiddleware("list_scans", api.ListScans))
		r.Get("/{id}", metricsMiddleware("get_scan", api.GetScan))
	})

	srv := &http.Server{
		Addr:              addr,
		Handler:           r,
		ReadHeaderTimeout: 5 * time.Second,
	}

	go func() {
		log.Printf("[gateway] listening on %s", addr)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("server: %v", err)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	log.Println("[gateway] shutting down")
	shutdownCtx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdownCtx)
}
