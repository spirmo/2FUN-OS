
# 2FUN Single Ledger & Blockchain Architecture

## 1. Document Information

- **Project:** 2FUN (Tofan)
- **Architecture Domain:** Financial Infrastructure & Blockchain
- **Document Type:** Approved Architectural Snapshot
- **Status:** ARCHITECTURE PRINCIPLE APPROVED
- **Decision Date:** 2026-11-25
- **Scope:** 2FUN Ecosystem
- **Primary Principle:** One Logical Financial Ledger

---

## 2. Purpose

This document records the approved architectural decision governing the financial ledger of the 2FUN ecosystem and its compatibility with the future Tofan blockchain.

The purpose is to establish a single, consistent financial recording architecture that can evolve into the financial state engine of the future blockchain without introducing parallel ledgers or conflicting sources of financial truth.

This document records an architectural decision. It does not claim that blockchain infrastructure, distributed consensus, or validator operations have already been implemented.

---

## 3. Fundamental Architectural Decision

The 2FUN ecosystem shall have only one official logical financial ledger:

**Native Ledger (دفترکل بومی)**

All official financial assets, balances, transfers, issuances, settlements, and other monetary operations must be recorded and managed through this single ledger architecture.

The ecosystem must not introduce separate or parallel financial ledgers for individual assets, projects, services, or subsystems.

The Native Ledger is intended to become the financial state engine of the future Tofan blockchain.

### 3.1 One Logical Ledger, Not One Physical Copy

The single-ledger principle refers to one authoritative logical financial ledger and one consistent financial history.

It does not prohibit physical replication of ledger state across blockchain validators or other authorized infrastructure nodes.

When blockchain infrastructure is introduced, validator replicas must participate in maintaining the same logical ledger state through the network's consensus mechanism.

Physical replication must never result in independently authoritative financial ledgers.

---

## 4. Central Database Architecture

The central ecosystem database is:

`~/2FUN-OS/db/2fun.db`

This database remains the unified information infrastructure of the 2FUN ecosystem.

It may contain operational records, user and ecosystem information, application data, financial metadata, indexes, reporting data, and other information required by the platform.

However, the existence of a central database does not authorize the creation of another independent financial ledger.

### 4.1 Separation of Responsibilities

The following responsibilities must remain distinct:

- **Central Database:** Unified storage infrastructure for ecosystem information and operational data.
- **Native Ledger:** The single logical financial ledger responsible for official financial records and state.
- **UVI (Universal Value Infrastructure):** Shared value-processing infrastructure responsible for value-related operations and integration with the financial architecture.
- **Future Blockchain Consensus:** The mechanism that establishes the authoritative financial state after the ledger becomes part of the operational blockchain network.

UVI is not a separate financial ledger and must not maintain an independent authoritative financial balance system.

---

## 5. Native Ledger and Future Blockchain Integration

The Native Ledger must be designed and evolved with future blockchain integration as an architectural requirement.

Its internal design should allow the financial state engine to operate within a distributed blockchain environment without requiring the introduction of a second financial ledger.

The transition must preserve the single-ledger principle.

### 5.1 Future Blockchain Authority

Before blockchain integration, financial operations are managed through the implemented Native Ledger and its authorized persistence infrastructure.

After the financial ledger is integrated into the operational blockchain network, the network's consensus mechanism becomes the final authority for confirmed financial transactions and balances.

The central ecosystem database may continue to store operational information and derived or synchronized financial data, but it must not independently authorize financial state changes that conflict with the blockchain's confirmed state.

### 5.2 Validator Replication

The future blockchain may maintain physical copies of the ledger state across multiple validators.

These copies represent the same logical ledger and must follow the network's consensus and state-transition rules.

No validator or application component may independently establish a conflicting authoritative financial history.

---

## 6. Architectural Requirements for Future Compatibility

The Native Ledger architecture must be assessed and evolved to support the following requirements before production blockchain integration:

1. Deterministic financial state transitions.
2. Transaction integrity and atomicity.
3. Cryptographic verification and transaction authorization.
4. Reliable transaction identity and idempotency.
5. Consistent state replication across validators.
6. Consensus-based transaction confirmation and finality.
7. Reliable recovery and ledger-state reconstruction.
8. Verifiable financial history and tamper detection.
9. Defined handling of failed, rejected, duplicated, or conflicting transactions.
10. Safe separation of off-chain operational information from authoritative on-chain financial state.

These are future compatibility requirements. Their inclusion in this document does not mean that each capability is already implemented or verified.

---

## 7. Prohibition of Parallel Financial Ledgers

The following architectural patterns are prohibited:

- Creating a separate financial ledger for 2FUNC.
- Creating an independent ledger for another ecosystem asset.
- Maintaining separate authoritative balances in UVI.
- Allowing application services to maintain independent authoritative financial balances.
- Allowing the central operational database to become a competing financial authority after blockchain integration.
- Introducing separate ledger implementations that can produce conflicting financial histories.

Subsystems may maintain caches, indexes, projections, and reporting data when necessary, provided that these are not independent authoritative financial ledgers.

---

## 8. Compatibility and Evolution Principle

The current architecture must not be discarded or rewritten solely because the ecosystem intends to implement a blockchain in the future.

The Native Ledger should remain the foundation of the financial architecture, subject to technical assessment and necessary evolution.

The use of SQLite or a central database for the current implementation does not inherently prevent future blockchain integration.

However, local persistence and atomic database transactions alone do not constitute a blockchain.

A production blockchain requires additional distributed capabilities, including consensus, validator coordination, transaction authorization, state replication, and finality.

The future implementation must introduce these capabilities around the single logical ledger rather than create a second financial ledger.

---

## 9. Decisions Not Yet Specified

This architectural snapshot does not make final decisions about the following blockchain design choices:

- Public, permissioned, or hybrid network architecture.
- Consensus algorithm.
- Validator admission and governance.
- Block production and block structure.
- Network topology and communication protocol.
- Cryptographic signature algorithms and key management.
- Transaction fees and network-level execution rules.
- On-chain and off-chain data boundaries.
- Blockchain deployment and migration strategy.

These decisions require separate technical and architectural assessments.

They must remain compatible with the approved single-ledger principle.

---

## 10. Architectural Invariants

The following principles are mandatory for future 2FUN development:

1. There is only one official logical financial ledger in the ecosystem.
2. The Native Ledger is the designated financial ledger.
3. No asset or subsystem may introduce a competing authoritative ledger.
4. The central database remains the unified ecosystem information infrastructure.
5. UVI is shared value-processing infrastructure, not an independent ledger.
6. The Native Ledger must remain suitable for evolution into the financial state engine of the Tofan blockchain.
7. Once blockchain integration is operational, confirmed financial state is governed by network consensus.
8. Physical ledger replicas are permitted, but independently authoritative ledgers are not.
9. Operational databases, caches, indexes, and projections must not conflict with the authoritative financial state.
10. Future blockchain decisions and implementations must preserve these invariants unless a new formally approved architectural decision supersedes them.

---

## 11. Implementation and Verification Status

This document records an approved architectural direction.

It does not certify that:

- The Native Ledger is already a production blockchain.
- Distributed consensus has been implemented.
- Validator replication is operational.
- Cryptographic transaction authorization is fully implemented.
- The current database implementation has passed all future blockchain compatibility requirements.

These capabilities must be assessed and verified through separate implementation and testing activities.

---

## 12. Approval and Change Control

The single logical financial ledger principle and the intended role of the Native Ledger as the future financial state engine of the Tofan blockchain have been approved as architectural decisions.

Any change that introduces a second authoritative financial ledger or changes the fundamental responsibilities defined in this document requires a separate, explicit architectural decision and approval.

This snapshot is an independent architecture record. It does not modify project mission status, workflow stages, workflow history, release readiness, or mission closure approval.

---

**End of Architectural Snapshot**
