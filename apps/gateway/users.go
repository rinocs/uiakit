package main

import (
	"context"
	"crypto/pbkdf2"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"errors"
	"net"
	"net/http"
	"net/mail"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/go-chi/chi/v5"
)

const userSessionTTL = 8 * time.Hour
const userSessionPrefix = "uai_session_"
const passwordSaltSize = 16
const passwordHashSize = 48
const passwordIterations = 600000

type UserAccount struct {
	ID          string    `json:"id"`
	Email       string    `json:"email"`
	DisplayName string    `json:"display_name"`
	Role        string    `json:"role"`
	Active      bool      `json:"active"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`
}

type UserUpdate struct {
	DisplayName *string `json:"display_name"`
	Role        *string `json:"role"`
	Active      *bool   `json:"active"`
	Password    *string `json:"password"`
}

type UserStore interface {
	Users(context.Context) ([]UserAccount, error)
	CreateUser(context.Context, UserAccount, []byte) (UserAccount, error)
	UpdateUser(context.Context, string, UserUpdate, []byte) (UserAccount, error)
	UserForLogin(context.Context, string) (UserAccount, []byte, error)
	CreateUserSession(context.Context, UserAccount, []byte, string, time.Time) error
	DeleteUserSession(context.Context, Principal) error
}

func userRole(role string) bool {
	return role == "admin" || role == "operator" || role == "reader"
}

func userEmail(value string) (string, bool) {
	value = strings.ToLower(strings.TrimSpace(value))
	address, err := mail.ParseAddress(value)
	return value, err == nil && len(value) <= 254 && address.Address == value
}

func userName(value string) bool {
	return value != "" && len(value) <= 160 && !strings.ContainsRune(value, 0)
}

func validPassword(value string) bool {
	return len(value) <= 256 && utf8.RuneCountInString(value) >= 12
}

func passwordDigest(password string, salt []byte) []byte {
	value, _ := pbkdf2.Key(sha256.New, password, salt, passwordIterations, passwordHashSize-passwordSaltSize)
	return value
}

func hashPassword(password string) ([]byte, error) {
	salt := make([]byte, passwordSaltSize)
	if _, err := rand.Read(salt); err != nil {
		return nil, err
	}
	return append(salt, passwordDigest(password, salt)...), nil
}

func passwordMatches(password string, hash []byte) bool {
	if len(hash) != passwordHashSize {
		return false
	}
	return subtle.ConstantTimeCompare(passwordDigest(password, hash[:passwordSaltSize]), hash[passwordSaltSize:]) == 1
}

func (s *server) passwordSlot(w http.ResponseWriter) bool {
	select {
	case s.passwordWork <- struct{}{}:
		return true
	default:
		w.Header().Set("Retry-After", "1")
		problem(w, 429, "rate_limited")
		return false
	}
}

func (s *server) login(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		host = r.RemoteAddr
	}
	now := time.Now()
	if !s.loginLimiter.allow(host, now) {
		w.Header().Set("Retry-After", "60")
		problem(w, 429, "rate_limited")
		return
	}
	var body struct {
		Email    string `json:"email"`
		Password string `json:"password"`
	}
	if !decode(w, r, &body) {
		return
	}
	email, ok := userEmail(body.Email)
	if !ok || !validPassword(body.Password) {
		problem(w, 401, "invalid_login")
		return
	}
	if !s.passwordSlot(w) {
		return
	}
	defer func() { <-s.passwordWork }()
	user, hash, err := s.store.UserForLogin(r.Context(), email)
	if errors.Is(err, ErrNotFound) {
		// Unknown accounts still take the password verification path.
		hash = make([]byte, passwordHashSize)
	} else if err != nil {
		storeError(w, err)
		return
	}
	if !passwordMatches(body.Password, hash) || err != nil || !user.Active {
		problem(w, 401, "invalid_login")
		return
	}
	secret, _, err := newCredentialSecret()
	if err != nil {
		storeError(w, err)
		return
	}
	token := userSessionPrefix + secret
	digest := sha256.Sum256([]byte(token))
	expires := time.Now().UTC().Add(userSessionTTL)
	if err := s.store.CreateUserSession(r.Context(), user, hash, hex.EncodeToString(digest[:]), expires); err != nil {
		storeError(w, err)
		return
	}
	respond(w, 200, map[string]any{"token": token, "expires_at": expires, "user": user})
}

func (s *server) userRoutes(r chi.Router) {
	r.Post("/v1/auth/logout", func(w http.ResponseWriter, r *http.Request) {
		principal := currentPrincipal(r.Context())
		if !principal.Session {
			problem(w, 403, "forbidden")
			return
		}
		if err := s.store.DeleteUserSession(r.Context(), principal); err != nil {
			storeError(w, err)
			return
		}
		w.WriteHeader(http.StatusNoContent)
	})
	r.With(requireScope("users:read")).Get("/v1/users", func(w http.ResponseWriter, r *http.Request) {
		users, err := s.store.Users(r.Context())
		if err != nil {
			storeError(w, err)
			return
		}
		respond(w, 200, users)
	})
	r.With(requireScope("users:write")).Post("/v1/users", s.createUser)
	r.With(requireScope("users:write")).Patch("/v1/users/{id}", s.updateUser)
}

func (s *server) createUser(w http.ResponseWriter, r *http.Request) {
	var body struct {
		Email       string `json:"email"`
		DisplayName string `json:"display_name"`
		Role        string `json:"role"`
		Password    string `json:"password"`
	}
	if !decode(w, r, &body) {
		return
	}
	email, ok := userEmail(body.Email)
	name := strings.TrimSpace(body.DisplayName)
	if !ok || !userName(name) || !userRole(body.Role) || !validPassword(body.Password) {
		problem(w, 422, "invalid_user")
		return
	}
	if !s.passwordSlot(w) {
		return
	}
	defer func() { <-s.passwordWork }()
	hash, err := hashPassword(body.Password)
	if err != nil {
		storeError(w, err)
		return
	}
	user, err := s.store.CreateUser(r.Context(), UserAccount{
		ID: newID(), Email: email, DisplayName: name, Role: body.Role,
	}, hash)
	if err != nil {
		storeError(w, err)
		return
	}
	respond(w, 201, user)
}

func (s *server) updateUser(w http.ResponseWriter, r *http.Request) {
	id := chi.URLParam(r, "id")
	if !validID(id) {
		problem(w, 404, "not_found")
		return
	}
	var update UserUpdate
	if !decode(w, r, &update) {
		return
	}
	if update.DisplayName != nil {
		name := strings.TrimSpace(*update.DisplayName)
		update.DisplayName = &name
	}
	if (update.DisplayName == nil && update.Role == nil && update.Active == nil && update.Password == nil) ||
		(update.DisplayName != nil && !userName(*update.DisplayName)) ||
		(update.Role != nil && !userRole(*update.Role)) ||
		(update.Password != nil && !validPassword(*update.Password)) {
		problem(w, 422, "invalid_user")
		return
	}
	var hash []byte
	if update.Password != nil {
		if !s.passwordSlot(w) {
			return
		}
		defer func() { <-s.passwordWork }()
		var err error
		hash, err = hashPassword(*update.Password)
		if err != nil {
			storeError(w, err)
			return
		}
	}
	user, err := s.store.UpdateUser(r.Context(), id, update, hash)
	if err != nil {
		storeError(w, err)
		return
	}
	respond(w, 200, user)
}
