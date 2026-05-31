package main

import (
	"context"
	"encoding/json"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

// Scan is one model-scan record as stored and returned by the API.
type Scan struct {
	ID          string          `json:"id"`
	Filename    string          `json:"filename"`
	SizeBytes   int64           `json:"size_bytes"`
	Status      string          `json:"status"`            // "pending" | "done"
	Verdict     *string         `json:"verdict,omitempty"` // "clean" | "malicious" | "error"
	Findings    json.RawMessage `json:"findings,omitempty"`
	OpcodeCount *int            `json:"opcode_count,omitempty"`
	ScanMS      *int            `json:"scan_ms,omitempty"`
	CreatedAt   time.Time       `json:"created_at"`
	ScannedAt   *time.Time      `json:"scanned_at,omitempty"`
}

type Store struct {
	pool *pgxpool.Pool
}

func NewStore(ctx context.Context, url string) (*Store, error) {
	pool, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	// verify connectivity early
	if err := pool.Ping(ctx); err != nil {
		return nil, err
	}
	return &Store{pool: pool}, nil
}

func (s *Store) Close() { s.pool.Close() }

func (s *Store) InitSchema(ctx context.Context) error {
	_, err := s.pool.Exec(ctx, `
		CREATE TABLE IF NOT EXISTS scans (
			id           UUID PRIMARY KEY,
			filename     TEXT NOT NULL,
			size_bytes   BIGINT NOT NULL,
			status       TEXT NOT NULL DEFAULT 'pending',
			verdict      TEXT,
			findings     JSONB,
			opcode_count INT,
			scan_ms      INT,
			created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
			scanned_at   TIMESTAMPTZ
		);
		CREATE INDEX IF NOT EXISTS scans_created_at_idx ON scans (created_at DESC);
	`)
	return err
}

// CreatePending inserts a new scan row in the pending state and returns it.
func (s *Store) CreatePending(ctx context.Context, id, filename string, size int64) (*Scan, error) {
	row := s.pool.QueryRow(ctx, `
		INSERT INTO scans (id, filename, size_bytes, status)
		VALUES ($1, $2, $3, 'pending')
		RETURNING created_at`, id, filename, size)
	var createdAt time.Time
	if err := row.Scan(&createdAt); err != nil {
		return nil, err
	}
	return &Scan{ID: id, Filename: filename, SizeBytes: size, Status: "pending", CreatedAt: createdAt}, nil
}

func scanColumns() string {
	return `id, filename, size_bytes, status, verdict, findings,
	        opcode_count, scan_ms, created_at, scanned_at`
}

func scanRow(row interface {
	Scan(dest ...any) error
}) (*Scan, error) {
	var sc Scan
	if err := row.Scan(&sc.ID, &sc.Filename, &sc.SizeBytes, &sc.Status, &sc.Verdict,
		&sc.Findings, &sc.OpcodeCount, &sc.ScanMS, &sc.CreatedAt, &sc.ScannedAt); err != nil {
		return nil, err
	}
	return &sc, nil
}

func (s *Store) Get(ctx context.Context, id string) (*Scan, error) {
	row := s.pool.QueryRow(ctx, `SELECT `+scanColumns()+` FROM scans WHERE id = $1`, id)
	return scanRow(row)
}

func (s *Store) List(ctx context.Context, limit int) ([]*Scan, error) {
	rows, err := s.pool.Query(ctx, `SELECT `+scanColumns()+`
		FROM scans ORDER BY created_at DESC LIMIT $1`, limit)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	out := make([]*Scan, 0, limit)
	for rows.Next() {
		sc, err := scanRow(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, sc)
	}
	return out, rows.Err()
}
