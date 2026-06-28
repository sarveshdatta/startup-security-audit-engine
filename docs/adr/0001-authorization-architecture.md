# ADR 0001: Authorization Architecture

- Status: Accepted
- Date: 2026-06-27
- Context: Milestone 2 (Authentication and Multi-Tenancy), Tasks 3.1–3.3
- Related requirements: 1.x (authentication), 2.1–2.5 (authorization, tenant
  isolation), 21.3 (provider attribution)

## Context

The platform is a multi-tenant, defensive-only security SaaS. Authentication
(verifying who the caller is, via Amazon Cognito JWTs) and authorization
(deciding what the caller may do) are both on the critical security path. We
need these layers to be independent, deterministic, fail-closed, and free of
persistence coupling, while remaining extensible for enterprise deployments
(e.g., externalized or database-backed permission policies).

This ADR records the structural decisions made while implementing the
authentication and authorization core.

## Decisions

### 1. `AuthContext` lives in a neutral identity module

`AuthContext` (user id, tenant id, roles, claims) was moved out of the
JWT-specific `app/core/security.py` into `app/core/identity.py`.

Rationale: `AuthContext` is the contract that authentication *produces* and
authorization *consumes*. Hosting it in the authentication module forced the
authorization module to import from authentication, creating an unnecessary
dependency. A neutral identity module lets both layers depend only on the
shared contract, not on each other. `security.py` re-exports `AuthContext` so
existing imports remain valid.

### 2. `PermissionProvider` abstraction was introduced

Authorization decisions are made by a `PermissionProvider` (protocol), with a
default `StaticRolePermissionProvider` backed by the in-code role-permission
matrix, consumed through an `Authorizer`.

Rationale: the permission *source* is expected to evolve (in-code matrix today;
database-backed or external policy engine later). Routing all evaluation
through a provider creates a seam so the source can change without altering the
public `authorize` / `is_authorized` API. It also makes the policy trivially
mockable and testable.

### 3. Authorization is intentionally separated from authentication

The two concerns live in different modules with no mutual dependency:
authentication verifies tokens and builds an `AuthContext`; authorization reads
roles from an `AuthContext` and applies the matrix.

Rationale: separation keeps each layer independently testable and replaceable
(e.g., swapping the identity provider, or the permission source, in isolation),
narrows the blast radius of changes, and avoids accidental coupling between
"who you are" and "what you may do." It also keeps authorization a pure,
deterministic, side-effect-free function — easy to reason about and to cover
with property-based tests (Property 2).

### 4. Repository-level tenant isolation is deferred to Milestone 3

The role matrix decides *action* permission only. Cross-tenant resource
isolation (ensuring a caller only ever reads/writes their own tenant's records)
is deferred to the persistence layer in Milestone 3, enforced via tenant-scoped
repositories plus PostgreSQL Row-Level Security. The `authorize(ctx, action,
resource)` signature reserves the `resource` parameter for that future check.

Rationale: tenant isolation is fundamentally a data-access concern and is most
robustly enforced where data is read/written (defense in depth: application
filter + RLS backstop), not in a stateless role check. Deferring avoids a
half-built isolation mechanism in the authorization layer and keeps that layer
free of persistence dependencies. The interfaces (`AuthContext.tenant_id` and
the reserved `resource` parameter) are already in place so the Milestone 3
integration is additive, not a refactor.

## Expected Extension Points for Enterprise Deployments

- Database- or policy-backed permissions: implement `PermissionProvider`
  (e.g., reading role grants from PostgreSQL, or delegating to an external
  policy engine such as OPA/Cedar) and inject it into an `Authorizer`. No
  endpoint code changes.
- Custom or per-tenant role definitions: supply a custom matrix to
  `StaticRolePermissionProvider`, or a provider that resolves a tenant-specific
  matrix at request time.
- Fine-grained / resource-scoped authorization: use the reserved `resource`
  parameter on `authorize` to add ownership or attribute-based checks, composed
  with the repository-level tenant isolation from Milestone 3.
- Alternative identity providers: because authorization depends only on
  `AuthContext`, swapping Cognito for another IdP requires changes only in the
  authentication layer that produces the context.
- Externalized audit of decisions: wrap or decorate the `Authorizer` to emit
  authorization-decision events into the platform audit log (Requirement 19)
  without touching call sites.

## Consequences

- Positive: clear separation of concerns; deterministic, fail-closed,
  persistence-free authorization; a stable public API with a clean seam for
  future permission sources; straightforward property-based testing.
- Trade-off: a small amount of indirection (provider + authorizer) over a bare
  function. Justified by the extensibility and testability it enables.
- Follow-up: Milestone 3 implements tenant-scoped repositories and RLS and wires
  the reserved `resource` checks; the authorization API is expected to remain
  unchanged.
