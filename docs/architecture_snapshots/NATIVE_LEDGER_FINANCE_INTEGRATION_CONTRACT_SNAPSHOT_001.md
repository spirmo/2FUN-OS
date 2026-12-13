# Native Ledger and Finance Integration Technical Contract Snapshot 001

## Document Status

- Architecture Status: APPROVED
- Contract Status: APPROVED
- Implementation Status: NOT IMPLEMENTED
- Verification Status: NOT VERIFIED
- Scope: 2FUN-OS / Native Ledger / Finance Integration
- Related Remediation: AD001
- Snapshot Type: Technical Integration Contract

## 1. Purpose

This snapshot defines the technical integration contract between
Finance and Native Ledger, with particular focus on 2FUNC issuance
and the associated Release State persistence.

The contract establishes a strict separation between:

- Financial and economic domain rules.
- Ledger operation execution and transaction ownership.
- General database infrastructure ownership.

This document complements the following architecture snapshots:

- DATABASE_INFRASTRUCTURE_OWNERSHIP_SNAPSHOT_001.md
- DATABASE_INFRASTRUCTURE_API_CONTRACT_001.md
- STORAGE_INFRASTRUCTURE_AND_NATIVE_LEDGER_OWNERSHIP_SNAPSHOT_001.md

It does not replace or override their approved responsibilities.

## 2. Scope and Constraints

This contract covers:

- Finance-to-Native-Ledger operation requests.
- 2FUNC issuance coordination.
- Release State validation and persistence.
- Ledger and Release State atomicity.
- Storage access boundaries.
- Transaction lifecycle ownership.
- Integration acceptance criteria.

The following are explicitly outside this contract:

- Changes to financial or economic rules.
- Changes to supply limits or issuance allocations.
- Changes to conversion ratios or base-unit definitions.
- Introduction of another ledger.
- Blockchain or consensus implementation.
- Independent general-purpose database infrastructure.
- Physical migration of database infrastructure files.

## 3. Ownership and Responsibilities

### 3.1 Finance

Finance remains the owner of financial and economic domain rules.

Its responsibilities include:

- Financial operation rules.
- 2FUNC issuance and release rules.
- Release schedule and stage allocation rules.
- Economic validation and supply constraints.
- Finance-specific calculations and domain decisions.
- Preparing issuance requests.
- Requesting Native Ledger operations through formal contracts.

Finance does not own Native Ledger persistence or transaction execution.

### 3.2 Native Ledger

Native Ledger remains the sole official ledger and the owner of
ledger transaction execution.

Its responsibilities include:

- Ledger operation execution.
- Ledger-specific persistence operations.
- Execution of authorized participating storage operations.
- Ledger transaction lifecycle.
- Atomicity of combined ledger operations.
- Commit and rollback decisions.
- Coordination of all required persistence operations within
  the active ledger transaction.

Native Ledger must use the shared database infrastructure in
normal application execution.

### 3.3 Database Infrastructure

Database Infrastructure remains the exclusive owner of shared
database infrastructure.

Its responsibilities include:

- Database path and URL configuration.
- Authoritative shared Engine.
- General connection and connection-pool management.
- Session infrastructure.
- Engine and Session lifecycle.
- Controlled provision and release of database resources.

Native Ledger does not acquire ownership of the shared Engine,
connection pool, or general database infrastructure lifecycle.

## 4. ReleaseIssuanceRequest

The logical request model is named:

`ReleaseIssuanceRequest`

Finance prepares this immutable, storage-independent request.

Required fields:

| Field | Type | Constraint |
|---|---|---|
| tx_id | str | Non-empty transaction ID |
| stage_number | int | Integer from 1 through 10; bool rejected |
| amount | int | Positive integer in 2FUNC base units; bool rejected |
| recorded_on | date | Valid date; datetime rejected |

Requirements:

- The request must be immutable.
- The request must not expose storage details.
- The request must not contain a database connection or cursor.
- The amount must retain its existing 2FUNC base-unit meaning.
- No economic conversion or supply rule may be changed.

The exact Python implementation and module location must be
determined during implementation without changing the contract's
ownership boundaries.

## 5. ReleaseIssuanceTransactionPort

The logical internal contract is named:

`ReleaseIssuanceTransactionPort`

It represents the restricted typed interface through which
Native Ledger executes Release State persistence operations.

Required logical operations:

| Operation | Responsibility |
|---|---|
| get_issuance(tx_id) | Retrieve an issuance record by transaction ID |
| get_stage_state(stage_number) | Retrieve the required release stage state |
| record_issuance(request) | Persist an issuance record and update stage totals |

Requirements:

- Finance communicates through typed models and operations.
- Native Ledger owns the storage implementation.
- No raw database connection or cursor is exposed to Finance.
- No SQL is executed by Finance for Native Ledger persistence.
- Write operations must participate in the active Native Ledger
  transaction.
- The interface must not permit an independent transaction that
  breaks combined-operation atomicity.

This is a logical contract. Its exact interface location,
implementation structure, and method signatures must be finalized
during codebase integration.

## 6. LedgerTransactionParticipant

The logical participant contract is named:

`LedgerTransactionParticipant`

It defines how Finance domain validation and related operations
participate in a Native Ledger transaction without owning that
transaction.

Responsibilities:

- Finance performs its domain validation.
- Finance provides the required typed operation information.
- Native Ledger controls transaction initiation and completion.
- Native Ledger executes the participating persistence operations.
- Any required participant failure is propagated to Native Ledger.
- Finance cannot independently commit or roll back the ledger transaction.

The final participant protocol must preserve the ownership
boundaries defined in this snapshot.

## 7. Required Transaction Execution Sequence

The intended logical execution sequence is:

1. Finance prepares a ReleaseIssuanceRequest.
2. Finance requests the issuance operation from Native Ledger.
3. Native Ledger acquires the required resources from shared
   Database Infrastructure.
4. Native Ledger begins the operation transaction.
5. Native Ledger reads the required ledger and release state
   through its internal storage boundary.
6. Finance domain rules validate the issuance using typed data.
7. Native Ledger executes the ledger issuance persistence.
8. Native Ledger executes the corresponding Release State persistence.
9. Both persistence operations remain within the same transaction.
10. Native Ledger commits only after every required operation succeeds.
11. Native Ledger reports success only after successful commit.

If any required operation fails before successful completion,
Native Ledger must roll back the combined transaction.

This sequence defines the required behavior, not a mandatory
implementation class layout.

## 8. Atomicity Requirements

Atomicity is mandatory for combined issuance operations.

The ledger issuance and its corresponding Release State update
must be persisted as one atomic unit.

Expected behavior:

| Condition | Required outcome |
|---|---|
| Ledger and Release persistence succeed | Commit both |
| Ledger persistence fails | Roll back the operation |
| Release persistence fails | Roll back both |
| Domain validation fails | Do not commit |
| Any required operation fails before commit | Roll back |
| Commit outcome is uncertain | Do not report success; determine durable state before retry |

Opening an independent transaction for Release State persistence
is prohibited when it would break the required atomicity.

## 9. Finance Domain Rules

Finance retains ownership of the following rules:

- Release schedule validation.
- Stage-number validation.
- Stage activation validation.
- Issuance-date validation against stage activation.
- Remaining stage allocation validation.
- Global supply-cap validation.
- Duplicate issuance detection as a domain requirement.
- Consistency requirements between ledger issuance and release records.

The persistence implementation of these rules must not remain
dependent on raw SQLite connections or direct Finance-owned SQL.

Domain validation and storage execution must remain separate
responsibilities.

## 10. Native Ledger Persistence Responsibilities

Native Ledger owns the persistence execution required for the
combined issuance operation, including the relevant state currently
represented by:

- release_issuance_records
- release_stage_state.issued_amount
- ledger_issuances
- ledger_operations
- Ledger issued-supply state

The exact physical schema remains an implementation detail.

Finance must not directly manage these tables, columns, SQL
statements, cursors, or database connections.

## 11. IssuanceOperationResult

The logical result model is named:

`IssuanceOperationResult`

It must provide typed information sufficient for Finance to
understand the completed operation, including:

- Transaction ID.
- Confirmed ledger issuance record.
- Corresponding release issuance record.
- Amount in 2FUNC base units.
- Stage number.
- Final operation outcome.

A successful result may be reported only after the transaction
has committed successfully.

The result must not expose raw storage objects.

## 12. Error Handling and Duplicate Operations

The integration must preserve the following requirements:

- A duplicate tx_id must not cause a second issuance.
- A release record without a valid corresponding ledger issuance
  must not be accepted as a completed operation.
- A ledger issuance without its required release record must not
  be reported as a successfully completed combined operation.
- Validation and persistence errors must prevent successful commit.
- Database errors must not be converted into apparent success.
- An uncertain commit outcome must be resolved by checking durable
  state before retrying.
- Blind retries that could duplicate issuance are prohibited.

Existing duplicate detection and consistency protections must
remain effective after integration.

## 13. Prohibited Architectural Outcomes

The following are prohibited:

1. Exposing sqlite3.Connection to Finance.
2. Exposing database cursors to Finance.
3. Executing Native Ledger persistence SQL inside Finance.
4. Giving Finance ownership of Native Ledger transaction boundaries.
5. Independently committing Release State during a combined operation.
6. Giving Native Ledger ownership of the shared Engine or connection pool.
7. Creating a parallel general-purpose database infrastructure.
8. Creating a second official ledger.
9. Changing financial rules, supply limits, conversion ratios,
   or base-unit definitions under this integration.
10. Removing existing functionality without an authorized,
    tested migration path.

## 14. Acceptance Criteria

| ID | Acceptance criterion | Status |
|---|---|---|
| C01 | Finance operates without raw database connections | PENDING |
| C02 | Finance performs no direct Native Ledger persistence SQL | PENDING |
| C03 | Native Ledger owns the combined transaction lifecycle | PENDING |
| C04 | Ledger and Release State persistence are atomic | PENDING |
| C05 | Release rules remain owned by Finance | PENDING |
| C06 | Duplicate issuance is rejected safely | PENDING |
| C07 | Stage allocation and global supply limits are preserved | PENDING |
| C08 | Shared Engine ownership remains with Database Infrastructure | PENDING |
| C09 | Required failures cause complete rollback | PENDING |
| C10 | Integration and regression tests pass | PENDING |

No criterion is considered implemented or verified merely
because this contract has been approved.

## 15. Implementation Alignment Plan

Implementation planning should proceed in the following order:

1. Inspect the existing Native Ledger contracts, transaction
   abstractions, and storage backend.
2. Define the exact typed internal storage contract.
3. Define the participant integration boundary.
4. Align FinanceLedgerAdapter with the approved operation contract.
5. Migrate SQLiteNativeLedger persistence responsibilities into
   the Native Ledger boundary.
6. Preserve Finance domain validation in TwoFuncReleaseState
   and TwoFuncIssuanceCoordinator.
7. Remove raw connection and SQL dependencies from Finance
   through an authorized migration.
8. Verify combined transaction atomicity.
9. Run relevant unit, integration, and regression tests.
10. Record actual evidence before changing implementation status.

This plan does not itself authorize code or file modifications.

## 16. Compatibility and Preservation Requirements

The implementation must preserve:

- Existing financial and economic rules.
- Existing 2FUNC base-unit semantics.
- Existing issuance limits and release allocations.
- Existing transaction identity and duplicate protections.
- Existing required ledger and release consistency.
- Required atomicity of combined operations.
- Central Database Infrastructure ownership.
- The single official Native Ledger principle.

No unrelated subsystem or architecture migration is authorized
by this snapshot.

## 17. Final Architecture Decision

The approved ownership model is:

- Finance owns financial, economic, and release domain rules.
- Native Ledger owns ledger execution, persistence execution,
  and transaction lifecycle.
- Database Infrastructure owns shared database resources and
  their general lifecycle.

Finance requests operations through formal typed contracts.
Native Ledger performs the required storage operations within
its transaction boundary.
Database Infrastructure remains the shared infrastructure owner.

These responsibilities are complementary and must not be
interpreted as competing ownership.

## 18. Implementation and Verification Status

This snapshot records an approved technical integration contract.

It does not claim that the contract has been implemented or verified.

Current status:

- Architecture Status: APPROVED
- Contract Status: APPROVED
- Implementation Status: NOT IMPLEMENTED
- Verification Status: NOT VERIFIED

Implementation requires separately authorized code changes.
Verification requires actual test and integration evidence.
