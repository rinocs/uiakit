package main

import (
	"context"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"
)

type agentRunListOptions struct {
	ConversationID string
	BeforeTime     *time.Time
	BeforeID       string
	Limit          int
}

func parseAgentRunList(r *http.Request) (agentRunListOptions, bool) {
	query := r.URL.Query()
	page, ok := parseHistoryPage(query, 200)
	options := agentRunListOptions{ConversationID: query.Get("conversation_id"), BeforeTime: page.BeforeTime, BeforeID: page.BeforeID, Limit: page.Limit}
	if options.ConversationID != "" && !validID(options.ConversationID) {
		return options, false
	}
	return options, ok
}

type historyPage struct {
	BeforeTime *time.Time
	BeforeID   string
	Limit      int
}

func parseHistoryPage(query url.Values, defaultLimit int) (historyPage, bool) {
	options := historyPage{Limit: defaultLimit}
	if raw := query.Get("before"); raw != "" {
		timestamp, id, found := strings.Cut(raw, ",")
		createdAt, err := time.Parse(time.RFC3339Nano, timestamp)
		if !found || err != nil || !validID(id) {
			return options, false
		}
		options.BeforeTime, options.BeforeID = &createdAt, id
	}
	if raw := query.Get("limit"); raw != "" {
		limit, err := strconv.Atoi(raw)
		if err != nil || limit < 1 || limit > 200 {
			return options, false
		}
		options.Limit = limit
	}
	return options, true
}

func (s *server) agentRunRoutes(r chi.Router) {
	r.With(requireScope("agent-runs:read")).Get("/v1/agent-runs", func(w http.ResponseWriter, r *http.Request) {
		options, ok := parseAgentRunList(r)
		if !ok {
			problem(w, 422, "invalid_run_filter")
			return
		}
		runs, e := s.store.AgentRuns(r.Context(), options)
		if e != nil {
			storeError(w, e)
			return
		}
		respond(w, 200, runs)
	})
	r.With(requireScope("agent-runs:read")).Get("/v1/agent-runs/{id}", func(w http.ResponseWriter, r *http.Request) {
		id := chi.URLParam(r, "id")
		if !validID(id) {
			problem(w, 422, "invalid_id")
			return
		}
		run, e := s.store.AgentRun(r.Context(), id)
		if e != nil {
			storeError(w, e)
			return
		}
		respond(w, 200, run)
	})
	r.With(requireScope("agent-runs:write")).Post("/v1/agent-runs/{id}/cancel", func(w http.ResponseWriter, r *http.Request) {
		id := chi.URLParam(r, "id")
		if !validID(id) {
			problem(w, 422, "invalid_id")
			return
		}
		run, e := s.store.CancelAgentRun(r.Context(), id)
		if e != nil {
			storeError(w, e)
			return
		}
		if entry := s.activeRun(id); entry != nil {
			entry.cancelled.Store(true)
		}
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		cancelled := s.cancelRuntimeRun(ctx, id)
		cancel()
		if !cancelled {
			s.cancelActiveRun(id)
		}
		respond(w, 200, run)
	})
}

func (s *server) cancelRuntimeRun(ctx context.Context, id string) bool {
	req, e := http.NewRequestWithContext(ctx, "POST", s.config.RuntimeURL+"/internal/v1/runs/"+id+"/cancel", nil)
	if e != nil {
		return false
	}
	req.Header.Set("Authorization", "Bearer "+s.config.InternalKey)
	response, e := s.client.Do(req)
	if e != nil {
		return false
	}
	defer response.Body.Close()
	io.Copy(io.Discard, io.LimitReader(response.Body, 4096))
	return response.StatusCode == 204
}
