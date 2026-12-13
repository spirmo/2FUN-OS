# Storage Infrastructure and Native Ledger Ownership Architecture Snapshot 001

## Document Status

- Architecture Status: APPROVED
- Implementation Status: NOT IMPLEMENTED
- Scope: 2FUN-OS / Native Ledger / Finance Integration
- Related Remediation: AD001
- Snapshot Type: Architecture Ownership and Responsibility Boundary

## 1. Purpose

This snapshot establishes the ownership boundaries and collaboration
principles between the ecosystem's general database infrastructure,
Native Ledger, and Finance.

Its purpose is to prevent overlapping ownership, independent storage
infrastructure, direct storage access by domain consumers, and ambiguity
over transaction responsibility.

This document complements, and does not replace:

- DATABASE_INFRASTRUCTURE_OWNERSHIP_SNAPSHOT_001.md
- DATABASE_INFRASTRUCTURE_API_CONTRACT_001.md

Previously approved architecture contracts remain authoritative within
their respective scopes.

## 2. Database Infrastructure Ownership

The general Database Infrastructure is the exclusive owner of the
ecosystem's shared database infrastructure.

Its responsibilities include:

- Database path and URL configuration.
- Authoritative shared SQLAlchemy Engine.
- General connection and connection-pool management.
- SessionLocal and declarative Base.
- Engine and Session lifecycle management.
- General-purpose database infrastructure APIs.
- Controlled provision and release of database resources to authorized
  internal consumers.

The current implementation location is `db/database.py`.

The future architectural migration destination remains `backend/database`.
This snapshot does not authorize physical file relocation.

Database Infrastructure does not own domain business rules, domain
repositories, or Native Ledger transaction semantics.

## 3. Native Ledger Ownership

Native Ledger is the sole official ledger and the owner of ledger
transaction execution.

Its responsibilities include:

- Ledger operation execution.
- Ledger-specific persistence operations.
- Ledger transaction lifecycle.
- Atomicity of ledger operations.
- Commit and rollback decisions for ledger transactions.
- Coordination of storage operations participating in a ledger transaction.

Native Ledger consumes the shared database infrastructure.

During normal application execution, it must use the authoritative
central database Engine and must not establish an independent parallel
database infrastructure.

Independent Engines may be used only for explicitly isolated tests or
other specifically authorized isolated contexts, with explicit lifecycle
management.

Native Ledger does not become the owner of the ecosystem's general
database Engine, connection pool, or infrastructure lifecycle.

## 4. Finance Ownership

Finance retains ownership of financial and economic domain rules.

These responsibilities include:

- Financial operation rules.
- 2FUNC issuance and release rules.
- Release schedule and stage allocation rules.
- Economic validation and supply constraints.
- Finance-specific calculations and domain decisions.
- Requesting ledger operations through formal Native Ledger contracts.

Finance must not directly own or access:

- Raw SQLite connections.
- Database cursors.
- SQL statements for Native Ledger persistence.
- Native Ledger storage implementation details.
- Native Ledger transaction execution or commit/rollback lifecycle.

Finance communicates with Native Ledger through formal operation
contracts and its authorized adapter.

## 5. Storage Access Boundary

Native Ledger is an authorized internal consumer of database
infrastructure resources.

Access to internal connection-management interfaces must remain limited
to explicitly authorized infrastructure consumers.

The Native Ledger internal connection path and the separate
database-infrastructure-managed storage path for FounderStore must retain
their distinct responsibilities.

Neither interface grants Finance or ordinary domain modules permission
to access raw connections or storage implementation details.

The existence of an internal connection interface does not transfer
ownership of the shared Engine or connection pool to its consumer.

## 6. Atomicity of Ledger and Release Operations

Operations that require both a Native Ledger state change and a related
Finance Release State persistence change must preserve their required
atomicity.

The architecture must ensure that:

- Finance retains ownership of release validation and economic rules.
- Native Ledger owns the transaction executing the combined operation.
- Release State persistence participates in that same transaction through
  a controlled, typed internal contract.
- No raw database connection or SQL interface is exposed to Finance.
- A failure in any required participating operation rolls back the
  complete combined transaction.

Opening an independent transaction for the Release State update is not
an acceptable substitute where it would break the required atomicity.

The precise internal storage-operation contract must be finalized and
verified during implementation.

## 7. Prohibited Architectural Outcomes

The following outcomes are prohibited:

- A second official ledger or parallel ledger implementation.
- A separate general-purpose database infrastructure owned by
  Native Ledger.
- Native Ledger independently managing the lifecycle of the shared
  Engine or connection pool.
- Finance directly accessing raw database connections or executing
  Native Ledger persistence SQL.
- Finance independently controlling Native Ledger transaction
  boundaries.
- Breaking atomicity between related ledger and release-state changes.
- Moving database infrastructure files to `backend/database` under
  this snapshot alone.
- Changing existing financial rules, supply limits, issuance ratios,
  or other economic parameters under this snapshot.

## 8. Ownership Summary

| Component | Ownership |
|---|---|
| Database Infrastructure | Shared database resources and lifecycle |
| Native Ledger | Ledger operations, persistence execution, and ledger transactions |
| Finance | Financial rules, issuance, release, and economic validation |
| FounderStore | Its domain operations through the authorized infrastructure-managed storage path |

These ownership boundaries are complementary and must not be interpreted
as competing ownership of the same responsibility.

## 9. Implementation Boundary

This snapshot records an approved architecture decision.

It does not itself authorize or claim:

- Code implementation.
- API changes.
- Database schema changes.
- Data migration.
- File relocation.
- Changes to financial or economic rules.
- Completion of AD001.

Implementation and verification require their own authorized steps
and actual test evidence.

## 10. Acceptance Principles

The architecture can be considered implemented only when evidence
demonstrates that:

1. Shared database infrastructure remains centrally owned.
2. Native Ledger uses the authorized shared infrastructure in normal
   application execution.
3. Native Ledger exclusively controls its transaction semantics.
4. Finance uses formal Native Ledger contracts without raw storage access.
5. Release State and Native Ledger combined operations preserve atomicity.
6. No prohibited parallel infrastructure or ledger has been introduced.
7. Relevant tests and integration checks pass.

Until those conditions are demonstrated, implementation status remains
NOT IMPLEMENTED or PARTIALLY IMPLEMENTED, as supported by evidence.
