package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestUserAccountsAndCredentials(t *testing.T) {
	databaseURL := os.Getenv("UAI_TEST_DATABASE_URL")
	if databaseURL == "" {
		t.Skip("UAI_TEST_DATABASE_URL is not set")
	}
	ctx := context.Background()
	store, err := OpenStore(ctx, databaseURL)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(store.pool.Close)

	adminKey := "test-bootstrap-key"
	sum := sha256.Sum256([]byte(adminKey))
	server := NewServer(store, Config{APIKeyHash: hex.EncodeToString(sum[:])})
	call := func(method, path, key string, input any, status int) *httptest.ResponseRecorder {
		t.Helper()
		data, err := json.Marshal(input)
		if err != nil {
			t.Fatal(err)
		}
		req := httptest.NewRequest(method, path, bytes.NewReader(data))
		req.Header.Set("Content-Type", "application/json")
		if key != "" {
			req.Header.Set("Authorization", "Bearer "+key)
		}
		out := httptest.NewRecorder()
		server.ServeHTTP(out, req)
		if out.Code != status {
			t.Fatalf("%s %s: got %d, want %d, body %s", method, path, out.Code, status, out.Body)
		}
		return out
	}
	decodeResponse := func(out *httptest.ResponseRecorder, value any) {
		t.Helper()
		if err := json.NewDecoder(out.Body).Decode(value); err != nil {
			t.Fatal(err)
		}
	}
	password := "first fixture password"
	email := newID() + "@example.test"
	create := map[string]string{
		"email": strings.ToUpper(email), "display_name": "Test Operator",
		"role": "operator", "password": password,
	}
	out := call("POST", "/v1/users", adminKey, create, 201)
	if strings.Contains(out.Body.String(), "password") {
		t.Fatal("account creation exposed password data")
	}
	var user UserAccount
	decodeResponse(out, &user)
	if user.Email != email || !user.Active || !validID(user.ID) {
		t.Fatalf("unexpected user: %+v", user)
	}
	call("POST", "/v1/users", adminKey, create, 409)
	userPath := "/v1/users/" + user.ID

	login := func(email, password string, status int) string {
		t.Helper()
		result := call("POST", "/v1/auth/login", "", map[string]string{"email": email, "password": password}, status)
		if status != 200 {
			return result.Body.String()
		}
		if result.Header().Get("Cache-Control") != "no-store" {
			t.Fatal("login response should not be cached")
		}
		var session struct{ Token string }
		decodeResponse(result, &session)
		if !strings.HasPrefix(session.Token, userSessionPrefix) {
			t.Fatal("missing session token")
		}
		return session.Token
	}
	if login("absent-"+email, password, 401) != login(email, "wrong fixture password", 401) {
		t.Fatal("unknown users and incorrect passwords must receive the same error")
	}
	token := login(email, password, 200)
	call("GET", "/v1/me", token, nil, 200)
	call("GET", "/v1/users", token, nil, 403)
	call("PATCH", userPath, token, map[string]string{"role": "admin"}, 403)
	call("POST", "/v1/auth/logout", adminKey, nil, 403)
	call("POST", "/v1/auth/logout", token, nil, 204)
	call("GET", "/v1/me", token, nil, 401)

	call("POST", "/v1/credentials", adminKey, map[string]any{
		"principal_id": user.ID, "role": "admin", "scopes": []string{"credentials:write"},
	}, 403)
	var credential struct {
		APIKey string `json:"api_key"`
	}
	decodeResponse(call("POST", "/v1/credentials", adminKey, map[string]any{
		"principal_id": user.ID, "role": "reader", "scopes": []string{"assistants:read"},
	}, 201), &credential)
	call("GET", "/v1/me", credential.APIKey, nil, 200)

	token = login(email, password, 200)
	hash := sha256.Sum256([]byte(token))
	if _, err := store.pool.Exec(ctx, "UPDATE api_credentials SET expires_at=now() WHERE key_digest=$1", hex.EncodeToString(hash[:])); err != nil {
		t.Fatal(err)
	}
	call("GET", "/v1/me", token, nil, 401)
	token = login(email, password, 200)
	var visible []Credential
	decodeResponse(call("GET", "/v1/credentials", adminKey, nil, 200), &visible)
	for _, entry := range visible {
		if entry.PrincipalID == user.ID && entry.Role != "reader" {
			t.Fatal("session was listed as an integration credential")
		}
	}
	newPassword := "updated fixture password"
	call("PATCH", userPath, adminKey, map[string]string{"password": newPassword}, 200)
	call("GET", "/v1/me", token, nil, 401)
	login(email, password, 401)
	token = login(email, newPassword, 200)

	assistant := defaultAssistant()
	assistant.Name = "Private test assistant"
	assistant.Model = "account-test-model"
	own, err := store.CreateAssistant(context.WithValue(ctx, principalKey{}, Principal{ID: user.ID}), assistant)
	if err != nil {
		t.Fatal(err)
	}
	foreign, err := store.CreateAssistant(context.WithValue(ctx, principalKey{}, Principal{ID: bootstrapPrincipal}), assistant)
	if err != nil {
		t.Fatal(err)
	}
	call("GET", "/v1/assistants/"+own.ID, token, nil, 200)
	call("GET", "/v1/assistants/"+foreign.ID, token, nil, 404)
	call("POST", "/v1/conversations", token, map[string]string{"assistant_id": own.ID}, 201)

	call("PATCH", userPath, adminKey, map[string]string{"role": "reader"}, 200)
	call("GET", "/v1/me", token, nil, 401)
	call("GET", "/v1/me", credential.APIKey, nil, 401)
	token = login(email, newPassword, 200)
	call("POST", "/v1/conversations", token, map[string]string{"assistant_id": own.ID}, 403)
	call("PATCH", userPath, adminKey, map[string]bool{"active": false}, 200)
	call("GET", "/v1/me", token, nil, 401)
	login(email, newPassword, 401)
	call("GET", "/v1/me", adminKey, nil, 200)
}
