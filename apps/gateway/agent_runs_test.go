package main

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/url"
	"os"
	"slices"
	"strings"
	"testing"
	"time"
)

type agentRunStore struct {
	*documentStore
	runs        map[string]AgentRun
	listOptions agentRunListOptions
}

func newAgentRunStore() *agentRunStore {
	return &agentRunStore{documentStore: newDocumentStore(), runs: map[string]AgentRun{}}
}

func (s *agentRunStore) AgentRuns(ctx context.Context, options agentRunListOptions) ([]AgentRun, error) {
	s.listOptions = options
	out := []AgentRun{}
	for _, run := range s.runs {
		if p := currentPrincipal(ctx); p.isAdmin() || p.ID == "user-a" {
			out = append(out, run)
		}
	}
	return out, nil
}

func (s *agentRunStore) AgentRun(_ context.Context, id string) (AgentRun, error) {
	run, ok := s.runs[id]
	if !ok {
		return AgentRun{}, ErrNotFound
	}
	return run, nil
}

func (s *agentRunStore) CancelAgentRun(_ context.Context, id string) (AgentRun, error) {
	run, ok := s.runs[id]
	if !ok {
		return AgentRun{}, ErrNotFound
	}
	if run.Status != "queued" && run.Status != "running" && run.Status != "waiting_approval" {
		return AgentRun{}, ErrConflict
	}
	now := time.Now().UTC()
	run.Status = "cancelled"
	run.UpdatedAt = now
	run.CancelRequestedAt = &now
	s.runs[id] = run
	return run, nil
}

func TestAgentRunListGetCancelAndConflict(t *testing.T) {
	store := newAgentRunStore()
	s := NewServer(store, Config{Model: "test", RuntimeURL: "http://runtime", InternalKey: "internal-secret"})
	s.client.Transport = roundTrip(func(r *http.Request) (*http.Response, error) {
		if r.URL.Path == "/internal/v1/runs/00000000-0000-4000-8000-000000000009/cancel" && r.Method == "POST" {
			return &http.Response{StatusCode: 204, Body: io.NopCloser(strings.NewReader(""))}, nil
		}
		return &http.Response{StatusCode: 500, Body: io.NopCloser(strings.NewReader(""))}, nil
	})
	run := AgentRun{ID: "00000000-0000-4000-8000-000000000009",
		ConversationID: "00000000-0000-4000-8000-000000000002", Status: "running",
		AssistantID: "00000000-0000-4000-8000-000000000001", AssistantVersion: 1,
		Model: "test", CreatedAt: time.Now().UTC(), UpdatedAt: time.Now().UTC()}
	store.runs[run.ID] = run
	if w := kbRequest(s, "GET", "/v1/agent-runs", "", "key-a", ""); w.Code != 200 || !strings.Contains(w.Body.String(), run.ID) {
		t.Fatalf("list: %d %s", w.Code, w.Body)
	}
	filter := url.Values{
		"conversation_id": {run.ConversationID},
		"before":          {run.CreatedAt.Format(time.RFC3339Nano) + "," + run.ID},
		"limit":           {"25"},
	}
	if w := kbRequest(s, "GET", "/v1/agent-runs?"+filter.Encode(), "", "key-a", ""); w.Code != 200 {
		t.Fatalf("filtered list: %d %s", w.Code, w.Body)
	}
	if options := store.listOptions; options.ConversationID != run.ConversationID ||
		options.BeforeID != run.ID || options.BeforeTime == nil || !options.BeforeTime.Equal(run.CreatedAt) || options.Limit != 25 {
		t.Fatalf("unexpected list options: %+v", options)
	}
	for _, invalid := range []string{"conversation_id=invalid", "limit=201", "limit=0", "before=bad"} {
		if w := kbRequest(s, "GET", "/v1/agent-runs?"+invalid, "", "key-a", ""); w.Code != 422 {
			t.Fatalf("invalid filter %q: %d %s", invalid, w.Code, w.Body)
		}
	}
	if w := kbRequest(s, "GET", "/v1/agent-runs/"+run.ID, "", "key-a", ""); w.Code != 200 {
		t.Fatalf("get: %d %s", w.Code, w.Body)
	}
	if w := kbRequest(s, "POST", "/v1/agent-runs/"+run.ID+"/cancel", "", "key-a", ""); w.Code != 200 ||
		!strings.Contains(w.Body.String(), `"status":"cancelled"`) {
		t.Fatalf("cancel: %d %s", w.Code, w.Body)
	}
	if w := kbRequest(s, "POST", "/v1/agent-runs/"+run.ID+"/cancel", "", "key-a", ""); w.Code != 409 {
		t.Fatalf("repeat: %d %s", w.Code, w.Body)
	}
}

func TestPostgresAgentRunPaginationAndMessageCitations(t *testing.T) {
	databaseURL := os.Getenv("UAI_TEST_DATABASE_URL")
	if databaseURL == "" {
		t.Skip("UAI_TEST_DATABASE_URL is not set")
	}
	ctx := context.WithValue(context.Background(), principalKey{}, Principal{ID: bootstrapPrincipal, Role: "operator"})
	store, err := OpenStore(ctx, databaseURL)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(store.pool.Close)

	fixture := defaultAssistant()
	fixture.Name, fixture.Model = "Run history fixture", "test"
	assistant, err := store.CreateAssistant(ctx, fixture)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if _, err := store.pool.Exec(ctx, "DELETE FROM conversations WHERE assistant_id=$1", assistant.ID); err != nil {
			t.Error(err)
		}
		if _, err := store.pool.Exec(ctx, "DELETE FROM assistants WHERE id=$1", assistant.ID); err != nil {
			t.Error(err)
		}
	})
	conversation, err := store.CreateConversation(ctx, assistant.ID)
	if err != nil {
		t.Fatal(err)
	}
	other, err := store.CreateConversation(ctx, assistant.ID)
	if err != nil {
		t.Fatal(err)
	}
	ids := []string{newID(), newID()}
	slices.Sort(ids)
	createdAt := time.Now().UTC().Truncate(time.Microsecond).Add(-time.Hour)
	for _, id := range ids {
		if _, err := store.pool.Exec(ctx, `INSERT INTO agent_runs
			(id,conversation_id,idempotency_key,content,status,assistant_id,assistant_version,assistant_config,created_at)
			VALUES ($1,$2,$3,'question','completed',$4,1,'{}',$5)`,
			id, conversation, id, assistant.ID, createdAt); err != nil {
			t.Fatal(err)
		}
	}
	if _, err := store.pool.Exec(ctx, `INSERT INTO agent_runs
		(id,conversation_id,idempotency_key,content,status,assistant_id,assistant_version,assistant_config,created_at)
		SELECT gen_random_uuid(),$1,serial::text,'question','completed',$2,1,'{}',now()
		FROM generate_series(1,201) AS serial`, other, assistant.ID); err != nil {
		t.Fatal(err)
	}
	options := agentRunListOptions{ConversationID: conversation, Limit: 1}
	first, err := store.AgentRuns(ctx, options)
	if err != nil || len(first) != 1 || first[0].ID != ids[0] {
		t.Fatalf("first page: %+v, %v", first, err)
	}
	options.BeforeTime, options.BeforeID = &first[0].CreatedAt, first[0].ID
	next, err := store.AgentRuns(ctx, options)
	if err != nil || len(next) != 1 || next[0].ID != ids[1] {
		t.Fatalf("second page: %+v, %v", next, err)
	}
	outsider := context.WithValue(context.Background(), principalKey{}, Principal{ID: "other-reader", Role: "reader"})
	if hidden, err := store.AgentRuns(outsider, options); err != nil || len(hidden) != 0 {
		t.Fatalf("other principal list: %+v, %v", hidden, err)
	}

	if _, err := store.pool.Exec(ctx, `UPDATE agent_runs SET events='[
			{"event_type":"response.completed","payload":{"text":"answer","citations":[{"citation_id":"C1"}]}}
		]'::jsonb WHERE id=$1`, ids[0]); err != nil {
		t.Fatal(err)
	}
	if _, err := store.pool.Exec(ctx, `INSERT INTO messages(conversation_id,run_id,role,content)
		VALUES ($1,$2,'user','question'),($1,$2,'assistant','answer'),($1,$3,'assistant','legacy answer')`,
		conversation, ids[0], ids[1]); err != nil {
		t.Fatal(err)
	}
	messages, err := store.Messages(ctx, conversation)
	if err != nil || len(messages) != 3 || len(messages[0].Citations) != 0 || len(messages[2].Citations) != 0 {
		t.Fatalf("history: %+v, %v", messages, err)
	}
	var citations []struct {
		ID string `json:"citation_id"`
	}
	if err := json.Unmarshal(messages[1].Citations, &citations); err != nil || len(citations) != 1 || citations[0].ID != "C1" {
		t.Fatalf("history citations: %s, %v", messages[1].Citations, err)
	}
}
