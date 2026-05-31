package main

import (
	"context"
	"encoding/base64"
	"encoding/json"

	"github.com/redis/go-redis/v9"
)

// Queue pushes scan jobs onto a Redis list that the Python scanner consumes.
type Queue struct {
	rdb *redis.Client
	key string
}

// ScanJob is the payload the scanner worker expects. Carrier propagates the
// OpenTelemetry trace context so the scanner span joins the gateway's trace.
type ScanJob struct {
	ID         string            `json:"id"`
	Filename   string            `json:"filename"`
	ContentB64 string            `json:"content_b64"`
	Carrier    map[string]string `json:"carrier,omitempty"`
}

func NewQueue(addr, key string) *Queue {
	return &Queue{
		rdb: redis.NewClient(&redis.Options{Addr: addr}),
		key: key,
	}
}

func (q *Queue) Close() { _ = q.rdb.Close() }

// marshalJob builds the JSON payload the scanner worker expects. Pure function
// so it can be unit-tested without a Redis connection.
func marshalJob(id, filename string, content []byte, carrier map[string]string) ([]byte, error) {
	job := ScanJob{
		ID:         id,
		Filename:   filename,
		ContentB64: base64.StdEncoding.EncodeToString(content),
		Carrier:    carrier,
	}
	return json.Marshal(job)
}

// Enqueue serializes the job and RPUSHes it so the worker's BLPOP picks it up FIFO.
func (q *Queue) Enqueue(ctx context.Context, id, filename string, content []byte, carrier map[string]string) error {
	payload, err := marshalJob(id, filename, content, carrier)
	if err != nil {
		return err
	}
	return q.rdb.RPush(ctx, q.key, payload).Err()
}
