DATABASE INFRASTRUCTURE OWNERSHIP SNAPSHOT 001

Document ID: DATABASE-INFRASTRUCTURE-OWNERSHIP-SNAPSHOT-001
Status: ARCHITECTURE APPROVED
Implementation Status: NOT IMPLEMENTED
Date: 2026-12-07
Project: 2FUN-OS

---

1. Purpose

This document records the approved architecture decisions concerning database infrastructure ownership, SQLite connection management, transaction boundaries, and the future database architecture of 2FUN-OS.

Its purpose is to establish clear ownership boundaries before implementation changes begin.

This snapshot records architectural decisions. It does not claim that the proposed implementation has been completed or tested.

2. Current Architecture

The existing "db/database.py" currently defines:

- "DB_PATH"
- "DB_URL"
- SQLAlchemy "engine"
- "SessionLocal"
- SQLAlchemy "Base"

The Native Ledger currently has separate components:

- "NativeLedgerEngine"
- "SQLiteStorageBackend"
- "SQLiteStorageTransaction"
- "StorageBackend" and "StorageTransaction" contracts

The current architecture contains multiple direct SQLite connection paths. Their consolidation is part of the approved implementation scope.

3. Approved Ownership Decisions

3.1 Database Infrastructure

"db/database.py" is the current authoritative owner of general database infrastructure.

Its responsibilities include:

- Database path and URL configuration.
- SQLAlchemy Engine creation and ownership.
- General connection infrastructure.
- SessionLocal creation.
- Declarative Base.
- Engine and Session lifecycle management.
- Controlled internal access to database connections.

It does not own domain business logic, domain repositories, or Native Ledger transaction execution.

3.2 Database Transactions

The Database Infrastructure layer owns general database transaction facilities and connection lifecycle management.

3.3 Native Ledger

Native Ledger remains the exclusive owner of its financial ledger transaction execution lifecycle.

"NativeLedgerEngine" is responsible for coordinating ledger operations and transaction semantics.

"SQLiteStorageBackend" implements the Native Ledger storage boundary.

Native Ledger may consume shared database infrastructure without becoming an independent owner of the application's general database infrastructure.

3.4 Finance Boundary

Finance must interact with Native Ledger through approved operation contracts and adapters.

Finance must not directly access:

- Raw SQLite connections.
- Internal SQL statements.
- Database storage implementation details.
- Native Ledger internal storage transactions.

The Finance Adapter must preserve this boundary.

3.5 Repository and Service Boundaries

Domain repositories own domain-specific data access.

Services own domain operation coordination and business logic.

Database Infrastructure does not absorb domain responsibilities.

4. Raw Connection Access Policy

Raw SQLite connections may be used only inside explicitly authorized infrastructure components.

Such access must be:

- Controlled.
- Restricted to internal infrastructure boundaries.
- Managed through a defined connection lifecycle.
- Unavailable to Finance and ordinary domain consumers.

A general-purpose API must not expose unrestricted raw connections to arbitrary modules.

5. Approved Database API Design Direction

The central database module is expected to provide controlled capabilities for:

1. Accessing the central Engine.
2. Creating and managing database Sessions.
3. Controlled connection access for authorized infrastructure consumers.
4. General database transaction management.
5. Engine lifecycle management.
6. Central database path, URL, and declarative Base references.

Candidate API names include:

- "get_engine()"
- "get_session()"
- "get_connection()"
- "transaction()"
- "dispose_engine()"

These names represent the approved design direction, not a finalized implementation contract. Exact signatures, access restrictions, resource ownership, and error behavior must be specified before implementation.

6. Independent Engine Policy

The application's normal execution path must use the central database Engine.

Independent Engine creation must be restricted to explicitly authorized use cases, including isolated tests.

Test infrastructure must retain the ability to use independent temporary databases.

Independent test Engines must have an explicit and manageable lifecycle.

7. Approved Implementation Packages

The implementation work is divided into four packages.

Package 1 — SQLite Connection Consolidation

Migrate direct SQLite access in applicable application modules to the central database infrastructure.

Existing domain ownership and behavior must be preserved.

Package 2 — Engine Ownership Consolidation

Restrict independent Engine creation in normal application execution while preserving isolated test database support.

Package 3 — Native Ledger Integration

Connect Native Ledger to shared database infrastructure while preserving Native Ledger ownership of ledger transaction execution.

Maintain the Finance Adapter and operation-contract boundary.

Package 4 — Migration Architecture Preservation

Preserve "backend/database" as the approved future architectural destination.

The current implementation remains under its existing structure until a separately validated migration is authorized.

8. Future Architecture

The approved future database infrastructure destination is:

"backend/database"

The current owner remains:

"db/database.py"

This snapshot does not authorize immediate physical relocation of database files or modules.

The migration must preserve the approved ownership boundaries.

9. Acceptance Criteria

The implementation packages can be considered complete when:

1. General database infrastructure has one authoritative owner.
2. Applicable application execution paths no longer create unauthorized independent SQLite connections.
3. Normal application execution uses the central Engine.
4. Isolated test databases remain supported.
5. Native Ledger retains its transaction execution ownership.
6. Finance has no raw SQLite or internal SQL access.
7. Relevant regression and integration tests pass.
8. Database migration documentation remains consistent with the approved future architecture.
9. No existing economic or financial rules have been unintentionally changed.

10. Out of Scope

The following are explicitly outside this implementation:

- Changes to economic ratios or valuation rules.
- Changes to Drika or POINT semantics.
- Changes to 2FUNC supply rules.
- Changes to Native Ledger financial operation contracts.
- Introduction of a second ledger.
- Blockchain or consensus implementation.
- PostgreSQL migration.
- Immediate physical relocation to "backend/database".
- Unrelated module refactoring.

11. Decision and Implementation Status

Item| Status
General database ownership| APPROVED
Native Ledger ownership boundary| APPROVED
Finance access restrictions| APPROVED
Controlled raw connection policy| APPROVED
Independent test Engine support| APPROVED
Future "backend/database" destination| APPROVED
Exact database API signatures| PENDING
Implementation packages| NOT IMPLEMENTED
Regression verification| PENDING

12. Change Control

This snapshot is the architectural reference for the approved database ownership work under AD001.

Any change to the approved ownership boundaries requires explicit architectural review.

Approval of this document does not automatically authorize unrelated code changes, data migrations, or changes to financial behavior.

Implementation evidence must be recorded separately and must reflect actual command outputs and test results.

---

End of Snapshot 001
