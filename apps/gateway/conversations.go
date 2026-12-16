package main

import (
	"context"
	"net/http"
	"time"
)

type ConversationSummary struct {
	ID            string    `json:"id"`
	AssistantID   string    `json:"assistant_id"`
	AssistantName string    `json:"assistant_name"`
	CreatedAt     time.Time `json:"created_at"`
}

func (s *server) listConversations(w http.ResponseWriter, r *http.Request) {
	page, ok := parseHistoryPage(r.URL.Query(), 50)
	if !ok {
		problem(w, 422, "invalid_conversation_filter")
		return
	}
	conversations, e := s.store.Conversations(r.Context(), page)
	if e != nil {
		storeError(w, e)
		return
	}
	respond(w, 200, conversations)
}

func (s *PostgresStore) Conversations(ctx context.Context, page historyPage) ([]ConversationSummary, error) {
	principal := currentPrincipal(ctx)
	rows, e := s.pool.Query(ctx, `SELECT c.id::text,c.assistant_id::text,a.name,c.created_at
		FROM conversations c JOIN assistants a ON a.id=c.assistant_id
		WHERE (c.owner_id=$1 OR $2) AND ($3::timestamptz IS NULL OR c.created_at < $3 OR
		      (c.created_at=$3 AND c.id > NULLIF($4,'')::uuid))
		ORDER BY c.created_at DESC,c.id LIMIT $5`, principal.ID, principal.isAdmin(), page.BeforeTime, page.BeforeID, page.Limit)
	if e != nil {
		return nil, e
	}
	defer rows.Close()
	conversations := []ConversationSummary{}
	for rows.Next() {
		var conversation ConversationSummary
		if e := rows.Scan(&conversation.ID, &conversation.AssistantID, &conversation.AssistantName, &conversation.CreatedAt); e != nil {
			return nil, e
		}
		conversations = append(conversations, conversation)
	}
	return conversations, rows.Err()
}
