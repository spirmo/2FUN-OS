# 2FUN / توفان
# 2FUNC Economic Architecture
## Economic Architecture Snapshot v1.0

- Document type: Canonical economic architecture snapshot
- Status: Confirmed decisions + explicitly separated open parameters
- Repository: 2FUN-OS
- Canonical path: docs/architecture_snapshots/2FUN_BLOCKCHAIN_ECONOMY/2FUNC_ECONOMIC_ARCHITECTURE_SNAPSHOT_v1.0.md
- Asset: 2FUNC
- Architecture principle: Archive, Never Delete
- Snapshot purpose: Preserve economic rules, value-unit relationships, UVI responsibilities, settlement rules, issuance constraints, and unresolved parameters.

---

# 1. Purpose and Scope

This document records the confirmed economic architecture of the 2FUN ecosystem
and the native 2FUNC coin.

It separates:
1. Positional calculations.
2. Value calculations.
3. Activity points and mining eligibility.
4. Internal value accounting.
5. Blockchain issuance and transfers.
6. Exchange and withdrawal processes.
7. Confirmed decisions from unresolved parameters.

This document must not silently turn an unapproved proposal into a final
economic rule.

A future change must be explicitly versioned. Existing historical records
must be preserved.

---

# 2. Naming and Terminology

## 2.1 2FUN

2FUN is the name of the overall ecosystem and its non-asset-specific
applications, systems, and services.

## 2.2 2FUNC

2FUNC is the native coin of the intended Toofan blockchain.

The canonical economic design is one native 2FUNC coin within the 2FUN
ecosystem. SHIR, ΣSHIR, and POINT must not automatically be treated as
separate blockchain tokens or coins.

## 2.3 UVI

UVI means Universal Value Infrastructure.

UVI is the value computation infrastructure. It is not itself the economic
authority, the blockchain, or an unrestricted coin-issuance mechanism.

UVI computes, converts, values, records, and settles value according to
approved policies and authorized inputs.

## 2.4 POINT

POINT is the base activity-point unit.

POINT represents activity and positional calculations and acts as the
eligibility/input basis for mining calculations.

POINT is not, by itself, the native 2FUNC coin. POINT must not be assumed
to be an independently transferable on-chain asset.

## 2.5 SHIR and ΣSHIR

SHIR and ΣSHIR are computational/display denominations in the economic
model. They are not automatically separate native coins or independently
issued blockchain tokens.

The ΣSHIR symbol must be preserved as written.

## 2.6 Drika

Drika is the base denomination used for internal value-ledger accounting
and settlement.

Drika is an accounting denomination. A Drika ledger entry must not be
mistaken for the issuance of a separate blockchain coin.

## 2.7 Drik

Drik is the reference value unit used by the economic architecture.

Drik is distinct from Drika. The spellings must not be silently substituted
for each other.

The confirmed reference relationship is:

1 Drik = 2,000,000 2FUNC

Drik is not the user's direct selectable destination in the daily personal
settlement window defined in this document.

---

# 3. Canonical Economic Principle

ONE VALUE LEDGER, MULTIPLE DENOMINATIONS, ONE NATIVE COIN.

The system maintains one coherent value-accounting model with multiple
approved denominations and one native 2FUNC coin.

The architecture must distinguish:

- A computational unit.
- A display denomination.
- An internal ledger balance.
- An unsettled reward entitlement.
- An amount reserved for withdrawal.
- A confirmed on-chain balance.
- An actual issuance of new 2FUNC.

These states are not interchangeable.

---

# 4. Confirmed Unit Conversion Ratios

The following ratios are the canonical relationships to preserve:

4 POINT = 1 Drika

1,000 POINT = 1 SHIR

10 SHIR = 1 ΣSHIR

2 ΣSHIR = 1 2FUNC

Therefore:

1 ΣSHIR = 10,000 POINT

1 2FUNC = 20,000 POINT

1 2FUNC = 5,000 Drika

The ratios above are intended to be mutually consistent.

## 4.1 Reference-unit relationship

1 Drik = 2,000,000 2FUNC

Using the confirmed 2FUNC-to-Drika ratio:

1 Drik = 10,000,000,000 Drika

The distinction between Drik and Drika is mandatory in code, documentation,
ledger design, and exchange accounting.

## 4.2 Interpretation

These ratios define the relationships between computational and accounting
denominations. They do not mean that every denomination is a separately
minted coin.

POINT remains the activity-point and mining-input unit.

SHIR and ΣSHIR remain computational/display denominations unless a future
explicit architecture decision authorizes a different role.

2FUNC is the native blockchain coin.

Drika is the base internal value-ledger denomination.

Drik is the reference value unit.

---

# 5. Total 2FUNC Supply

The confirmed total-supply figure is:

14,441,417,005,600 2FUNC

Raw digit sequence:

14441417005600

This number must be preserved exactly. It must not be reformatted into a
different magnitude, rounded, or replaced with a guessed supply.

## 5.1 Supply expressed in Drika

At 5,000 Drika per 2FUNC:

14,441,417,005,600 × 5,000
= 72,207,085,028,000,000 Drika

Thus:

Total supply equivalent = 72,207,085,028,000,000 Drika

This is a denomination conversion, not a second supply of assets.

## 5.2 Supply cap

The total-supply figure is the overall supply constraint.

The issuance implementation must ensure that cumulative actual issuance
cannot exceed the approved cap.

Internal UVI calculations, reward entitlements, denomination conversions,
and settlement records must not independently create additional 2FUNC.

The issuance mechanism must validate authorization, available supply,
the applicable release stage, and duplicate-request protection before
minting new coins.

---

# 6. Ten-Stage Supply Release Plan

The confirmed release structure is ten stages.

Each stage must begin at least six months after the preceding supply stage.

The minimum interval is a constraint. It is not permission to issue a
stage automatically when six months have elapsed.

Each stage remains subject to its approved release conditions and the
remaining supply cap.

The following details are not yet established as final decisions:

- Exact start date of stage one.
- Exact dates of stages two through ten.
- Percentage or amount allocated to each stage.
- Whether stage sizes are equal or unequal.
- Stage-specific mining and release conditions.
- Governance authorization required for each stage.

These parameters must remain explicitly unresolved until approved.

No equal-stage distribution must be assumed merely because the plan has
ten stages.

No stage may issue more 2FUNC than its authorized allocation or the
remaining total supply permits.

---

# 7. Two Independent Calculation Paths

The architecture must preserve the distinction between value calculations
and positional calculations.

They may use shared infrastructure, but they are not the same calculation
and must not be applied twice to the same quantity.

## 7.1 Value calculation

Value calculations are based on the base value and the current 2FUNC price.

Their purpose is to determine the amount corresponding to a target value
under the approved valuation policy.

Let:

P_base_2FUNC = approved base/reference price of 2FUNC

P_current_2FUNC = approved current price of 2FUNC

Base_Amount = amount defined under the base-value rule

The conceptual amount adjustment is:

Adjusted_Amount
= Base_Amount × P_base_2FUNC / P_current_2FUNC

This formula applies where the objective is to preserve a fixed target
value while the 2FUNC price changes.

It must be implemented with explicit units, validated prices, and a
versioned policy. It must not be applied where its preconditions do not hold.

## 7.2 Positional calculation

Positional calculations determine the POINT assigned to a new eligible
operation while accounting for changes in the 2FUNC price.

The user's confirmed objective is fairness between earlier and later
participants: a new participant must not receive a greater value-derived
positional advantage merely because the current 2FUNC price has increased.

Let:

POINT_base_operation = base POINT amount for the operation

P_base_2FUNC = approved base/reference price

P_current_2FUNC = approved current 2FUNC price

The conceptual formula is:

POINT_operation
= POINT_base_operation
  × P_base_2FUNC
  / P_current_2FUNC

Examples, assuming valid positive prices and the same base operation:

- If the current price is 1× the base price, 100 base POINT gives 100 POINT.
- If the current price is 2× the base price, 100 base POINT gives 50 POINT.
- If the current price is 5× the base price, 100 base POINT gives 20 POINT.
- If the current price is 10× the base price, 100 base POINT gives 10 POINT.

These examples illustrate the ratio; they do not define every activity's
base POINT reward.

## 7.3 Historical POINT protection

A change in the current 2FUNC price must not automatically reduce previously
earned and recorded POINT.

The adjustment applies to new operations according to the approved
operation-time policy.

Historical activity records must remain auditable.

Corrections to historical records, if ever authorized, must be explicit,
versioned, and traceable. They must not occur as a hidden side effect of
a price update.

## 7.4 No double adjustment

Value calculation and positional calculation must have distinct inputs,
outputs, and policy identifiers.

If an amount has already been adjusted by a given policy, downstream
processing must not unknowingly apply the same adjustment again.

A price adjustment in the positional path must not be silently repeated
inside the value-settlement path.

---

# 8. Base Price and Current Price Governance

The base/reference price is the stable comparison reference for the
applicable calculation policy.

The current 2FUNC price is the period-specific input used for a new
calculation.

The system must preserve:

- Base-price value and denomination.
- Current-price value and denomination.
- Price source.
- Observation timestamp.
- Applicable settlement period.
- Policy version.
- Calculation result identifier.
- Any authorization or correction record.

A calculation must not proceed with an invalid, missing, non-positive,
or denomination-incompatible price.

The official price source, source aggregation method, manipulation
protections, and correction procedure require explicit production policy.

A price update must not rewrite previously finalized settlement periods.

---

# 9. Mining and Activity Reward Flow

The conceptual activity-to-mining flow is:

Activity
→ Activity validation
→ POINT calculation
→ Eligibility and reward filters
→ UVI value computation
→ Authorized 2FUNC issuance process
→ Ledger and/or blockchain records, as applicable

POINT is the activity and mining-input basis. It is not itself proof that
new 2FUNC has already been minted.

A calculated reward, approved entitlement, internal ledger credit, and
on-chain issuance must be represented as distinct states.

Mining eligibility does not bypass the total supply cap.

UVI must not mint on-chain coins merely because it calculates a reward or
settles an internal balance.

Any real issuance must pass through an explicitly authorized issuance
mechanism.

## 9.1 Activity validation

Activity rewards must use approved validation and anti-abuse policies.

The implementation should preserve evidence of the qualifying operation,
its calculated base POINT, any price adjustment, the policy version, and
the final result.

Duplicate activity events must not create duplicate rewards.

Invalid or rejected operations must not be rewarded as though they had
passed validation.

## 9.2 Reward filters

Previously discussed possibilities include platform activity, marketing
activity, and staking-related activity.

The following are not finalized universal percentages:

- Marketing share of 10–20%.
- Staking-related reward share of 5%.
- Any other activity-category allocation.

These must remain proposals or open parameters until approved.

They must not be encoded as immutable economic constants without a
documented decision.

---

# 10. Mining, Staking, and Validation Are Different

Mining/reward calculation, network staking, and validator participation
are distinct mechanisms.

Mining concerns qualifying activity, reward calculation, and authorized
issuance.

Staking concerns locking or committing existing assets under a defined
staking protocol.

Validator participation concerns network consensus and transaction
validation.

Staking an existing 2FUNC balance does not, by itself, increase the
total supply.

Transfers of already issued 2FUNC do not create new supply.

Rewards paid from an existing treasury or existing balance must be
distinguished from newly minted 2FUNC.

Any staking reward that creates new coins must be included in the
authorized issuance accounting and total supply cap.

## 10.1 Unconfirmed validator parameters

Previously discussed ideas included:

- Approximately 50 validators.
- A possible minimum stake of 1,000,000 2FUNC per validator.

These are not final approved network parameters.

Validator count, minimum stake, selection policy, slashing, uptime,
security requirements, decentralization, and governance controls require
a separate explicit approval before production deployment.

---

# 11. UVI Responsibilities

UVI is the value computation and settlement infrastructure.

Its responsibilities may include:

1. Receiving validated value-related events.
2. Applying approved valuation policies.
3. Applying the appropriate positional or value calculation.
4. Recording the relevant reference price and policy version.
5. Performing authorized denomination conversions.
6. Preparing settlement results.
7. Recording internal ledger entries.
8. Enforcing idempotency.
9. Publishing appropriate events.
10. Providing an auditable calculation history.

UVI must not silently assume the authority to change economic policy,
override governance, bypass the supply cap, or mint blockchain coins.

Policy authorization and final economic rules remain governed by the
appropriate approved authority.

---

# 12. Daily Price Reference and Settlement Schedule

The confirmed daily schedule is:

## 12.1 At 22:30

UVI records the last valid 2FUNC price/reference index for the settlement
period and fixes that reference for the period.

The selected reference must be preserved with its timestamp, source,
denomination, and policy version.

## 12.2 From 22:30 to 23:30

Personal settlement is available to the user.

The user may select an eligible settlement denomination from:

- Drika
- SHIR
- ΣSHIR
- 2FUNC

Drik is not a direct selectable destination in this personal settlement
window.

The selected denomination must be converted using the approved ratios
and applicable settlement policy.

## 12.3 From 23:30 to 24:00

Personal settlement is locked for the closing period.

UVI automatically settles the remaining eligible unsettled amount into
Drika, according to the applicable policy.

The automatic process must not settle the same entitlement twice.

## 12.4 At 24:00

The previous daily period closes and the next daily period begins.

The system must prevent a period from being accidentally skipped or
settled twice.

## 12.5 Timezone

The official production timezone has not yet been finalized.

The implementation must not silently assume that the device's local
timezone is the official settlement timezone.

Before production, the timezone must be explicitly configured, documented,
and used consistently by the scheduler, backend, ledger, and audit records.

## 12.6 Price fixing

The reference price fixed for a settlement period remains unchanged for
that finalized period.

Later market-price changes must not silently recalculate an already
finalized settlement.

An authorized correction must be represented as an explicit correction
event with a traceable reason and policy.

---

# 13. Settlement Records and Internal Balances

Every settlement record should contain, at minimum:

- Unique settlement identifier.
- User or account identifier.
- Settlement period identifier.
- Source entitlement or event identifier.
- Amount before conversion.
- Source denomination.
- Destination denomination.
- Applicable conversion ratio.
- Base and current price references, where applicable.
- Policy version.
- Calculation timestamp.
- Settlement timestamp.
- Result status.
- Idempotency key.
- Ledger entry identifier.
- Correction reference, if applicable.

The internal balance update follows the conceptual rule:

new_internal_balance
= previous_internal_balance + settled_amount

The implementation must use atomic ledger operations and prevent concurrent
or duplicate settlement from crediting the same entitlement multiple times.

A displayed converted amount must not be treated as an additional asset
if it is merely another denomination of the same underlying value.

---

# 14. Internal Balance Versus On-Chain Balance

The system must distinguish the following states.

## 14.1 Unsettled reward entitlement

A calculated or approved amount that has not yet been finalized as an
available internal balance.

## 14.2 Settled internal balance

An amount recorded in the ecosystem's internal value ledger and available
for permitted internal use.

An internal balance does not, by itself, prove that an equivalent amount
exists in a personal blockchain wallet.

## 14.3 Reserved withdrawal amount

An internal amount reserved for a pending withdrawal.

It must not remain simultaneously available for ordinary spending or a
second withdrawal.

## 14.4 Confirmed on-chain balance

An amount supported by the authoritative blockchain state and the
required confirmation policy.

## 14.5 Actual issued 2FUNC

The amount of native 2FUNC actually issued under the blockchain's
authorized issuance rules.

An internal conversion, settlement, or display operation must not
automatically create additional issued 2FUNC.

---

# 15. Internal Use, Withdrawal, and Exchange Flow

The intended user-facing flow is:

Validated activity
→ POINT history
→ UVI calculation
→ Settlement
→ Internal value ledger/profile
→ Internal spending OR withdrawal request

For withdrawal:

Withdrawal request
→ Balance and policy validation
→ Reserve the requested amount
→ Calculate and disclose fees
→ Authorize the network transfer
→ Submit blockchain transaction
→ Track transaction status and confirmations
→ Finalize debit after successful transfer
→ Update the withdrawal record

On a valid failure, the reservation must be released or reversed according
to the defined failure policy.

A withdrawal must not debit the same amount twice.

A pending or failed blockchain transfer must not be presented as a
confirmed successful transfer.

The system must record transaction identifiers, status transitions,
fees, timestamps, and relevant error/correction information.

## 15.1 Gas fees

Blockchain gas fees must use the configured blockchain fee mechanism
and the applicable Drika-based accounting representation.

The implementation must distinguish the accounting denomination from
the actual asset required by the network to pay fees.

If the blockchain requires a native coin for gas, the fee-payment mechanism
must ensure that the required on-chain asset is available.

Paying a network fee does not guarantee that an asset can be sold or
converted into external money.

## 15.2 Exchange liquidity

A user may be able to transfer 2FUNC to the Toofan Exchange or another
exchange that supports the asset and relevant market.

Actual sale or external liquidity requires market support, an available
trading pair, and a counterparty or sufficient market liquidity.

The architecture must not promise external liquidity merely because
a withdrawal or blockchain transfer is technically possible.

---

# 16. One Value Ledger and Exchange Accounting

The internal value ledger uses Drika as its base accounting denomination.

The ledger may support multiple approved denominations for display,
calculation, and settlement.

The ledger must not duplicate the same underlying value as independent
assets merely because it is displayed in different denominations.

Debit and credit entries must be reconcilable in the canonical accounting
denomination using the applicable approved conversion rules.

The exchange must distinguish:

- Internal ledger accounting.
- User-selected denomination.
- Available balance.
- Reserved balance.
- Blockchain deposit.
- Blockchain withdrawal.
- Actual trade execution.
- Trading fees.
- Network fees.
- Settlement and reconciliation records.

2FUNC is the native coin in the blockchain architecture.

SHIR and ΣSHIR must not be assumed to have separate blockchain issuance
or independent on-chain contracts without a separately approved design.

Drik is a reference unit and must not be confused with Drika.

---

# 17. Blockchain Issuance and Consensus Boundaries

The blockchain is the authoritative source for actual on-chain 2FUNC issuance,
ownership, transfers, and consensus-confirmed transaction state.

The internal database is the source of truth for the internal records
managed by the relevant 2FUN-OS services.

These authorities must not be confused.

The blockchain issuance mechanism must enforce the approved supply cap.

UVI may calculate an amount or produce an approved settlement record, but
the blockchain issuance process must independently verify its authorization.

Internal settlement must never be treated as proof of on-chain minting.

Blockchain transfers must be reconciled with internal accounting through
traceable transaction identifiers and explicit status transitions.

The Toofan blockchain's final consensus protocol, security model, validator
economics, and any temporary dependence on another blockchain require
their own approved technical design. No unapproved consensus choice is
declared final by this snapshot.

---

# 18. Data Integrity, Idempotency, and Auditability

All economic operations must be designed to be traceable and resistant
to duplication.

The implementation must address:

- Duplicate event delivery.
- Repeated settlement jobs.
- Concurrent balance changes.
- Repeated withdrawal requests.
- Interrupted processing.
- Blockchain submission failures.
- Delayed confirmations.
- Price-source failures.
- Period-boundary errors.
- Unauthorized issuance attempts.
- Reconciliation differences.

Each economically meaningful operation must have a stable identifier
and a recorded status.

Corrections must be explicit and auditable.

Historical economic records must not be silently rewritten or deleted.

Where a record needs correction, preserve the original record and add an
authorized correction or compensating entry.

Use the principle:

ARCHIVE, NEVER DELETE.

---

# 19. Runtime and Persistence Boundaries

For relevant 2FUN-OS components, SQLite is the runtime source of truth
for the internal data those components own.

JSON may be used for configuration, snapshots, and explicitly defined
historical or export artifacts, but must not silently replace the
authoritative runtime ledger.

The blockchain is authoritative for actual on-chain 2FUNC state.

The system must define ownership boundaries between:

- Activity and POINT history.
- UVI calculation records.
- Internal value ledger.
- Settlement records.
- Withdrawal records.
- Exchange records.
- Blockchain issuance records.
- Blockchain transfer and confirmation records.

A single operation must not be independently credited by multiple services
without an explicit accounting and reconciliation rule.

Event-driven integration must preserve event identity, ownership,
authorization, and idempotency.

---

# 20. Security and Governance Constraints

Economic calculations must follow approved, versioned policies.

The implementation must not allow a game, mobile client, or untrusted
activity source to independently authorize native coin issuance.

Client-submitted values must be validated by the authoritative service.

The following actions require explicit authorization and audit records:

- Changing canonical conversion ratios.
- Changing the total supply cap.
- Authorizing a release stage.
- Changing mining reward policy.
- Changing the reference-price policy.
- Changing settlement rules.
- Changing issuance permissions.
- Changing validator or consensus parameters.
- Performing exceptional corrections to finalized records.

AI or recommendation systems may advise, calculate, or identify anomalies,
but must not silently override the approved governance and authorization
mechanisms.

---

# 21. Confirmed Decisions and Unresolved Parameters

## 21.1 Confirmed decisions

The following are recorded as confirmed architectural decisions:

1. 2FUN is the ecosystem name.
2. 2FUNC is the intended native blockchain coin.
3. UVI is the value computation infrastructure, not the economic authority
   and not an unrestricted minting engine.
4. POINT is the activity-point and mining-input basis.
5. SHIR and ΣSHIR are computational/display denominations, not automatically
   separate coins.
6. Drika is the base value-ledger accounting denomination.
7. Drik is the reference value unit and is distinct from Drika.
8. 4 POINT = 1 Drika.
9. 1,000 POINT = 1 SHIR.
10. 10 SHIR = 1 ΣSHIR.
11. 2 ΣSHIR = 1 2FUNC.
12. 1 2FUNC = 20,000 POINT.
13. 1 2FUNC = 5,000 Drika.
14. 1 Drik = 2,000,000 2FUNC.
15. Total supply = 14,441,417,005,600 2FUNC.
16. Supply release is structured in ten stages, with at least six months
    between successive stages.
17. Value calculations and positional calculations are independent paths.
18. Positional POINT adjustment applies to new eligible operations and
    must not automatically reduce historical POINT.
19. UVI settlement must not itself mint on-chain 2FUNC.
20. The daily reference-price and settlement schedule is 22:30, 23:30,
    and midnight as specified in this document.
21. Internal balances, reserved withdrawals, and confirmed on-chain balances
    are different states.
22. The system must preserve audit history and follow Archive, Never Delete.

## 21.2 Unresolved parameters

The following must not be represented as finalized without explicit approval:

1. Official settlement timezone.
2. Exact date of the first supply-release stage.
3. Exact dates and amounts of all ten stages.
4. Percentage allocation for each release stage.
5. Final mining reward curve and difficulty policy.
6. Final activity-category reward percentages.
7. Final marketing allocation, including the previously discussed
   10–20% proposal.
8. Final staking-related reward allocation, including the previously
   discussed 5% proposal.
9. Final validator count.
10. Final validator minimum stake, including the previously discussed
    1,000,000 2FUNC proposal.
11. Final validator selection, slashing, and consensus rules.
12. Final decimal precision and smallest divisible on-chain 2FUNC unit.
13. Whether a proposed smallest unit based on one-millionth of POINT
    should be adopted.
14. Final authoritative market-price source and aggregation method.
15. Production withdrawal limits, network-fee policy, and confirmation
    thresholds.
16. Any initial allocation, premine, or genesis distribution not explicitly
    approved in a separate decision.

A previous suggestion is not a confirmed decision merely because it
appeared in a design discussion.

---

# 22. Implementation Invariants

The implementation must preserve these invariants:

- Total issued 2FUNC must never exceed the authorized supply cap.
- Internal settlement must not silently mint 2FUNC.
- One activity event must not generate duplicate POINT rewards.
- One settlement entitlement must not be credited twice.
- A reserved withdrawal amount must not remain freely spendable.
- A failed withdrawal must follow an explicit release/reversal policy.
- An internal balance must not be presented as a confirmed on-chain balance.
- Drik and Drika must never be silently conflated.
- The conversion ratios must be applied with explicit denominations.
- Value and positional adjustments must not be accidentally duplicated.
- Historical POINT must not be automatically reduced when the price changes.
- A finalized daily settlement must use its fixed reference price.
- A period must not be settled twice or silently skipped.
- All issuance and settlement operations must be auditable.
- Historical records must be preserved.
- Unresolved parameters must not become production constants without approval.

---

# 23. Change Management and Versioning

This snapshot is version 1.0.

Any change to a canonical ratio, supply cap, release schedule, settlement
schedule, valuation rule, or issuance authority must be documented in a
new version or an explicit versioned amendment.

A new version must identify:

- The changed rule.
- The reason for the change.
- The previous value.
- The new value.
- The approval authority.
- The effective date.
- The compatibility and migration requirements.
- The impact on historical records.
- The tests and evidence required for implementation.

Do not overwrite historical architecture snapshots without preserving them.

Use:

ARCHIVE, NEVER DELETE.

---

# 24. Canonical Summary

2FUN is the ecosystem.

2FUNC is its intended native blockchain coin.

UVI computes and settles value under approved rules.

POINT represents activity and provides the mining-input basis.

SHIR and ΣSHIR are computational/display denominations.

Drika is the base internal value-ledger denomination.

Drik is the reference value unit.

The confirmed ratios are:

4 POINT = 1 Drika
1,000 POINT = 1 SHIR
10 SHIR = 1 ΣSHIR
2 ΣSHIR = 1 2FUNC
1 2FUNC = 20,000 POINT
1 2FUNC = 5,000 Drika
1 Drik = 2,000,000 2FUNC

The total 2FUNC supply is:

14,441,417,005,600 2FUNC

Supply release uses ten stages separated by at least six months.

Value calculation and positional calculation are separate.

New-operation POINT amounts are adjusted according to the approved
base/current 2FUNC price ratio to preserve the intended positional fairness.

Daily settlement uses the 22:30 price reference, permits personal settlement
until 23:30, and automatically settles remaining eligible amounts to Drika
between 23:30 and midnight.

UVI settlement does not itself mint on-chain coins.

Internal ledger balances, reserved withdrawals, and on-chain balances remain
distinct.

All unresolved parameters must remain explicitly unresolved until approved.

ARCHIVE, NEVER DELETE.

---

END OF SNAPSHOT
