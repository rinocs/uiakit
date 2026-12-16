package main

import (
	"context"
	"errors"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

const userColumns = "principal_id,email,display_name,role,active,created_at,updated_at"

func userFields(user *UserAccount) []any {
	return []any{&user.ID, &user.Email, &user.DisplayName, &user.Role, &user.Active, &user.CreatedAt, &user.UpdatedAt}
}

func scanUser(row pgx.Row) (UserAccount, error) {
	var user UserAccount
	err := row.Scan(userFields(&user)...)
	if errors.Is(err, pgx.ErrNoRows) {
		err = ErrNotFound
	}
	return user, err
}

func (s *PostgresStore) Users(ctx context.Context) ([]UserAccount, error) {
	if !currentPrincipal(ctx).allows("users:read") {
		return nil, ErrForbidden
	}
	rows, err := s.pool.Query(ctx, "SELECT "+userColumns+" FROM user_accounts ORDER BY email")
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	users := []UserAccount{}
	for rows.Next() {
		user, err := scanUser(rows)
		if err != nil {
			return nil, err
		}
		users = append(users, user)
	}
	return users, rows.Err()
}

func (s *PostgresStore) CreateUser(ctx context.Context, user UserAccount, hash []byte) (UserAccount, error) {
	tx, err := s.administrativeWrite(ctx, "users:write")
	if err != nil {
		return user, err
	}
	defer tx.Rollback(ctx)
	if _, err = tx.Exec(ctx, "INSERT INTO principals(id) VALUES($1)", user.ID); err != nil {
		return user, err
	}
	saved, err := scanUser(tx.QueryRow(ctx, "INSERT INTO user_accounts(principal_id,email,display_name,role,password_hash) VALUES($1,$2,$3,$4,$5) RETURNING "+userColumns,
		user.ID, user.Email, user.DisplayName, user.Role, hash))
	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) && pgErr.Code == "23505" {
		return user, ErrConflict
	}
	if err == nil {
		err = recordAudit(ctx, tx, AuditRecord{
			ActorID: currentPrincipal(ctx).ID, Action: "user.created", TargetID: user.ID,
			TargetType: "user", Outcome: "success",
		})
	}
	if err == nil {
		err = tx.Commit(ctx)
	}
	return saved, err
}

func (s *PostgresStore) UpdateUser(ctx context.Context, id string, update UserUpdate, hash []byte) (UserAccount, error) {
	tx, err := s.administrativeWrite(ctx, "users:write")
	if err != nil {
		return UserAccount{}, err
	}
	defer tx.Rollback(ctx)
	old, err := scanUser(tx.QueryRow(ctx, "SELECT "+userColumns+" FROM user_accounts WHERE principal_id=$1 FOR UPDATE", id))
	if err != nil {
		return old, err
	}
	roleChanged := update.Role != nil && *update.Role != old.Role
	deactivated := update.Active != nil && !*update.Active
	if id == currentPrincipal(ctx).ID && (roleChanged || deactivated) {
		return old, ErrConflict
	}
	user, err := scanUser(tx.QueryRow(ctx, "UPDATE user_accounts SET display_name=COALESCE($2,display_name),role=COALESCE($3,role),active=COALESCE($4,active),password_hash=COALESCE($5,password_hash),updated_at=now() WHERE principal_id=$1 RETURNING "+userColumns,
		id, update.DisplayName, update.Role, update.Active, hash))
	if err != nil {
		return user, err
	}
	if roleChanged || deactivated {
		if _, err = tx.Exec(ctx, "UPDATE api_credentials SET revoked_at=now() WHERE principal_id=$1 AND NOT is_session AND revoked_at IS NULL", id); err != nil {
			return user, err
		}
		if _, err = tx.Exec(ctx, "UPDATE widget_tokens SET revoked_at=now() WHERE created_by=$1 AND revoked_at IS NULL", id); err != nil {
			return user, err
		}
	}
	if roleChanged || deactivated || hash != nil {
		if _, err = tx.Exec(ctx, "DELETE FROM api_credentials WHERE principal_id=$1 AND is_session", id); err != nil {
			return user, err
		}
	}
	if err = recordAudit(ctx, tx, AuditRecord{
		ActorID: currentPrincipal(ctx).ID, Action: "user.updated", TargetID: id,
		TargetType: "user", Outcome: "success",
		Details: map[string]any{"role": user.Role, "active": user.Active, "password_changed": hash != nil},
	}); err != nil {
		return user, err
	}
	return user, tx.Commit(ctx)
}

func (s *PostgresStore) UserForLogin(ctx context.Context, email string) (UserAccount, []byte, error) {
	var user UserAccount
	var hash []byte
	err := s.pool.QueryRow(ctx, "SELECT "+userColumns+",password_hash FROM user_accounts WHERE email=$1", email).
		Scan(append(userFields(&user), &hash)...)
	if errors.Is(err, pgx.ErrNoRows) {
		err = ErrNotFound
	}
	return user, hash, err
}

func (s *PostgresStore) CreateUserSession(ctx context.Context, user UserAccount, hash []byte, digest string, expires time.Time) error {
	tx, err := s.pool.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)
	// Serialize with account updates and recheck the credentials after hashing.
	var exists int
	err = tx.QueryRow(ctx, "SELECT 1 FROM user_accounts WHERE principal_id=$1 AND role=$2 AND password_hash=$3 AND active FOR UPDATE",
		user.ID, user.Role, hash).Scan(&exists)
	if errors.Is(err, pgx.ErrNoRows) {
		return ErrUnauthorized
	}
	if err != nil {
		return err
	}
	if _, err = tx.Exec(ctx, "DELETE FROM api_credentials WHERE principal_id=$1 AND is_session AND expires_at<=clock_timestamp()", user.ID); err != nil {
		return err
	}
	if _, err = tx.Exec(ctx, `INSERT INTO api_credentials(id,principal_id,role,scopes,key_digest,expires_at,is_session)
		VALUES($1,$2,$3,$4,$5,$6,true)`, newID(), user.ID, user.Role, roleScopes[user.Role], digest, expires); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

func (s *PostgresStore) DeleteUserSession(ctx context.Context, principal Principal) error {
	if !principal.Session {
		return ErrForbidden
	}
	_, err := s.pool.Exec(ctx, "DELETE FROM api_credentials WHERE id=$1 AND principal_id=$2 AND is_session", principal.CredentialID, principal.ID)
	return err
}
