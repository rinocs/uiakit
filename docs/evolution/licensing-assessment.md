# Licensing assessment

**This is an engineering assessment, not legal advice.** A qualified lawyer must
review any relicensing decision, contributor rights and dependency obligations.

## Current state

The root `LICENSE` and every first-party component use
`GPL-3.0-only`. Component manifests agree: gateway, runtime, worker, console,
core, FastAPI adapter, plugin SDK, chat widget, TypeScript/Go/PHP SDKs and
examples. The repository has no separate permissive SDK license today.

The reference release notes describe a local, unpublished 0.1.0 release
candidate. No package registry publication, container publication or
relicensing has been performed by this work.

## Candidate matrix

| Component | Current | Candidate | Main consideration |
|---|---|---|---|
| Gateway, runtime, worker, console | GPL-3.0-only | Keep | Copyleft protects the hosted platform implementation; no change proposed |
| Core execution contracts | GPL-3.0-only | Apache-2.0 | Shared by first-party services and plugin authors; patent grant is useful |
| API contracts | GPL-3.0-only | Apache-2.0 | Generated SDKs should not inherit avoidable copyleft ambiguity |
| Plugin SDK | GPL-3.0-only | Apache-2.0 | Encourages third-party plugins; process/API boundary needs review |
| TypeScript/Go/PHP SDKs | GPL-3.0-only | MIT or Apache-2.0 | MIT is shortest; Apache-2.0 adds an express patent grant |
| Chat widget | GPL-3.0-only | MIT or Apache-2.0 | Embedded in customer pages; distribution friction is highest here |
| FastAPI adapter | GPL-3.0-only | Apache-2.0 | Imports core contracts; keep the same license as core |
| Examples and integration snippets | GPL-3.0-only | MIT | Adoption-oriented; must not imply warranty or support |

Apache-2.0 is the safer default for SDKs and contracts because it includes an
express patent grant and trademark/notice mechanics. MIT is simpler for small
examples and the widget but is silent on patents.

## Rights and provenance questions

Before any change, the owner must confirm:

1. **Copyright ownership.** Who owns contributions made by employees,
   contractors and external contributors? The repository history and any
   employment/contractor agreements are authoritative.
2. **Contributor rights.** GPL-3.0-only does not by itself permit relicensing.
   Permission from every copyright holder, or a previously agreed CLA/DCO with
   sufficient rights, is required. A DCO alone is not a copyright assignment or
   a relicensing grant.
3. **Third-party code.** Vendored snippets, examples and generated files must be
   traced. Dependencies remain under their own licenses; relicensing
   first-party code does not relicense them.
4. **Generated artifacts.** OpenAPI-generated SDK types and the widget bundle
   contain first-party code plus dependency notices. Their packaging must carry
   the correct license and notices for the chosen distribution.
5. **Prior releases.** Copies already distributed under GPL-3.0-only remain
   available under those terms. Relicensing is prospective unless the owner has
   separate rights.

## Compatibility and combined works

- GPL-3.0-only code can generally be combined with MIT, Apache-2.0, BSD and
  similar permissive code, but the combined distributed work remains subject to
  GPL obligations.
- Apache-2.0 is compatible with GPL-3.0 for combined works in the usual
  direction, but Apache-2.0 code cannot simply be relicensed as GPL-3.0-only;
  notices and patent terms still apply.
- Moving the SDKs to Apache-2.0 while the gateway stays GPL-3.0-only creates a
  boundary that needs review for imports, generated code and bundled server
  code. A permissively licensed client library that speaks HTTP to a GPL server
  is normally a different analysis from linking GPL server code into the client.
- Plugins that run in a separate process and communicate over a documented API
  are usually easier to keep separate than in-process Python imports. The plugin
  SDK must state its boundary explicitly; do not assume a process boundary
  automatically resolves every combined-work question.
- The GPL does not impose source-disclosure obligations merely because a service
  is accessed over a network; that is an AGPL-style condition. This is a reason
  the hosted control plane can remain GPL-3.0-only for self-hosting, but legal
  review should confirm the intended distribution model.

## Distribution, SBOM and notices

If relicensing is approved:

- Add the chosen SPDX identifier to every manifest, package metadata and source
  header policy.
- Ship `LICENSE`, `NOTICE` (for Apache-2.0 components) and third-party notices.
- Update the CycloneDX SBOM component licenses; the current bundle already emits
  `sbom.cdx.json` and `THIRD_PARTY_NOTICES.md`.
- Keep the GPL-3.0-only license for components that are not relicensed; mixed
  repositories must make the boundary obvious to users and automated tooling.
- Review npm, Composer, Go module and PyPI metadata together. A manifest change
  without package contents and notices is incomplete.
- Do not publish packages or images until the owner authorizes the release and
  the rights review is complete.

## Commercial and adoption implications

Permissive SDKs and widgets reduce friction for application developers and make
it easier to embed a client in closed-source products. Apache-2.0 also gives
users an express patent grant. The trade-off is that competitors can redistribute
the permissive client code without the copyleft obligations that currently apply
to the platform. The gateway/runtime/console can remain GPL-3.0-only to preserve
the self-hosted platform's copyleft character.

Unknown model pricing, third-party model weights and external provider terms are
outside this software licensing assessment. They must be documented separately
and never assumed to be free.

## Proposed implementation plan (only if approved)

1. Owner confirms copyright ownership and obtains any missing contributor
   permission. Record the evidence outside the public repository if necessary.
2. Legal review selects MIT vs Apache-2.0 per component and confirms combined-work
   boundaries, especially core/plugin imports and generated SDK code.
3. Add a root `LICENSING.md` mapping paths to SPDX identifiers; keep the existing
   GPL file for GPL components and add per-component license files.
4. Update manifests, source headers, README badges, package metadata, SBOM
   license fields and third-party notices in one change.
5. Add a contract test that every package manifest agrees with the path map.
6. Publish nothing until the owner explicitly authorizes publication; prior
   GPL releases remain under GPL.

Until those steps are complete, **no license has been changed** and the current
GPL-3.0-only terms remain in force.
