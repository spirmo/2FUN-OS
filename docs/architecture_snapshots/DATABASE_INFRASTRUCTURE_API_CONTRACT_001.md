DATABASE INFRASTRUCTURE API CONTRACT 001

Document ID: DATABASE-INFRASTRUCTURE-API-CONTRACT-001
Status: ARCHITECTURE APPROVED
Implementation Status: NOT IMPLEMENTED
Date: 2026-12-07
Project: 2FUN-OS
Related Snapshot: DATABASE_INFRASTRUCTURE_OWNERSHIP_SNAPSHOT_001.md

---

1. Purpose

This document defines the approved API design contract for the central database infrastructure of 2FUN-OS.

It establishes the responsibilities, lifecycle rules, transaction boundaries, and access restrictions for the database infrastructure API.

This document specifies the approved design. It does not claim implementation or test completion.

2. Infrastructure Ownership

The current authoritative database infrastructure owner is:

"db/database.py"

It owns:

- Central database configuration.
- SQLAlchemy Engine.
- General connection infrastructure.
- Session factory.
- Declarative Base.
- Database infrastructure lifecycle.

The future architectural destination remains:

"backend/database"

No physical relocation is authorized by this contract.

3. Approved API

3.1 get_engine()

Proposed signature:

"get_engine()"

Responsibilities:

- Return the authoritative central SQLAlchemy Engine.
- Avoid constructing a new Engine.
- Preserve a single owner for the application Engine.

The normal application execution path must use this Engine.

3.2 get_session()

Proposed signature:

"get_session()"

Responsibilities:

- Create and return a new SQLAlchemy Session from "SessionLocal".
- Avoid automatic commit.
- Leave transaction decisions to the calling operation.
- Transfer Session closure responsibility to the caller.

The caller must close the Session.

3.3 session_scope()

Proposed signature:

"session_scope()"

Responsibilities:

- Create a Session.
- Yield the Session to the caller.
- Commit when the managed operation completes successfully.
- Roll back when an exception occurs.
- Always close the Session.

This API is intended for operations whose transaction boundary is owned by the managed Session scope.

It must not silently take ownership of Native Ledger transactions.

3.4 transaction()

Proposed signature:

"transaction()"

Responsibilities:

- Provide a managed general database transaction.
- Commit on successful completion.
- Roll back on failure.
- Release transaction resources reliably.

This API must preserve the distinction between general database transactions and Native Ledger transaction execution.

3.5 dispose_engine()

Proposed signature:

"dispose_engine()"

Responsibilities:

- Release resources owned by the central Engine.
- Be used only by authorized application lifecycle management.
- Not be called by ordinary domain modules or individual repositories.

3.6 Central References

The following references remain available from the central infrastructure module:

- "DB_PATH"
- "DB_URL"
- "Base"
- "engine"
- "SessionLocal"

The migration toward controlled API access must preserve compatibility until dependent consumers have been migrated and verified.

4. Controlled Internal SQLite Connection

Proposed internal API:

"_managed_sqlite_connection()"

Responsibilities:

- Acquire a connection from the central Engine.
- Provide access only to authorized infrastructure components.
- Maintain explicit connection ownership.
- Release the connection reliably after use.
- Preserve required SQLite connection configuration.

This is an internal infrastructure interface, not a general application API.

The intended authorized consumer is the Native Ledger SQLite storage implementation.

Finance and ordinary domain modules must not receive this connection.

The underscore naming convention is an internal-use signal, not a security boundary. Access restrictions must also be maintained through module architecture, dependency rules, and tests.

5. Transaction Ownership

Two transaction responsibilities must remain separate.

5.1 General Database Transaction

Owner: Database Infrastructure.

Responsibilities include:

- General SQLAlchemy transaction management.
- Commit and rollback for managed general database operations.
- Connection and resource lifecycle management.

5.2 Native Ledger Transaction

Owner: Native Ledger.

Responsibilities include:

- Ledger transaction execution.
- Atomic financial operation coordination.
- Ledger-specific transaction semantics.
- Ledger storage operation coordination.

Native Ledger must retain control of its transaction boundary, including the required SQLite transaction behavior.

Database Infrastructure provides the connection infrastructure but does not assume ownership of ledger transaction semantics.

The implementation must prevent conflicting or nested transaction ownership.

6. Native Ledger Storage Contract

"SQLiteStorageBackend" remains the SQLite implementation of the Native Ledger storage boundary.

It may consume the controlled internal connection facility.

"SQLiteStorageTransaction" remains responsible for typed storage operations.

The storage implementation must not expose raw connections or SQL details to Finance.

Native Ledger must remain compatible with isolated test database injection.

7. Finance Access Restrictions

Finance may access Native Ledger only through approved operation contracts and its authorized Adapter.

Finance must not:

- Import or call "_managed_sqlite_connection()".
- Access raw SQLite connections.
- Execute Native Ledger internal SQL.
- Manage Native Ledger storage transactions directly.
- Depend on SQLite-specific storage implementation details.

The Finance Adapter remains responsible for adapting Finance operations to the Native Ledger contract.

8. Independent Engine Policy

Normal application execution must use the central Engine.

Independent Engine construction is permitted for explicitly isolated test scenarios.

Permitted test scenarios include:

- Temporary SQLite database files.
- SQLite in-memory databases.
- Independent test database lifecycle.

Test Engine creation and disposal must be explicit.

A production module must not create an independent Engine as a substitute for the central database infrastructure.

9. Resource Lifecycle Rules

The implementation must preserve these rules:

Resource| Owner / Lifecycle
Central Engine| Database Infrastructure
General Session| Session caller or session_scope
General transaction| Database Infrastructure
Internal SQLite connection lease| Database Infrastructure
Ledger transaction| Native Ledger
Ledger storage operation| Native Ledger Storage
Independent test Engine| Test fixture / test owner

No component may close or dispose a resource owned by another component without an explicit lifecycle contract.

10. Error Handling

The implementation must guarantee:

- Rollback after failed managed transactions.
- Session closure after managed Session operations.
- Connection release after internal connection use.
- Engine disposal only by its lifecycle owner.
- Original exceptions are propagated after cleanup.
- Cleanup failures must not silently result in an apparently successful transaction.

Exact exception types and cleanup precedence must be documented during implementation design.

11. Implementation Packages

This contract supports four approved implementation packages:

1. SQLite direct-connection consolidation.
2. Independent Engine restriction.
3. Native Ledger integration with central infrastructure.
4. Preservation of the "backend/database" migration destination.

Each package requires its own relevant regression tests and recorded evidence.

12. Acceptance Criteria

- Central Engine has one authoritative owner.
- Session lifecycle behavior matches this contract.
- General database transactions remain separate from Ledger transactions.
- Raw SQLite access is restricted to authorized infrastructure components.
- Finance has no raw connection or internal SQL access.
- Native Ledger transaction semantics remain intact.
- Independent test databases remain supported.
- Existing economic and financial behavior is preserved.
- Relevant regression and integration tests pass.
- Migration documentation remains consistent with the approved architecture.

13. Out of Scope

This contract does not authorize:

- Changes to financial operation contracts.
- Changes to economic rules or ratios.
- Changes to Drika or POINT semantics.
- Changes to 2FUNC supply.
- Introduction of another ledger.
- Blockchain or consensus implementation.
- PostgreSQL migration.
- Immediate relocation to "backend/database".
- Unrelated refactoring.

14. Decision Status

Decision| Status
Central Engine ownership| APPROVED
Session API separation| APPROVED
Managed Session lifecycle| APPROVED
General transaction API| APPROVED
Controlled internal SQLite connection| APPROVED
Native Ledger transaction ownership| APPROVED
Finance access restrictions| APPROVED
Independent test Engine support| APPROVED
Exact implementation signatures and cleanup behavior| TO BE FINALIZED DURING IMPLEMENTATION DESIGN
Implementation| NOT IMPLEMENTED
Regression verification| PENDING

---

15. Change Control

This document supplements "DATABASE_INFRASTRUCTURE_OWNERSHIP_SNAPSHOT_001.md".

Changes to the approved API ownership boundaries require explicit architectural approval.

Approval of this contract does not authorize unrelated code changes or modifications to financial behavior.

Implementation evidence must be recorded separately and must be based on actual execution and test results.

---

End of Database Infrastructure API Contract 001
