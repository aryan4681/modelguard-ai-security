package main

import (
	"encoding/base64"
	"encoding/json"
	"testing"
)

func TestMarshalJobRoundTrip(t *testing.T) {
	content := []byte("\x80\x05fake-pickle-bytes")
	carrier := map[string]string{"traceparent": "00-abc-def-01"}
	payload, err := marshalJob("abc-123", "model.pkl", content, carrier)
	if err != nil {
		t.Fatalf("marshalJob: %v", err)
	}

	var job ScanJob
	if err := json.Unmarshal(payload, &job); err != nil {
		t.Fatalf("unmarshal: %v", err)
	}
	if job.ID != "abc-123" || job.Filename != "model.pkl" {
		t.Fatalf("unexpected job metadata: %+v", job)
	}
	if job.Carrier["traceparent"] != "00-abc-def-01" {
		t.Fatalf("trace carrier not propagated: %+v", job.Carrier)
	}

	decoded, err := base64.StdEncoding.DecodeString(job.ContentB64)
	if err != nil {
		t.Fatalf("decode content: %v", err)
	}
	if string(decoded) != string(content) {
		t.Fatalf("content round-trip mismatch: got %q want %q", decoded, content)
	}
}
