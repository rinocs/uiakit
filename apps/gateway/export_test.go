package main

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"testing"
)

func TestPostgresCitedPassageAboveExportLimit(t *testing.T) {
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
	kb, err := store.CreateKnowledgeBase(ctx, "Citation fixture", "", defaultKnowledgeBaseConfig(), nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if _, err := store.pool.Exec(ctx, "DELETE FROM documents WHERE knowledge_base_id=$1", kb.ID); err != nil {
			t.Error(err)
		}
		if _, err := store.pool.Exec(ctx, "DELETE FROM knowledge_bases WHERE id=$1", kb.ID); err != nil {
			t.Error(err)
		}
	})
	document, created, err := store.CreateDocument(ctx, Document{
		KnowledgeBaseID: kb.ID, Filename: "citation.txt", MIMEType: "text/plain",
		SizeBytes: 1, SHA256: strings.Repeat("a", 64), BlobKey: newID(),
	})
	if err != nil || !created {
		t.Fatalf("create document: %v", err)
	}
	if _, err := store.pool.Exec(ctx, `INSERT INTO document_chunks
		(chunk_id,document_id,document_hash,chunk_index,page,start_offset,end_offset,text,chunk_size,overlap)
		SELECT lpad(n::text,64,'0'),$1,$2,n-1,1,n-1,n,'x',100,0
		FROM generate_series(1,$3::integer) AS n`, document.ID, document.SHA256, maxExportChunks+1); err != nil {
		t.Fatal(err)
	}
	if _, err := store.KnowledgeBaseExport(ctx, kb.ID); !errors.Is(err, ErrExportTooLarge) {
		t.Fatalf("export: %v", err)
	}
	page, err := store.DocumentChunks(ctx, document.ID, "", 1, maxExportChunks)
	if err != nil || len(page) != 1 || page[0].Start != maxExportChunks {
		t.Fatalf("last page: %+v, %v", page, err)
	}
	chunkID := page[0].ChunkID
	chunks, err := store.DocumentChunks(ctx, document.ID, chunkID, 1, 0)
	if err != nil || len(chunks) != 1 || chunks[0] != page[0] {
		t.Fatalf("citation: %+v, %v", chunks, err)
	}
	outsider := context.WithValue(context.Background(), principalKey{}, Principal{ID: "other-reader", Role: "reader"})
	if _, err := store.DocumentChunks(outsider, document.ID, chunkID, 1, 0); !errors.Is(err, ErrNotFound) {
		t.Fatalf("other principal: %v", err)
	}
}

func TestKnowledgeBaseEmbeddingVersionAndExport(t *testing.T) {
	store, s, _ := documentSetup(t)
	w := kbRequest(s, "POST", "/v1/knowledge-bases",
		`{"name":"Indexed","embedding":{"provider":"ollama","model":"nomic-embed-text","version":"v1","dimension":3}}`,
		"key-a", "")
	if w.Code != 201 {
		t.Fatalf("create: %d %s", w.Code, w.Body)
	}
	kb := decodeKB(t, w)
	w = uploadRequest(s, kb.ID, "notes.txt", "text/plain", []byte("hello world"), "key-a")
	if w.Code != 201 {
		t.Fatalf("upload: %d %s", w.Code, w.Body)
	}
	doc := decodeDocument(t, w)
	store.chunks[doc.ID] = []chunkFixture{{id: strings.Repeat("a", 64), text: "hello", page: 1,
		start: 0, end: 5, chunkSize: 1000, overlap: 200}}
	w = kbRequest(s, "GET", "/v1/knowledge-bases/"+kb.ID+"/export", "", "key-a", "")
	if w.Code != 200 {
		t.Fatalf("export: %d %s", w.Code, w.Body)
	}
	var export KnowledgeBaseExport
	if e := json.Unmarshal(w.Body.Bytes(), &export); e != nil {
		t.Fatal(e)
	}
	if export.KnowledgeBase.ID != kb.ID || len(export.Versions) != 1 ||
		export.Versions[0].Embedding == nil || export.Versions[0].CollectionName == "" ||
		len(export.Documents) != 1 || len(export.Chunks) != 1 || export.Chunks[0].Text != "hello" {
		t.Fatalf("bad export: %s", w.Body)
	}
	if strings.Contains(w.Body.String(), `"blob_key"`) {
		t.Fatalf("export leaked blob key: %s", w.Body)
	}
	if w = kbRequest(s, "GET", "/v1/knowledge-bases/"+kb.ID+"/export", "", "key-b", ""); w.Code != 404 {
		t.Fatalf("foreign export: %d", w.Code)
	}
	w = kbRequest(s, "POST", "/v1/knowledge-bases/"+kb.ID+"/versions",
		`{"config":{"chunk_size":500,"chunk_overlap":50},"embedding":{"provider":"ollama","model":"nomic-embed-text","version":"v2","dimension":3}}`,
		"key-a", `"1"`)
	if w.Code != 201 || !strings.Contains(w.Body.String(), `"state":"reindexing"`) ||
		!strings.Contains(w.Body.String(), `"collection_name"`) {
		t.Fatalf("version: %d %s", w.Code, w.Body)
	}
	w = kbRequest(s, "POST", "/v1/knowledge-bases",
		`{"name":"Copy","embedding":{"provider":"ollama","model":"nomic-embed-text","version":"v1","dimension":3}}`,
		"key-a", "")
	copyKB := decodeKB(t, w)
	w = kbRequest(s, "POST", "/v1/knowledge-bases/"+copyKB.ID+"/versions",
		`{"config":{"chunk_size":600,"chunk_overlap":60}}`, "key-a", `"1"`)
	if w.Code != 201 || !strings.Contains(w.Body.String(), `"version":"v1"`) {
		t.Fatalf("embedding copy: %d %s", w.Code, w.Body)
	}
	if w = kbRequest(s, "POST", "/v1/knowledge-bases", `{"name":"Bad","embedding":{"provider":"ollama","model":"x","version":"v","dimension":0}}`, "key-a", ""); w.Code != 422 {
		t.Fatalf("invalid embedding: %d %s", w.Code, w.Body)
	}
}
