package main

import (
	"encoding/json"
	"io"
	"net/http"
	"strconv"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
)

const maxUploadBytes = 100 << 20 // 100 MiB

type API struct {
	Store *Store
	Queue *Queue
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func writeErr(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]string{"error": msg})
}

func (a *API) Health(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// CreateScan accepts a multipart upload (form field "model"), records a pending
// scan, and enqueues the bytes for the scanner worker.
func (a *API) CreateScan(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, maxUploadBytes)
	if err := r.ParseMultipartForm(maxUploadBytes); err != nil {
		writeErr(w, http.StatusBadRequest, "could not parse upload: "+err.Error())
		return
	}
	file, header, err := r.FormFile("model")
	if err != nil {
		writeErr(w, http.StatusBadRequest, "missing form field 'model'")
		return
	}
	defer file.Close()

	content, err := io.ReadAll(file)
	if err != nil {
		writeErr(w, http.StatusInternalServerError, "read upload: "+err.Error())
		return
	}
	if len(content) == 0 {
		writeErr(w, http.StatusBadRequest, "uploaded file is empty")
		return
	}

	ctx, span := spanForUpload(r.Context(), header.Filename, len(content))
	defer span.End()

	id := uuid.NewString()
	scan, err := a.Store.CreatePending(ctx, id, header.Filename, int64(len(content)))
	if err != nil {
		uploadsTotal.WithLabelValues("error").Inc()
		writeErr(w, http.StatusInternalServerError, "persist scan: "+err.Error())
		return
	}
	if err := a.Queue.Enqueue(ctx, id, header.Filename, content, injectTrace(ctx)); err != nil {
		uploadsTotal.WithLabelValues("error").Inc()
		writeErr(w, http.StatusInternalServerError, "enqueue scan: "+err.Error())
		return
	}

	uploadsTotal.WithLabelValues("accepted").Inc()
	writeJSON(w, http.StatusAccepted, scan)
}

func (a *API) ListScans(w http.ResponseWriter, r *http.Request) {
	limit := 100
	if q := r.URL.Query().Get("limit"); q != "" {
		if n, err := strconv.Atoi(q); err == nil && n > 0 && n <= 500 {
			limit = n
		}
	}
	scans, err := a.Store.List(r.Context(), limit)
	if err != nil {
		writeErr(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, scans)
}

func (a *API) GetScan(w http.ResponseWriter, r *http.Request) {
	id := chi.URLParam(r, "id")
	scan, err := a.Store.Get(r.Context(), id)
	if err != nil {
		writeErr(w, http.StatusNotFound, "scan not found")
		return
	}
	writeJSON(w, http.StatusOK, scan)
}
