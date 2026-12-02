# Compatibility policy

## API versions

- `/v1` remains the public version. Changes are additive where possible.
- A new version is introduced only when existing behaviour cannot be preserved
  with documented defaults.
- Public and internal OpenAPI contracts are regenerated and checked in the same
  change as the implementation.
- SDKs are regenerated from the same public contract; a stale generated client
  fails `make test`.

## Additive fields

New request/response fields are optional and have explicit defaults. For
example, assistant `output_mode` defaults to `direct`, preserving previous
streaming behaviour. Unknown assistant fields are still rejected at the
application boundary where strict validation is intentional.

## Model identifiers

- Bare provider-native IDs remain valid and resolve through the `default`
  profile for installations migrated by 017.
- Qualified `profile/model` identifiers are additive.
- Ambiguous duplicates are a configuration error, never an arbitrary choice.
- The provider-native ID is preserved upstream; UAI Kit does not rewrite model
  names beyond stripping a successfully resolved profile prefix.

## Conversations and runs

- Existing conversation, message, run, event, approval and tool-execution rows
  are preserved by forward migrations.
- Event names, ordering and replay semantics are unchanged by P0. Strict output
  delays deltas but still emits the same terminal event.
- A rejected strict output is recorded as a failed run and is not inserted into
  public conversation history as an accepted assistant message.
- SSE ids remain the durable replay cursor.

## Assistant snapshots

- Assistant versions remain immutable. A configuration change creates a new
  version; existing runs retain their snapshot.
- The snapshot includes the model reference and output mode in effect.
- Rehydration must not silently reinterpret a persisted old configuration. If a
  legacy snapshot omits a field, its documented default applies.

## Providers

- Existing single-provider configurations continue through the legacy
  `ProviderConfig` shape and bare model IDs.
- Migration 017 creates the `default` profile from the legacy configuration.
- Profile revisions are monotonic. Applying an older desired revision is a
  no-op. Deleting a profile in use is rejected.
- No automatic fallback is performed, so a failed provider cannot silently move
  a request to a different data boundary.

## Plugins and directives

- Legacy `before_model`/`after_model`/tool directives keep their existing
  ordering and protected-field restrictions.
- New mandatory host guards cannot be removed by assistant configuration.
- A plugin built against the old provider/config shape that relies on a single
  active provider must use the legacy compatibility path or be migrated to
  route resolution. The runtime rejects unsupported provider capability instead
  of guessing.

## Database

- Migrations are forward-only. Released migration files are not edited.
- The supported upgrade floor remains the historical fixture at version 14; the
  current latest is derived from the catalog.
- A database schema newer than the running binary is refused.
- Backup/restore compatibility is exercised by `make e2e-restore`.

## Deprecation

Deprecations require: a documented replacement, a compatibility window, an
explicit warning at the API or configuration boundary, and a test proving the
old path still works during the window. No deprecation is introduced by this P0
change.
