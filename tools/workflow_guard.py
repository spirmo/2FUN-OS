#!/usr/bin/env python3
"""Read-only workflow control for the 2FUN project."""

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MISSION_FILE = ROOT / "PROJECT_MISSION.md"
STATE_FILE = ROOT / "WORKFLOW_STATE.json"
HISTORY_FILE = ROOT / "WORKFLOW_HISTORY.jsonl"
CATALOG_FILE = ROOT / "MISSION_CATALOG.json"

AD001_SCOPE_FIELDS = (
    "id", "title", "description", "stage_id",
    "priority", "depends_on", "required",
)
AD001_REMEDIATION_ID = "NATIVE_LEDGER_AD001"


def load_state():
    with STATE_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def load_catalog():
    with CATALOG_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def load_history():
    events = []
    with HISTORY_FILE.open(encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid history JSON at line {number}: {exc}"
                ) from exc
    return events


def verify():
    errors = []

    for path in (MISSION_FILE, STATE_FILE, HISTORY_FILE, CATALOG_FILE):
        if not path.is_file():
            errors.append(f"Missing required file: {path.name}")

    if errors:
        return errors, None, []

    try:
        state = load_state()
        events = load_history()
        catalog = load_catalog()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot read workflow data: {exc}")
        return errors, None, []

    mission = state.get("active_mission", {})
    catalog_missions = catalog.get("missions", [])
    catalog_active_id = catalog.get("active_mission_id")
    catalog_active = next(
        (item for item in catalog_missions
         if str(item.get("id")) == str(catalog_active_id)),
        None,
    )

    if str(catalog_active_id) != str(mission.get("id")):
        errors.append("Catalog active mission ID does not match workflow state.")
    if catalog_active is None:
        errors.append("Mission is missing from mission catalog.")

    if catalog_active is not None:
        catalog_stages = catalog_active.get("stages", [])
    else:
        catalog_stages = []

    if not any(
        isinstance(event, dict)
        and event.get("event") == "MISSION_BASELINE_APPROVED"
        and str(event.get("mission_id")) == str(mission.get("id"))
        for event in events
    ):
        errors.append("Mission baseline approval event is missing.")

    try:
        _validate_ad001_scope_freeze(events, mission.get("id"))
    except ValueError as exc:
        errors.append(f"AD001 scope freeze invalid: {exc}")

    if not MISSION_FILE.read_text(encoding="utf-8").strip():
        errors.append("Mission document is empty.")

    status = mission.get("status")
    current_stage_id = mission.get("current_stage")

    if status == "ACTIVE":
        if catalog_active is None or catalog_active.get("status") != "ACTIVE":
            errors.append("Catalog active mission status is not ACTIVE.")

        if mission.get("closure_approved") is not False:
            errors.append("Unexpected mission closure approval state.")

        current_matches = [
            item for item in catalog_stages
            if isinstance(item, dict) and item.get("id") == current_stage_id
        ]
        active_stage_ids = [
            item.get("id") for item in catalog_stages
            if isinstance(item, dict) and item.get("status") == "ACTIVE"
        ]

        if len(current_matches) != 1 or current_matches[0].get("status") != "ACTIVE":
            errors.append("Workflow current stage is missing, ambiguous, or not ACTIVE.")
        if active_stage_ids != [current_stage_id]:
            errors.append("Workflow catalog must have exactly one ACTIVE stage matching current stage.")

        technical_plan = (
            catalog_active.get("technical_stage_plan")
            if isinstance(catalog_active, dict) else None
        )
        if isinstance(technical_plan, dict) and technical_plan.get("status") == "APPROVED":
            try:
                plan_stages = _validate_technical_stage_plan(technical_plan.get("stages"))
            except ValueError as exc:
                errors.append(f"Approved technical plan is invalid: {exc}")
            else:
                for plan_stage in plan_stages:
                    matches = [
                        item for item in catalog_stages
                        if isinstance(item, dict) and item.get("id") == plan_stage["id"]
                    ]
                    expected = next(
                        (item.get("status") for item in technical_plan["stages"]
                         if isinstance(item, dict) and item.get("id") == plan_stage["id"]),
                        None,
                    )
                    if len(matches) != 1:
                        errors.append(
                            f"Approved technical plan stage is missing or ambiguous: {plan_stage['id']}"
                        )
                    elif matches[0].get("status") != expected:
                        errors.append(f"Technical plan stage status mismatch: {plan_stage['id']}")

        action = state.get("next_action")
        expected_action_id = (
            "BUILD_EVIDENCE_BASED_TECHNICAL_STAGE_PLAN"
            if current_stage_id == "MISSION_TECHNICAL_PLAN"
            else current_stage_id
        )
        if not isinstance(action, dict) or action.get("id") != expected_action_id:
            errors.append("Next action does not match the current workflow stage.")

    elif status == "CLOSED":
        final_id = "FINAL_ASSESSMENT_MISSION_APPROVAL"
        if catalog_active is None or catalog_active.get("status") != "CLOSED":
            errors.append("Closed mission catalog status is invalid.")
        if mission.get("closure_approved") is not True:
            errors.append("Closed mission lacks explicit closure approval.")
        if mission.get("acceptance_criteria", {}).get("user_closure_approval") != "APPROVED":
            errors.append("User closure approval is not recorded.")

        if any(
            isinstance(item, dict) and item.get("status") == "ACTIVE"
            for item in catalog_stages
        ):
            errors.append("Closed mission still contains an ACTIVE stage.")

        final_matches = [
            item for item in catalog_stages
            if isinstance(item, dict) and item.get("id") == final_id
        ]
        if len(final_matches) != 1 or final_matches[0].get("status") != "COMPLETED":
            errors.append("Final assessment stage is not COMPLETED.")

        criteria_keys = {
            "core_components_implemented",
            "central_uvi_and_database_integration",
            "value_calculations_and_transaction_records",
            "idempotency_and_duplicate_handling",
            "approved_supply_and_release_rules",
            "relevant_tests",
            "documentation_and_release_readiness",
        }
        criteria = mission.get("acceptance_criteria", {})
        if not isinstance(criteria, dict):
            errors.append("Mission acceptance criteria are invalid.")
        else:
            if set(criteria) != criteria_keys | {"user_closure_approval"}:
                errors.append("Mission acceptance criteria keys are invalid.")
            if any(criteria.get(key) != "VERIFIED" for key in criteria_keys):
                errors.append("Not all mission acceptance criteria are VERIFIED.")

        close_events = [
            event for event in events
            if isinstance(event, dict)
            and event.get("event") == "MISSION_CLOSED"
            and str(event.get("mission_id")) == str(mission.get("id"))
        ]
        if len(close_events) != 1:
            errors.append("Exactly one valid MISSION_CLOSED event is required.")
        else:
            close_event = close_events[0]
            if not str(close_event.get("approval_text", "")).strip():
                errors.append("Mission closure event has no approval text.")
            if close_event.get("scope_note") != (
                "Mission 1 technical closure only; not public deployment approval."
            ):
                errors.append("Mission closure scope note is missing or invalid.")

        stage_events = [
            event for event in events
            if isinstance(event, dict)
            and event.get("event") == "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED"
            and str(event.get("mission_id")) == str(mission.get("id"))
            and event.get("stage_id") == final_id
        ]
        if len(stage_events) != 1:
            errors.append("Final stage evidence event is missing or duplicated.")
        else:
            stage_def = final_matches[0] if len(final_matches) == 1 else {}
            expected = stage_def.get("acceptance", [])
            evidence = stage_events[0].get("acceptance_evidence")
            if (
                not isinstance(evidence, list)
                or len(evidence) != len(expected)
                or any(
                    not isinstance(item, dict)
                    or item.get("criterion") != criterion
                    or not isinstance(item.get("evidence"), str)
                    or not item["evidence"].strip()
                    for criterion, item in zip(expected, evidence)
                )
            ):
                errors.append("Final stage acceptance evidence is invalid.")

        acceptance_events = [
            event for event in events
            if isinstance(event, dict)
            and event.get("event") == "MISSION_ACCEPTANCE_CRITERIA_RECORDED"
            and str(event.get("mission_id")) == str(mission.get("id"))
        ]
        if len(acceptance_events) != 1:
            errors.append("Mission acceptance criteria evidence is missing or duplicated.")
        else:
            recorded = acceptance_events[0].get("criteria", {})
            if set(recorded) != criteria_keys or any(
                not isinstance(recorded.get(key), dict)
                or recorded[key].get("status") != "VERIFIED"
                for key in criteria_keys
            ):
                errors.append("Recorded mission acceptance criteria are invalid.")

        technical_plan = (
            catalog_active.get("technical_stage_plan")
            if isinstance(catalog_active, dict) else None
        )
        if not isinstance(technical_plan, dict) or technical_plan.get("status") != "APPROVED":
            errors.append("Approved technical plan is missing.")
        else:
            try:
                plan_stages = _validate_technical_stage_plan(technical_plan.get("stages"))
                for item in plan_stages:
                    matches = [
                        stage for stage in catalog_stages
                        if isinstance(stage, dict) and stage.get("id") == item["id"]
                    ]
                    expected_status = next(
                        (stage.get("status") for stage in technical_plan["stages"]
                         if isinstance(stage, dict) and stage.get("id") == item["id"]),
                        None,
                    )
                    if len(matches) != 1 or matches[0].get("status") != expected_status:
                        errors.append(f"Closed technical plan stage mismatch: {item['id']}")
                    if expected_status != "COMPLETED":
                        errors.append(f"Technical plan stage is not completed: {item['id']}")
            except (ValueError, TypeError) as exc:
                errors.append(f"Closed technical plan is invalid: {exc}")

        action = state.get("next_action")
        if not isinstance(action, dict) or action.get("status") != "COMPLETED":
            errors.append("Closed mission next_action is not marked COMPLETED.")

    else:
        errors.append(f"Unsupported mission status: {status}")

    return errors, state, events


def command_close_mission(args):
    errors, state, events = verify()
    if errors:
        print("MISSION CLOSURE BLOCKED: workflow verification failed")
        for error in errors:
            print("BLOCKER:", error)
        return 1

    approval = (args.approval or "").strip()
    if not approval:
        print("MISSION CLOSURE BLOCKED: explicit approval text is required")
        return 1

    mission = state["active_mission"]
    mission_id = mission.get("id")
    final_id = "FINAL_ASSESSMENT_MISSION_APPROVAL"

    if (
        str(mission_id) != "1"
        or mission.get("status") != "ACTIVE"
        or mission.get("current_stage") != final_id
        or mission.get("closure_approved") is not False
    ):
        print("MISSION CLOSURE BLOCKED: mission is not in the approved final state")
        return 1

    criteria_keys = {
        "core_components_implemented",
        "central_uvi_and_database_integration",
        "value_calculations_and_transaction_records",
        "idempotency_and_duplicate_handling",
        "approved_supply_and_release_rules",
        "relevant_tests",
        "documentation_and_release_readiness",
    }
    criteria = mission.get("acceptance_criteria", {})
    if (
        not isinstance(criteria, dict)
        or set(criteria) != criteria_keys | {"user_closure_approval"}
        or any(criteria.get(key) != "VERIFIED" for key in criteria_keys)
        or criteria.get("user_closure_approval") != "PENDING"
    ):
        print("MISSION CLOSURE BLOCKED: acceptance criteria are incomplete")
        return 1

    catalog = load_catalog()
    catalog_mission = next(
        (item for item in catalog.get("missions", [])
         if str(item.get("id")) == str(mission_id)),
        None,
    )
    if not isinstance(catalog_mission, dict):
        print("MISSION CLOSURE BLOCKED: catalog mission is missing")
        return 1

    stages = catalog_mission.get("stages", [])
    final_matches = [
        item for item in stages
        if isinstance(item, dict) and item.get("id") == final_id
    ]
    if len(final_matches) != 1 or final_matches[0].get("status") != "ACTIVE":
        print("MISSION CLOSURE BLOCKED: final stage is not uniquely ACTIVE")
        return 1

    evidence_events = [
        event for event in events
        if isinstance(event, dict)
        and event.get("event") == "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED"
        and str(event.get("mission_id")) == str(mission_id)
        and event.get("stage_id") == final_id
    ]
    if len(evidence_events) != 1:
        print("MISSION CLOSURE BLOCKED: exactly one final-stage evidence event is required")
        return 1

    expected_evidence = final_matches[0].get("acceptance", [])
    evidence = evidence_events[0].get("acceptance_evidence")
    if (
        not isinstance(evidence, list)
        or len(evidence) != len(expected_evidence)
        or any(
            not isinstance(item, dict)
            or item.get("criterion") != criterion
            or not isinstance(item.get("evidence"), str)
            or not item["evidence"].strip()
            for criterion, item in zip(expected_evidence, evidence)
        )
    ):
        print("MISSION CLOSURE BLOCKED: final-stage evidence is incomplete")
        return 1

    criteria_events = [
        event for event in events
        if isinstance(event, dict)
        and event.get("event") == "MISSION_ACCEPTANCE_CRITERIA_RECORDED"
        and str(event.get("mission_id")) == str(mission_id)
    ]
    if len(criteria_events) != 1:
        print("MISSION CLOSURE BLOCKED: exactly one criteria record is required")
        return 1

    recorded = criteria_events[0].get("criteria", {})
    if set(recorded) != criteria_keys or any(
        not isinstance(recorded.get(key), dict)
        or recorded[key].get("status") != "VERIFIED"
        or not str(recorded[key].get("evidence", "")).strip()
        or not isinstance(recorded[key].get("sources"), list)
        or not recorded[key]["sources"]
        for key in criteria_keys
    ):
        print("MISSION CLOSURE BLOCKED: recorded criteria evidence is invalid")
        return 1

    remediation_records = _remediation_records(events, mission_id)
    blockers = [
        item for item in remediation_records.values()
        if item.get("stage_id") == final_id
        and item.get("required", True) is True
        and item.get("status") != "CLOSED"
    ]
    if blockers:
        print("MISSION CLOSURE BLOCKED: required final-stage remediation remains open")
        for item in blockers:
            print("BLOCKER:", item.get("id"), "|", item.get("status"))
        return 1

    try:
        original_history = HISTORY_FILE.read_bytes()
        if original_history and not original_history.endswith(b"\n"):
            print("MISSION CLOSURE BLOCKED: history has an incomplete final line")
            return 1

        updated_state = json.loads(json.dumps(state))
        updated_catalog = json.loads(json.dumps(catalog))
        updated_mission = updated_state["active_mission"]
        updated_catalog_mission = next(
            item for item in updated_catalog["missions"]
            if str(item.get("id")) == str(mission_id)
        )

        updated_mission["status"] = "CLOSED"
        updated_mission["closure_approved"] = True
        updated_mission["acceptance_criteria"]["user_closure_approval"] = "APPROVED"

        final_stage = next(
            item for item in updated_catalog_mission["stages"]
            if item.get("id") == final_id
        )
        final_stage["status"] = "COMPLETED"

        plan = updated_catalog_mission.get("technical_stage_plan")
        if not isinstance(plan, dict) or plan.get("status") != "APPROVED":
            print("MISSION CLOSURE BLOCKED: approved technical plan is missing")
            return 1
        for plan_stage in plan.get("stages", []):
            if isinstance(plan_stage, dict):
                plan_stage["status"] = "COMPLETED"

        updated_catalog_mission["status"] = "CLOSED"
        updated_state["next_action"] = {
            "id": final_id,
            "description": "Mission 1 closed with documented release limitations.",
            "status": "COMPLETED",
        }

        timestamp = datetime.now(timezone.utc).isoformat()
        history_events = [
            {
                "timestamp": timestamp,
                "event": "WORKFLOW_STAGE_ACCEPTED",
                "mission_id": mission_id,
                "stage_id": final_id,
                "stage_status": "COMPLETED",
                "approval": "USER_EXPLICIT_APPROVAL",
                "approval_text": approval,
            },
            {
                "timestamp": timestamp,
                "event": "MISSION_CLOSED",
                "mission_id": mission_id,
                "stage_id": final_id,
                "approval": "USER_EXPLICIT_APPROVAL",
                "approval_text": approval,
                "closure_evidence": "Seven acceptance criteria VERIFIED; final-stage evidence validated; required final-stage remediations closed.",
                "scope_note": "Mission 1 technical closure only; not public deployment approval.",
                "release_limitations": {
                    "public_deployment": "NOT_VERIFIED",
                    "telegram_authentication": "NOT_CONFIGURED",
                    "production_outbox_destination": "DEFERRED",
                    "price_validity_interval_source": "DEFERRED",
                    "independent_valuation_authenticity": "NOT_VERIFIED",
                    "local_api_health": "VERIFIED_HTTP_200",
                },
                "mission_status": "CLOSED",
                "closure_approved": True,
            },
        ]

        updated_history = original_history + "".join(
            json.dumps(event, ensure_ascii=False) + "\n"
            for event in history_events
        ).encode("utf-8")

        _write_files_transactionally({
            HISTORY_FILE: updated_history,
            CATALOG_FILE: (
                json.dumps(updated_catalog, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
            STATE_FILE: (
                json.dumps(updated_state, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
        })

    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
        print(f"MISSION CLOSURE FAILED: {exc}")
        return 1

    print("MISSION CLOSURE: SUCCESS")
    print("MISSION STATUS: CLOSED")
    print("USER CLOSURE APPROVAL: APPROVED")
    print("PUBLIC DEPLOYMENT: NOT VERIFIED")
    print("DEFERRED ITEMS: PRESERVED")
    return 0


    errors = []

    for path in (MISSION_FILE, STATE_FILE, HISTORY_FILE, CATALOG_FILE):
        if not path.is_file():
            errors.append(f"Missing required file: {path.name}")

    if errors:
        return errors, None, []

    try:
        state = load_state()
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot read workflow state: {exc}")
        return errors, None, []

    try:
        events = load_history()
    except (OSError, ValueError) as exc:
        errors.append(f"Cannot read workflow history: {exc}")
        return errors, state, []

    try:
        catalog = load_catalog()
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot read mission catalog: {exc}")
        return errors, state, events

    mission = state.get("active_mission", {})
    catalog_missions = catalog.get("missions", [])
    catalog_active_id = catalog.get("active_mission_id")
    catalog_active = next(
        (item for item in catalog_missions
         if str(item.get("id")) == str(catalog_active_id)),
        None,
    )
    if str(catalog_active_id) != str(mission.get("id")):
        errors.append("Catalog active mission ID does not match workflow state.")
    if catalog_active is None:
        errors.append("Active mission is missing from mission catalog.")
    elif catalog_active.get("status") != "ACTIVE":
        errors.append("Catalog active mission status is not ACTIVE.")
    if mission.get("status") != "ACTIVE":
        errors.append("Active mission status is not ACTIVE.")

    catalog_stages = (
        catalog_active.get("stages", [])
        if isinstance(catalog_active, dict) else []
    )
    current_stage_id = mission.get("current_stage")
    current_matches = [
        item for item in catalog_stages
        if isinstance(item, dict) and item.get("id") == current_stage_id
    ]
    active_stage_ids = [
        item.get("id") for item in catalog_stages
        if isinstance(item, dict) and item.get("status") == "ACTIVE"
    ]
    if len(current_matches) != 1 or current_matches[0].get("status") != "ACTIVE":
        errors.append("Workflow current stage is missing, ambiguous, or not ACTIVE.")
    if active_stage_ids != [current_stage_id]:
        errors.append("Workflow catalog must have exactly one ACTIVE stage matching current stage.")

    technical_plan = (
        catalog_active.get("technical_stage_plan")
        if isinstance(catalog_active, dict) else None
    )
    if isinstance(technical_plan, dict) and technical_plan.get("status") == "APPROVED":
        try:
            plan_stages = _validate_technical_stage_plan(
                technical_plan.get("stages")
            )
        except ValueError as exc:
            errors.append(f"Approved technical plan is invalid: {exc}")
        else:
            for plan_stage in plan_stages:
                stage_id = plan_stage["id"]
                matches = [
                    item for item in catalog_stages
                    if isinstance(item, dict) and item.get("id") == stage_id
                ]
                if len(matches) != 1:
                    errors.append(
                        f"Approved technical plan stage is missing or ambiguous: {stage_id}"
                    )
                elif matches[0].get("status") != next(
                    (
                        item.get("status")
                        for item in technical_plan["stages"]
                        if isinstance(item, dict) and item.get("id") == stage_id
                    ),
                    None,
                ):
                    errors.append(
                        f"Technical plan stage status mismatch: {stage_id}"
                    )

    action = state.get("next_action")
    expected_action_id = (
        "BUILD_EVIDENCE_BASED_TECHNICAL_STAGE_PLAN"
        if current_stage_id == "MISSION_TECHNICAL_PLAN"
        else current_stage_id
    )
    if not isinstance(action, dict) or action.get("id") != expected_action_id:
        errors.append("Next action does not match the current workflow stage.")

    if mission.get("closure_approved") is not False:
        errors.append("Unexpected mission closure approval state.")

    if not any(
        event.get("event") == "MISSION_BASELINE_APPROVED"
        and event.get("mission_id") == mission.get("id")
        for event in events
    ):
        errors.append("Mission baseline approval event is missing.")

    try:
        _validate_ad001_scope_freeze(events, mission.get("id"))
    except ValueError as exc:
        errors.append(f"AD001 scope freeze invalid: {exc}")

    if not MISSION_FILE.read_text(encoding="utf-8").strip():
        errors.append("Mission document is empty.")

    return errors, state, events


def command_status(_args):
    errors, state, events = verify()
    if state is None:
        print("WORKFLOW STATUS: INVALID")
        for error in errors:
            print("ERROR:", error)
        return 1

    mission = state["active_mission"]
    print("PROJECT:", state.get("project"))
    print("MISSION:", mission.get("id"), "-", mission.get("title"))
    print("STATUS:", mission.get("status"))
    print("CURRENT STAGE:", mission.get("current_stage"))
    print("CLOSURE APPROVED:", mission.get("closure_approved"))
    print("HISTORY EVENTS:", len(events))
    print("ACCEPTANCE CRITERIA:")

    for name, status in mission.get("acceptance_criteria", {}).items():
        print(f"  {name}: {status}")

    print("WORKFLOW CHECK:", "FAILED" if errors else "OK")
    for error in errors:
        print("ERROR:", error)

    return 1 if errors else 0


def command_next(_args):
    errors, state, _events = verify()
    if errors or state is None:
        print("NEXT ACTION: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    action = state.get("next_action", {})
    print("ACTIVE MISSION:", state["active_mission"].get("id"))
    print("CURRENT STAGE:", state["active_mission"].get("current_stage"))
    print("NEXT ACTION:", action.get("id"))
    print("DESCRIPTION:", action.get("description"))
    print("ACTION STATUS:", action.get("status"))
    return 0


def command_history(_args):
    errors, _state, events = verify()
    if errors:
        print("HISTORY CHECK: FAILED")
        for error in errors:
            print("ERROR:", error)
        return 1

    for index, event in enumerate(events, 1):
        print(
            f"{index}. {event.get('timestamp', 'NO_TIMESTAMP')} | "
            f"{event.get('event', 'UNKNOWN_EVENT')} | "
            f"mission={event.get('mission_id', 'UNKNOWN')}"
        )

    print("TOTAL EVENTS:", len(events))
    return 0


def command_missions(_args):
    errors, state, _events = verify()
    if errors or state is None:
        print("MISSION CATALOG: INVALID")
        for error in errors:
            print("ERROR:", error)
        return 1

    catalog = load_catalog()
    print("PROJECT:", catalog.get("project"))
    print("ACTIVE MISSION ID:", catalog.get("active_mission_id"))
    print("MISSIONS:")
    for mission in catalog.get("missions", []):
        marker = " [ACTIVE]" if str(mission.get("id")) == str(catalog.get("active_mission_id")) else ""
        print(f"  {mission.get(chr(105)+chr(100))}: {mission.get(chr(116)+chr(105)+chr(116)+chr(108)+chr(101))} | "
              f"status={mission.get(chr(115)+chr(116)+chr(97)+chr(116)+chr(117)+chr(115))}{marker}")
    return 0


def command_show_mission(args):
    errors, state, _events = verify()
    if errors or state is None:
        print("MISSION LOOKUP: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    catalog = load_catalog()
    mission = next(
        (item for item in catalog.get("missions", [])
         if str(item.get("id")) == str(args.mission_id)),
        None,
    )
    if mission is None:
        print(f"MISSION NOT FOUND: {args.mission_id}")
        return 1
    print(json.dumps(mission, ensure_ascii=False, indent=2))
    return 0





ACCEPTANCE_CRITERIA_KEYS = (
    "core_components_implemented",
    "central_uvi_and_database_integration",
    "value_calculations_and_transaction_records",
    "idempotency_and_duplicate_handling",
    "approved_supply_and_release_rules",
    "relevant_tests",
    "documentation_and_release_readiness",
)


def command_record_acceptance_criteria(args):
    errors, state, events = verify()
    if errors or state is None:
        print("ACCEPTANCE CRITERIA RECORDING: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    mission = state.get("active_mission", {})
    if (
        str(mission.get("id")) != "1"
        or mission.get("status") != "ACTIVE"
        or mission.get("current_stage") != "FINAL_ASSESSMENT_MISSION_APPROVAL"
        or mission.get("closure_approved") is not False
    ):
        print("ACCEPTANCE CRITERIA RECORDING: mission state is not eligible")
        return 1

    if any(
        isinstance(event, dict)
        and event.get("event") == "MISSION_ACCEPTANCE_CRITERIA_RECORDED"
        and str(event.get("mission_id")) == "1"
        for event in events
    ):
        print("ACCEPTANCE CRITERIA RECORDING: already recorded; update not allowed")
        return 1

    try:
        submitted = json.loads(args.criteria)
    except (json.JSONDecodeError, TypeError) as exc:
        print(f"INVALID CRITERIA JSON: {exc}")
        return 1

    if not isinstance(submitted, dict) or set(submitted) != set(ACCEPTANCE_CRITERIA_KEYS):
        print("INVALID CRITERIA: exactly the seven approved criterion keys are required")
        return 1

    current = mission.get("acceptance_criteria")
    if not isinstance(current, dict):
        print("INVALID STATE: acceptance_criteria must be an object")
        return 1

    if set(current) != set(ACCEPTANCE_CRITERIA_KEYS) | {"user_closure_approval"}:
        print("INVALID STATE: unexpected acceptance criteria structure")
        return 1

    if current.get("user_closure_approval") != "PENDING":
        print("BLOCKED: user closure approval must remain PENDING")
        return 1

    recorded = {}
    for key in ACCEPTANCE_CRITERIA_KEYS:
        item = submitted[key]
        if not isinstance(item, dict):
            print(f"INVALID CRITERION: {key} must be an object")
            return 1

        status = item.get("status")
        evidence = item.get("evidence")
        sources = item.get("sources")

        if status not in ("VERIFIED", "UNKNOWN"):
            print(f"INVALID STATUS: {key} must be VERIFIED or UNKNOWN")
            return 1
        if not isinstance(evidence, str) or not evidence.strip():
            print(f"INVALID EVIDENCE: {key} requires non-empty evidence")
            return 1
        if not isinstance(sources, list) or not sources:
            print(f"INVALID SOURCES: {key} requires at least one history reference")
            return 1

        validated_sources = []
        for source in sources:
            if not isinstance(source, dict):
                print(f"INVALID SOURCE: {key} contains a non-object reference")
                return 1

            event_name = source.get("event")
            timestamp = source.get("timestamp")
            stage_id = source.get("stage_id")
            remediation_id = source.get("remediation_id")

            common_valid = all(
                isinstance(value, str) and value.strip()
                for value in (event_name, timestamp)
            )
            stage_valid = (
                isinstance(stage_id, str)
                and bool(stage_id.strip())
                and remediation_id is None
            )
            remediation_valid = (
                isinstance(remediation_id, str)
                and bool(remediation_id.strip())
                and stage_id is None
            )

            if not common_valid or not (stage_valid or remediation_valid):
                print(
                    f"INVALID SOURCE: {key} requires event, timestamp, "
                    "and exactly one of stage_id or remediation_id"
                )
                return 1

            identity_field = "stage_id" if stage_valid else "remediation_id"
            identity_value = stage_id if stage_valid else remediation_id

            matches = [
                event for event in events
                if isinstance(event, dict)
                and event.get("event") == event_name
                and event.get("timestamp") == timestamp
                and event.get(identity_field) == identity_value
                and str(event.get("mission_id")) == "1"
            ]
            if len(matches) != 1:
                print(
                    f"INVALID SOURCE: {key} reference does not match "
                    "exactly one history event"
                )
                return 1

            validated_source = {
                "event": event_name,
                "timestamp": timestamp,
                identity_field: identity_value,
            }
            validated_sources.append(validated_source)

        recorded[key] = {
            "status": status,
            "evidence": evidence.strip(),
            "sources": validated_sources,
        }

    try:
        original_state = STATE_FILE.read_bytes()
        original_history = HISTORY_FILE.read_bytes()
        if original_history and not original_history.endswith(b"\n"):
            print("ACCEPTANCE CRITERIA RECORDING: history has an incomplete final line")
            return 1

        updated_state = json.loads(original_state.decode("utf-8"))
        updated_mission = updated_state["active_mission"]
        updated_mission["acceptance_criteria"].update({
            key: recorded[key]["status"] for key in ACCEPTANCE_CRITERIA_KEYS
        })

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "MISSION_ACCEPTANCE_CRITERIA_RECORDED",
            "mission_id": updated_mission["id"],
            "stage_id": "FINAL_ASSESSMENT_MISSION_APPROVAL",
            "criteria": recorded,
            "user_closure_approval": "PENDING",
            "mission_status": "ACTIVE",
            "closure_approved": False,
        }

        updated_history = original_history + (
            json.dumps(event, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        updated_state_bytes = (
            json.dumps(updated_state, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")

        _write_files_transactionally({
            STATE_FILE: updated_state_bytes,
            HISTORY_FILE: updated_history,
        })
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        print(f"ACCEPTANCE CRITERIA RECORDING FAILED: {exc}")
        return 1

    print("ACCEPTANCE CRITERIA RECORDING: SUCCESS")
    for key in ACCEPTANCE_CRITERIA_KEYS:
        print(f"{key}: {recorded[key]['status']}")
    print("USER CLOSURE APPROVAL: PENDING")
    print("MISSION STATUS: ACTIVE")
    print("CLOSURE APPROVED: False")
    return 0


def command_record_stage_evidence(args):
    errors, state, events = verify()
    if errors or state is None:
        print("EVIDENCE RECORDING: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    try:
        evidence = json.loads(args.evidence)
    except (json.JSONDecodeError, TypeError) as exc:
        print(f"INVALID EVIDENCE JSON: {exc}")
        return 1

    if not isinstance(evidence, list):
        print("INVALID EVIDENCE: expected a JSON list")
        return 1

    catalog = load_catalog()
    mission = state["active_mission"]
    mission_id = mission.get("id")

    catalog_mission = next(
        (
            item for item in catalog.get("missions", [])
            if str(item.get("id")) == str(mission_id)
        ),
        None,
    )
    if catalog_mission is None:
        print("EVIDENCE RECORDING: active mission missing from catalog")
        return 1

    stage_id = args.stage_id
    if stage_id != mission.get("current_stage"):
        print("EVIDENCE RECORDING: stage is not the current active stage")
        return 1

    stage = next(
        (
            item for item in catalog_mission.get("stages", [])
            if item.get("id") == stage_id
        ),
        None,
    )
    if stage is None or stage.get("status") != "ACTIVE":
        print("EVIDENCE RECORDING: unknown or inactive stage")
        return 1

    criteria = stage.get("acceptance")
    if (
        not isinstance(criteria, list)
        or not criteria
        or any(not isinstance(item, str) or not item.strip()
               for item in criteria)
    ):
        print("EVIDENCE RECORDING: invalid stage acceptance criteria")
        return 1

    if len(evidence) != len(criteria):
        print(
            "INCOMPLETE EVIDENCE: expected "
            f"{len(criteria)} items, received {len(evidence)}"
        )
        return 1

    if any(
        not isinstance(item, str) or not item.strip()
        for item in evidence
    ):
        print("INVALID EVIDENCE: every item must be a non-empty string")
        return 1

    if any(
        event.get("event") == "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED"
        and str(event.get("mission_id")) == str(mission_id)
        and event.get("stage_id") == stage_id
        for event in events
    ):
        print("EVIDENCE RECORDING: evidence already recorded for this stage")
        return 1

    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED",
        "mission_id": mission_id,
        "stage_id": stage_id,
        "stage_status": "EVIDENCE_RECORDED_PENDING_USER_ACCEPTANCE",
        "acceptance_evidence": [
            {
                "criterion": criterion,
                "evidence": item.strip(),
            }
            for criterion, item in zip(criteria, evidence)
        ],
    }

    try:
        original = HISTORY_FILE.read_bytes()
        if original and not original.endswith(b"\n"):
            print("EVIDENCE RECORDING: history has an incomplete final line")
            return 1

        updated = original + (
            json.dumps(event, ensure_ascii=False) + "\n"
        ).encode("utf-8")

        _write_files_transactionally({
            HISTORY_FILE: updated,
        })
    except (OSError, RuntimeError) as exc:
        print(f"EVIDENCE RECORDING FAILED: {exc}")
        return 1

    print("EVIDENCE RECORDING: SUCCESS")
    print("MISSION:", mission_id)
    print("STAGE:", stage_id)
    print("STATUS: EVIDENCE_RECORDED_PENDING_USER_ACCEPTANCE")
    print("CRITERIA RECORDED:", len(criteria))
    return 0




def _validate_technical_stage_plan(stages):
    if not isinstance(stages, list) or len(stages) != 6:
        raise ValueError("Technical plan must contain exactly six stages.")

    normalized = []
    seen_ids = set()

    for index, item in enumerate(stages):
        if not isinstance(item, dict):
            raise ValueError(f"Stage {index + 1} must be an object.")

        stage_id = item.get("id")
        title = item.get("title")
        description = item.get("description")
        dependencies = item.get("depends_on")
        acceptance = item.get("acceptance")

        if not isinstance(stage_id, str) or not stage_id.strip():
            raise ValueError(f"Stage {index + 1} has an invalid id.")

        if stage_id in seen_ids:
            raise ValueError(f"Duplicate technical stage id: {stage_id}")

        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Stage {stage_id} has no title.")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"Stage {stage_id} has no description.")

        if (
            not isinstance(dependencies, list)
            or any(not isinstance(dep, str) or not dep.strip()
                   for dep in dependencies)
            or len(dependencies) != len(set(dependencies))
            or any(dep not in seen_ids for dep in dependencies)
        ):
            raise ValueError(
                f"Stage {stage_id} dependencies must refer to earlier stages."
            )

        if (
            not isinstance(acceptance, list)
            or not acceptance
            or any(not isinstance(x, str) or not x.strip() for x in acceptance)
        ):
            raise ValueError(f"Stage {stage_id} has invalid acceptance criteria.")

        normalized.append({
            "id": stage_id.strip(),
            "title": title.strip(),
            "description": description.strip(),
            "depends_on": list(dependencies),
            "acceptance": [x.strip() for x in acceptance],
        })
        seen_ids.add(stage_id)

    return normalized


def command_record_technical_plan(args):
    errors, state, events = verify()
    if errors or state is None:
        print("TECHNICAL PLAN: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    active = state.get("active_mission", {})
    mission_id = active.get("id")

    if active.get("current_stage") != "MISSION_TECHNICAL_PLAN":
        print("TECHNICAL PLAN: MISSION_TECHNICAL_PLAN is not active")
        return 1

    try:
        plan = _validate_technical_stage_plan(json.loads(args.plan))

        catalog = load_catalog()
        matches = [
            item for item in catalog.get("missions", [])
            if isinstance(item, dict)
            and str(item.get("id")) == str(mission_id)
        ]
        if len(matches) != 1:
            print("TECHNICAL PLAN: active mission missing or ambiguous")
            return 1

        catalog_mission = matches[0]
        current_stages = catalog_mission.get("stages")
        if not isinstance(current_stages, list):
            print("TECHNICAL PLAN: invalid mission stages")
            return 1

        current_matches = [
            item for item in current_stages
            if isinstance(item, dict)
            and item.get("id") == "MISSION_TECHNICAL_PLAN"
        ]
        if (
            len(current_matches) != 1
            or current_matches[0].get("status") != "ACTIVE"
        ):
            print("TECHNICAL PLAN: target stage is not active")
            return 1

        existing_ids = {
            item.get("id")
            for item in current_stages
            if isinstance(item, dict)
        }
        if any(item["id"] in existing_ids for item in plan):
            print("TECHNICAL PLAN: technical stage id conflicts with mission stages")
            return 1

        existing_plan = catalog_mission.get("technical_stage_plan")
        if (
            not isinstance(existing_plan, dict)
            or existing_plan.get("status") != "PENDING_APPROVAL"
            or existing_plan.get("stages") != []
        ):
            print("TECHNICAL PLAN: plan is already populated or unavailable")
            return 1

        if any(
            isinstance(event, dict)
            and event.get("event") == "WORKFLOW_TECHNICAL_PLAN_RECORDED"
            and str(event.get("mission_id")) == str(mission_id)
            for event in events
        ):
            print("TECHNICAL PLAN: a plan has already been recorded")
            return 1

        original_history = HISTORY_FILE.read_bytes()
        if original_history and not original_history.endswith(b"\n"):
            print("TECHNICAL PLAN: history has an incomplete final line")
            return 1

        updated_catalog = json.loads(json.dumps(catalog))
        updated_mission = next(
            item for item in updated_catalog["missions"]
            if str(item.get("id")) == str(mission_id)
        )
        updated_mission["technical_stage_plan"] = {
            "status": "PENDING_APPROVAL",
            "stages": plan,
        }

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "WORKFLOW_TECHNICAL_PLAN_RECORDED",
            "mission_id": mission_id,
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "stage_ids": [item["id"] for item in plan],
            "plan_status": "PENDING_APPROVAL",
        }

        updated_history = original_history + (
            json.dumps(event, ensure_ascii=False) + "\n"
        ).encode("utf-8")

        _write_files_transactionally({
            HISTORY_FILE: updated_history,
            CATALOG_FILE: (
                json.dumps(updated_catalog, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
        })

    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
        print(f"TECHNICAL PLAN FAILED: {exc}")
        return 1

    print("TECHNICAL PLAN: SUCCESS")
    print("MISSION:", mission_id)
    print("STAGES RECORDED:", len(plan))
    print("STATUS: PENDING_APPROVAL")
    return 0



def command_accept_stage(args):
    errors, state, events = verify()
    if errors or state is None:
        print("STAGE ACCEPTANCE: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    approval = args.approval
    if not isinstance(approval, str) or not approval.strip():
        print("STAGE ACCEPTANCE: explicit approval is required")
        return 1

    mission = state.get("active_mission", {})
    mission_id = mission.get("id")
    stage_id = args.stage_id

    if stage_id != mission.get("current_stage"):
        print("STAGE ACCEPTANCE: stage is not current")
        return 1

    catalog = load_catalog()
    matches = [
        item for item in catalog.get("missions", [])
        if isinstance(item, dict)
        and str(item.get("id")) == str(mission_id)
    ]
    if len(matches) != 1:
        print("STAGE ACCEPTANCE: active mission missing or ambiguous")
        return 1

    stages = matches[0].get("stages")
    if not isinstance(stages, list):
        print("STAGE ACCEPTANCE: invalid stage list")
        return 1

    indexes = [
        i for i, item in enumerate(stages)
        if isinstance(item, dict) and item.get("id") == stage_id
    ]
    if len(indexes) != 1:
        print("STAGE ACCEPTANCE: stage missing or ambiguous")
        return 1

    index = indexes[0]
    stage = stages[index]

    if stage.get("status") != "ACTIVE":
        print("STAGE ACCEPTANCE: stage is inactive")
        return 1

    terminal_plan_stage = (
        index == len(stages) - 1
        and stage_id == "MISSION_TECHNICAL_PLAN"
    )

    if index + 1 >= len(stages) and not terminal_plan_stage:
        print("STAGE ACCEPTANCE: stage has no successor")
        return 1

    plan_stages = None

    if not terminal_plan_stage:
        next_stage = stages[index + 1]
        if (
            not isinstance(next_stage, dict)
            or next_stage.get("status") != "PENDING"
            or not isinstance(next_stage.get("id"), str)
            or not next_stage["id"].strip()
        ):
            print("STAGE ACCEPTANCE: next stage is not pending")
            return 1
    else:
        technical_plan = matches[0].get("technical_stage_plan")
        if (
            not isinstance(technical_plan, dict)
            or technical_plan.get("status") != "PENDING_APPROVAL"
        ):
            print("STAGE ACCEPTANCE: pending technical plan is required")
            return 1

        try:
            plan_stages = _validate_technical_stage_plan(
                technical_plan.get("stages")
            )
        except ValueError as exc:
            print(f"STAGE ACCEPTANCE: invalid technical plan: {exc}")
            return 1

        recorded_plan_events = [
            event for event in events
            if isinstance(event, dict)
            and event.get("event") == "WORKFLOW_TECHNICAL_PLAN_RECORDED"
            and str(event.get("mission_id")) == str(mission_id)
            and event.get("stage_id") == stage_id
        ]
        if (
            len(recorded_plan_events) != 1
            or recorded_plan_events[0].get("stage_ids")
            != [item["id"] for item in plan_stages]
        ):
            print("STAGE ACCEPTANCE: matching recorded plan event is required")
            return 1

    criteria = stage.get("acceptance")
    if (
        not isinstance(criteria, list)
        or not criteria
        or any(not isinstance(x, str) or not x.strip() for x in criteria)
    ):
        print("STAGE ACCEPTANCE: invalid acceptance criteria")
        return 1

    relevant = [
        event for event in events
        if isinstance(event, dict)
        and str(event.get("mission_id")) == str(mission_id)
        and event.get("stage_id") == stage_id
    ]

    if any(
        event.get("event") == "WORKFLOW_STAGE_ACCEPTED"
        for event in relevant
    ):
        print("STAGE ACCEPTANCE: stage was already accepted")
        return 1

    evidence_events = [
        event for event in relevant
        if event.get("event")
        == "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED"
    ]
    if len(evidence_events) != 1:
        print("STAGE ACCEPTANCE: exactly one evidence record is required")
        return 1

    evidence = evidence_events[0].get("acceptance_evidence")
    if (
        not isinstance(evidence, list)
        or len(evidence) != len(criteria)
        or any(
            not isinstance(item, dict)
            or item.get("criterion") != criterion
            or not isinstance(item.get("evidence"), str)
            or not item["evidence"].strip()
            for criterion, item in zip(criteria, evidence)
        )
    ):
        print("STAGE ACCEPTANCE: evidence is incomplete or invalid")
        return 1

    # Required remediation items must be closed before stage acceptance.
    remediation_records = _remediation_records(events, mission_id)
    blockers = [
        item for item in remediation_records.values()
        if item.get("stage_id") == stage_id
        and item.get("required", True) is True
        and item.get("status") != "CLOSED"
    ]
    if blockers:
        print("STAGE ACCEPTANCE: required remediation items remain open")
        for item in blockers:
            print("BLOCKER:", item.get("id"), "|", item.get("status"))
        return 1

    try:
        original_history = HISTORY_FILE.read_bytes()
        if original_history and not original_history.endswith(b"\n"):
            print("STAGE ACCEPTANCE: history has an incomplete final line")
            return 1

        updated_catalog = json.loads(json.dumps(catalog))
        updated_state = json.loads(json.dumps(state))
        updated_mission = next(
            item for item in updated_catalog["missions"]
            if str(item.get("id")) == str(mission_id)
        )
        updated_stages = updated_mission["stages"]
        updated_stages[index]["status"] = "COMPLETED"

        if terminal_plan_stage:
            activated_plan = []
            for plan_index, item in enumerate(plan_stages):
                stage_item = dict(item)
                stage_item["status"] = (
                    "ACTIVE" if plan_index == 0 else "PENDING"
                )
                activated_plan.append(stage_item)

            updated_mission["technical_stage_plan"] = {
                "status": "APPROVED",
                "stages": activated_plan,
            }
            updated_stages.extend(json.loads(json.dumps(activated_plan)))

            next_stage_id = activated_plan[0]["id"]
            next_action_id = next_stage_id
            next_action_description = activated_plan[0]["description"]
        else:
            updated_stages[index + 1]["status"] = "ACTIVE"
            next_stage = updated_stages[index + 1]
            next_stage_id = next_stage["id"]
            if next_stage_id == "MISSION_TECHNICAL_PLAN":
                next_action_id = "BUILD_EVIDENCE_BASED_TECHNICAL_STAGE_PLAN"
                next_action_description = (
                    "Distinguish completed and unfinished 2FUNC work using "
                    "actual evidence, then define remaining stages and dependencies"
                )
            else:
                next_action_id = next_stage_id
                next_action_description = (
                    next_stage.get("description")
                    or next_stage.get("title")
                    or next_stage_id
                )

        if not terminal_plan_stage:
            technical_plan = updated_mission.get("technical_stage_plan")
            if (
                isinstance(technical_plan, dict)
                and technical_plan.get("status") == "APPROVED"
                and isinstance(technical_plan.get("stages"), list)
            ):
                for plan_stage in technical_plan["stages"]:
                    if not isinstance(plan_stage, dict):
                        continue
                    if plan_stage.get("id") == stage_id:
                        plan_stage["status"] = "COMPLETED"
                    elif plan_stage.get("id") == next_stage_id:
                        plan_stage["status"] = "ACTIVE"

        updated_state["active_mission"]["current_stage"] = next_stage_id
        updated_state["next_action"] = {
            "id": next_action_id,
            "description": next_action_description,
            "status": "IN_PROGRESS",
        }

        timestamp = datetime.now(timezone.utc).isoformat()
        history_events = [{
            "timestamp": timestamp,
            "event": "WORKFLOW_STAGE_ACCEPTED",
            "mission_id": mission_id,
            "stage_id": stage_id,
            "next_stage_id": next_stage_id,
            "stage_status": "COMPLETED",
            "approval": "USER_EXPLICIT_APPROVAL",
            "approval_text": approval.strip(),
        }]

        if terminal_plan_stage:
            history_events.append({
                "timestamp": timestamp,
                "event": "WORKFLOW_TECHNICAL_PLAN_APPROVED",
                "mission_id": mission_id,
                "stage_id": stage_id,
                "stage_ids": [item["id"] for item in plan_stages],
                "plan_status": "APPROVED",
                "approval": "USER_EXPLICIT_APPROVAL",
                "approval_text": approval.strip(),
            })

        updated_history = original_history + "".join(
            json.dumps(event, ensure_ascii=False) + "\n"
            for event in history_events
        ).encode("utf-8")

        _write_files_transactionally({
            HISTORY_FILE: updated_history,
            CATALOG_FILE: (
                json.dumps(updated_catalog, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
            STATE_FILE: (
                json.dumps(updated_state, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
        })

    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
        print(f"STAGE ACCEPTANCE FAILED: {exc}")
        return 1

    print("STAGE ACCEPTANCE: SUCCESS")
    print("MISSION:", mission_id)
    print("COMPLETED STAGE:", stage_id)
    print("ACTIVE STAGE:", next_stage_id)
    print("APPROVAL: USER_EXPLICIT_APPROVAL")
    if terminal_plan_stage:
        print("TECHNICAL PLAN: APPROVED")
        print("TECHNICAL STAGES ACTIVATED:", len(plan_stages))
    return 0



def _remediation_records(events, mission_id=None):
    records = {}
    valid_actions = {"ADD", "UPDATE", "CLOSE", "REOPEN"}

    for index, event in enumerate(events, start=1):
        if not isinstance(event, dict):
            continue
        if event.get("event") != "WORKFLOW_REMEDIATION_RECORDED":
            continue

        event_mission_id = event.get("mission_id")
        if event_mission_id is None or not str(event_mission_id).strip():
            raise ValueError(
                f"Invalid remediation event at history entry {index}: mission_id is required"
            )

        action = event.get("action")
        if action not in valid_actions:
            raise ValueError(
                f"Invalid remediation event at history entry {index}: invalid action"
            )

        item = event.get("item")
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
        ):
            raise ValueError(
                f"Invalid remediation event at history entry {index}: item.id is required"
            )

        if mission_id is not None and str(event_mission_id) != str(mission_id):
            continue

        records[item["id"]] = item

    return records


def _validate_ad001_scope_freeze(events, mission_id):
    freezes = [
        event for event in events
        if isinstance(event, dict)
        and event.get("event") == "AD001_SCOPE_FREEZE_APPROVED"
        and str(event.get("mission_id")) == str(mission_id)
    ]
    if not freezes:
        return
    if len(freezes) != 1:
        raise ValueError("scope freeze event must exist exactly once")

    freeze = freezes[0]
    if freeze.get("remediation_id") != AD001_REMEDIATION_ID:
        raise ValueError("scope freeze remediation ID is invalid")

    snapshot = freeze.get("scope_snapshot")
    if not isinstance(snapshot, dict) or set(snapshot) != set(AD001_SCOPE_FIELDS):
        raise ValueError("scope snapshot fields are invalid")

    records = _remediation_records(events, mission_id)
    current = records.get(AD001_REMEDIATION_ID)
    if current is None:
        raise ValueError("frozen AD001 record is missing")

    current_snapshot = {
        field: current[field]
        for field in AD001_SCOPE_FIELDS
        if field in current
    }
    if current_snapshot != snapshot:
        raise ValueError("AD001 frozen scope has changed")


def _record_ad001_scope_freeze_event(mission_id, snapshot):
    original = HISTORY_FILE.read_bytes()
    if original and not original.endswith(b"\n"):
        raise ValueError("History has an incomplete final line")

    event = {
        "event": "AD001_SCOPE_FREEZE_APPROVED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mission_id": mission_id,
        "remediation_id": AD001_REMEDIATION_ID,
        "scope_snapshot": snapshot,
    }
    updated = original + (
        json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode("utf-8")
    _write_files_transactionally({HISTORY_FILE: updated})


def _record_remediation_event(mission_id, action, item):
    events = load_history()
    event = {
        "event": "WORKFLOW_REMEDIATION_RECORDED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mission_id": mission_id,
        "action": action,
        "item": item,
    }
    original = HISTORY_FILE.read_bytes()
    if original and not original.endswith(b"\n"):
        raise ValueError("History has an incomplete final line")
    updated = original + (
        json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode("utf-8")
    _write_files_transactionally({HISTORY_FILE: updated})


def _record_remediation_evidence_event(
    mission_id, remediation_id, description, source, verification
):
    load_history()
    event = {
        "event": "WORKFLOW_REMEDIATION_EVIDENCE_RECORDED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mission_id": mission_id,
        "remediation_id": remediation_id,
        "evidence": {
            "description": description.strip(),
            "source": source.strip(),
            "verification": verification.strip(),
        },
    }
    original = HISTORY_FILE.read_bytes()
    if original and not original.endswith(b"\n"):
        raise ValueError("History has an incomplete final line")
    updated = original + (
        json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode("utf-8")
    _write_files_transactionally({HISTORY_FILE: updated})


def _remediation_evidence_records(
    events, mission_id=None, remediation_id=None
):
    records = {}

    for index, event in enumerate(events, start=1):
        if not isinstance(event, dict):
            continue
        if event.get("event") != "WORKFLOW_REMEDIATION_EVIDENCE_RECORDED":
            continue

        event_mission_id = event.get("mission_id")
        if event_mission_id is None or not str(event_mission_id).strip():
            raise ValueError(
                f"Invalid remediation evidence at history entry {index}: "
                "mission_id is required"
            )

        item_id = event.get("remediation_id")
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError(
                f"Invalid remediation evidence at history entry {index}: "
                "remediation_id is required"
            )

        evidence = event.get("evidence")
        required_fields = ("description", "source", "verification")
        if (
            not isinstance(evidence, dict)
            or any(
                not isinstance(evidence.get(field), str)
                or not evidence[field].strip()
                for field in required_fields
            )
        ):
            raise ValueError(
                f"Invalid remediation evidence at history entry {index}: "
                "description, source and verification are required"
            )

        if mission_id is not None and str(event_mission_id) != str(mission_id):
            continue
        if remediation_id is not None and item_id != remediation_id:
            continue

        records.setdefault(item_id, []).append({
            "timestamp": event.get("timestamp", ""),
            **evidence,
        })

    return records


def command_remediation(args):
    try:
        events = load_history()
        errors, state, _ = verify()
        if errors or state is None:
            print("REMEDIATION: workflow verification failed")
            for error in errors:
                print("ERROR:", error)
            return 1

        mission = state.get("active_mission", {})
        mission_id = mission.get("id")
        records = _remediation_records(events, mission_id)

        if args.action == "scope-freeze":
            if args.id != AD001_REMEDIATION_ID:
                raise ValueError("Only NATIVE_LEDGER_AD001 can be scope-frozen")
            if any(
                isinstance(event, dict)
                and event.get("event") == "AD001_SCOPE_FREEZE_APPROVED"
                and str(event.get("mission_id")) == str(mission_id)
                for event in events
            ):
                raise ValueError("AD001 scope freeze is already recorded")

            item = records.get(AD001_REMEDIATION_ID)
            if item is None:
                raise ValueError("NATIVE_LEDGER_AD001 record is missing")
            if any(field not in item for field in AD001_SCOPE_FIELDS):
                raise ValueError("AD001 record is missing frozen fields")

            snapshot = {
                field: item[field] for field in AD001_SCOPE_FIELDS
            }
            _record_ad001_scope_freeze_event(mission_id, snapshot)
            print("AD001 SCOPE FREEZE RECORDED:", AD001_REMEDIATION_ID)
            return 0

        if args.action == "list":
            if not records:
                print("No remediation records.")
                return 0
            for item in records.values():
                print(
                    f'{item["id"]} | {item["status"]} | '
                    f'{item["priority"]} | {item["stage_id"]} | '
                    f'{item["title"]}'
                    + ("" if item.get("required", True) else " | OPTIONAL")
                )
            return 0

        if args.action == "add":
            item_id = args.id.strip()
            if not item_id or item_id in records:
                raise ValueError("ID is empty or already exists")
            if not args.title.strip() or not args.description.strip():
                raise ValueError("Title and description are required")

            catalog = load_catalog()
            catalog_mission = next(
                (m for m in catalog.get("missions", [])
                 if isinstance(m, dict) and str(m.get("id")) == str(mission_id)),
                None,
            )
            if catalog_mission is None:
                raise ValueError("Active mission is missing from catalog")

            stage_ids = {
                s.get("id") for s in catalog_mission.get("stages", [])
                if isinstance(s, dict)
            }
            if args.stage_id not in stage_ids:
                raise ValueError("Unknown stage_id for active mission")

            try:
                dependencies = json.loads(args.depends_on)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid depends_on JSON: {exc}") from exc

            if (
                not isinstance(dependencies, list)
                or any(not isinstance(x, str) or not x for x in dependencies)
                or len(dependencies) != len(set(dependencies))
                or any(x not in records for x in dependencies)
            ):
                raise ValueError("depends_on must be a unique list of existing remediation IDs")

            priority = args.priority.upper()
            if priority not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
                raise ValueError("Invalid priority")

            item = {
                "id": item_id,
                "stage_id": args.stage_id,
                "title": args.title.strip(),
                "description": args.description.strip(),
                "priority": priority,
                "depends_on": dependencies,
                "owner": args.owner,
                "repository": args.repository,
                "path": args.path,
                "required": not args.optional,
                "status": "OPEN",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            _record_remediation_event(mission_id, "ADD", item)
            print("REMEDIATION ADDED:", item_id)
            return 0

        item_id = args.id
        if item_id not in records:
            raise ValueError(f"Unknown remediation ID: {item_id}")
        if args.action == "record-evidence":
            description = args.description.strip()
            source = args.source.strip()
            verification = args.verification.strip()
            if not description or not source or not verification:
                raise ValueError(
                    "Description, source and verification are required"
                )
            _record_remediation_evidence_event(
                mission_id, item_id, description, source, verification
            )
            print("REMEDIATION EVIDENCE RECORDED:", item_id)
            return 0

        if args.action == "evidence-list":
            evidence_records = _remediation_evidence_records(
                events, mission_id, item_id
            ).get(item_id, [])
            if not evidence_records:
                print("No remediation evidence:", item_id)
                return 0
            for number, evidence in enumerate(evidence_records, start=1):
                print(f"EVIDENCE {number}:", item_id)
                print("DESCRIPTION:", evidence["description"])
                print("SOURCE:", evidence["source"])
                print("VERIFICATION:", evidence["verification"])
                print("TIMESTAMP:", evidence["timestamp"])
            return 0

        item = dict(records[item_id])
        old_status = item.get("status")

        if args.action == "update":
            new_status = args.status.upper()
            allowed = {
                "OPEN": {"IN_PROGRESS", "BLOCKED", "READY_FOR_REVIEW"},
                "IN_PROGRESS": {"BLOCKED", "READY_FOR_REVIEW"},
                "BLOCKED": {"IN_PROGRESS", "READY_FOR_REVIEW"},
                "READY_FOR_REVIEW": {"IN_PROGRESS", "BLOCKED"},
            }
            if new_status not in allowed.get(old_status, set()):
                raise ValueError(f"Invalid status transition: {old_status} -> {new_status}")
            item["status"] = new_status

        elif args.action == "close":
            if old_status != "READY_FOR_REVIEW":
                raise ValueError("Remediation must be READY_FOR_REVIEW before close")
            if not args.evidence.strip():
                raise ValueError("Closure evidence is required")
            dependencies = item.get("depends_on", [])
            if any(records.get(dep, {}).get("status") != "CLOSED" for dep in dependencies):
                raise ValueError("All dependencies must be CLOSED first")
            item["status"] = "CLOSED"
            item["closure_evidence"] = args.evidence.strip()
            item["closed_at"] = datetime.now(timezone.utc).isoformat()

        elif args.action == "reopen":
            if old_status != "CLOSED":
                raise ValueError("Only CLOSED remediation can be reopened")
            if not args.reason.strip():
                raise ValueError("Reopen reason is required")
            item["status"] = "OPEN"
            item["reopen_reason"] = args.reason.strip()
            item.pop("closed_at", None)

        _record_remediation_event(mission_id, args.action.upper(), item)
        print(f"REMEDIATION {args.action.upper()}:", item_id, "->", item["status"])
        return 0

    except (ValueError, OSError, TypeError) as exc:
        print("REMEDIATION: BLOCKED:", exc)
        return 1


def _validate_draft_data(data, existing_ids):
    if not isinstance(data, dict):
        raise ValueError("Mission data must be a JSON object.")

    mission_id = data.get("id")
    if isinstance(mission_id, bool) or not isinstance(mission_id, int) or mission_id < 1:
        raise ValueError("Mission id must be a positive integer.")

    if str(mission_id) in existing_ids:
        raise ValueError(f"Mission ID already exists: {mission_id}")

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Mission title is required.")

    scope = data.get("scope")
    if not isinstance(scope, dict):
        raise ValueError("Mission scope must be an object.")

    for key in ("in_scope", "out_of_scope"):
        values = scope.get(key)
        if not isinstance(values, list) or not values:
            raise ValueError(f"scope.{key} must be a non-empty list.")
        if any(not isinstance(item, str) or not item.strip() for item in values):
            raise ValueError(f"Every scope.{key} item must be non-empty text.")

    depends_on = data.get("depends_on")
    if not isinstance(depends_on, list):
        raise ValueError("depends_on must be a list.")
    if any(
        isinstance(item, bool) or not isinstance(item, int) or item < 1
        for item in depends_on
    ):
        raise ValueError("Every dependency ID must be a positive integer.")
    if mission_id in depends_on:
        raise ValueError("A mission cannot depend on itself.")

    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ValueError("At least one stage is required.")

    stage_ids = set()
    for stage in stages:
        if not isinstance(stage, dict):
            raise ValueError("Every stage must be an object.")

        stage_id = stage.get("id")
        if not isinstance(stage_id, str) or not stage_id.strip():
            raise ValueError("Every stage requires a non-empty id.")
        if stage_id in stage_ids:
            raise ValueError(f"Duplicate stage ID: {stage_id}")
        stage_ids.add(stage_id)

        if not isinstance(stage.get("title"), str) or not stage["title"].strip():
            raise ValueError(f"Stage {stage_id} requires a title.")

        acceptance = stage.get("acceptance")
        if not isinstance(acceptance, list) or not acceptance:
            raise ValueError(f"Stage {stage_id} requires acceptance criteria.")
        if any(not isinstance(item, str) or not item.strip() for item in acceptance):
            raise ValueError(f"Stage {stage_id} has invalid acceptance criteria.")

    plan = data.get("technical_stage_plan")
    if not isinstance(plan, dict):
        raise ValueError("technical_stage_plan must be an object.")
    if not isinstance(plan.get("stages"), list):
        raise ValueError("technical_stage_plan.stages must be a list.")

    if data.get("closure_approval_required") is not True:
        raise ValueError("closure_approval_required must be true.")

    return {
        "id": mission_id,
        "title": title.strip(),
        "status": "DRAFT",
        "approval": "PENDING",
        "depends_on": depends_on,
        "scope": {
            "in_scope": scope["in_scope"],
            "out_of_scope": scope["out_of_scope"],
        },
        "stages": stages,
        "technical_stage_plan": {
            "status": "PENDING_APPROVAL",
            "stages": plan["stages"],
        },
        "closure_approval_required": True,
    }


def _write_files_transactionally(updates):
    originals = {}
    temporary = {}
    replaced = []

    try:
        for target, content in updates.items():
            originals[target] = target.read_bytes()
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=str(target.parent),
            )
            temp_path = Path(temp_name)
            temporary[target] = temp_path

            with os.fdopen(fd, "wb") as file:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())

        for target, temp_path in temporary.items():
            os.replace(temp_path, target)
            replaced.append(target)

    except Exception as exc:
        rollback_errors = []
        for target in reversed(replaced):
            try:
                fd, temp_name = tempfile.mkstemp(
                    prefix=f".{target.name}.rollback.",
                    suffix=".tmp",
                    dir=str(target.parent),
                )
                with os.fdopen(fd, "wb") as file:
                    file.write(originals[target])
                    file.flush()
                    os.fsync(file.fileno())
                os.replace(temp_name, target)
            except Exception as rollback_exc:
                rollback_errors.append(f"{target.name}: {rollback_exc}")

        detail = f"Write failed: {exc}"
        if rollback_errors:
            detail += "; ROLLBACK FAILED: " + "; ".join(rollback_errors)
        raise RuntimeError(detail) from exc

    finally:
        for temp_path in temporary.values():
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


def command_add_mission(args):
    errors, _state, events = verify()
    if errors:
        print("ADD MISSION: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    try:
        data = json.loads(args.data)
        catalog = load_catalog()
        existing_ids = {
            str(item.get("id"))
            for item in catalog.get("missions", [])
            if isinstance(item, dict)
        }

        mission = _validate_draft_data(data, existing_ids)

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "MISSION_DRAFT_CREATED",
            "mission_id": mission["id"],
            "title": mission["title"],
        }

        updated_catalog = dict(catalog)
        updated_catalog["missions"] = [
            *catalog["missions"],
            mission,
        ]

        history_text = HISTORY_FILE.read_text(encoding="utf-8")
        if history_text and not history_text.endswith("\n"):
            history_text += "\n"
        history_text += json.dumps(event, ensure_ascii=False) + "\n"

        updates = {
            CATALOG_FILE: (
                json.dumps(updated_catalog, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8"),
            HISTORY_FILE: history_text.encode("utf-8"),
        }
        _write_files_transactionally(updates)

    except (OSError, json.JSONDecodeError, TypeError, ValueError, RuntimeError) as exc:
        print(f"ADD MISSION: REJECTED - {exc}")
        return 1

    print("MISSION DRAFT CREATED:", mission["id"])
    print("STATUS: DRAFT")
    print("APPROVAL: PENDING")
    print("ACTIVE MISSION UNCHANGED:", catalog.get("active_mission_id"))
    print("HISTORY EVENT: MISSION_DRAFT_CREATED")
    return 0


def command_approve_mission(args):
    errors, _state, _events = verify()
    if errors:
        print("APPROVE MISSION: BLOCKED")
        for error in errors:
            print("ERROR:", error)
        return 1

    try:
        catalog = load_catalog()
        mission = next(
            (
                item for item in catalog.get("missions", [])
                if isinstance(item, dict)
                and str(item.get("id")) == str(args.mission_id)
            ),
            None,
        )

        if mission is None:
            print(f"MISSION NOT FOUND: {args.mission_id}")
            return 1

        if (
            mission.get("status") != "DRAFT"
            or mission.get("approval") != "PENDING"
        ):
            print(
                f"MISSION {args.mission_id} is not a pending draft."
            )
            return 1

        updated_catalog = dict(catalog)
        updated_missions = []
        for item in catalog["missions"]:
            if item is mission:
                approved = dict(item)
                approved["status"] = "APPROVED"
                approved["approval"] = "APPROVED"
                updated_missions.append(approved)
            else:
                updated_missions.append(item)
        updated_catalog["missions"] = updated_missions

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "MISSION_APPROVED",
            "mission_id": mission["id"],
            "title": mission.get("title"),
        }

        history_text = HISTORY_FILE.read_text(encoding="utf-8")
        if history_text and not history_text.endswith("\n"):
            history_text += "\n"
        history_text += json.dumps(event, ensure_ascii=False) + "\n"

        updates = {
            CATALOG_FILE: (
                json.dumps(updated_catalog, ensure_ascii=False, indent=2)
                + "\n"
            ).encode("utf-8"),
            HISTORY_FILE: history_text.encode("utf-8"),
        }
        _write_files_transactionally(updates)

    except (OSError, json.JSONDecodeError, TypeError, ValueError, RuntimeError) as exc:
        print(f"APPROVE MISSION: REJECTED - {exc}")
        return 1

    print("MISSION APPROVED:", mission["id"])
    print("STATUS: APPROVED")
    print("APPROVAL: APPROVED")
    print("ACTIVE MISSION UNCHANGED:", catalog.get("active_mission_id"))
    print("HISTORY EVENT: MISSION_APPROVED")
    return 0

def command_verify(_args):
    errors, state, events = verify()

    if errors:
        print("VERIFY: FAILED")
        for error in errors:
            print("ERROR:", error)
        return 1

    print("VERIFY: PASSED")
    print("MISSION DOCUMENT: PRESENT")
    print("STATE JSON: VALID")
    print("HISTORY JSONL: VALID")
    print("BASELINE EVENT: PRESENT")
    print("MISSION STATUS:", state["active_mission"]["status"])
    print("HISTORY EVENTS:", len(events))
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="2FUN project workflow guard and mission management"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, handler, help_text in (
        ("status", command_status, "Show mission and acceptance status"),
        ("next", command_next, "Show the recorded next action"),
        ("history", command_history, "Show recorded workflow events"),
        ("verify", command_verify, "Validate workflow files and baseline"),
        ("missions", command_missions, "List catalog missions"),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.set_defaults(handler=handler)

    add_parser = subparsers.add_parser(
        "add-mission", help="Register a mission as an unapproved draft"
    )
    add_parser.add_argument(
        "--data", required=True, help="Mission definition as a JSON object"
    )
    add_parser.set_defaults(handler=command_add_mission)

    approve_parser = subparsers.add_parser(
        "approve-mission", help="Approve a pending mission draft"
    )
    approve_parser.add_argument("mission_id")
    approve_parser.set_defaults(handler=command_approve_mission)

    show_parser = subparsers.add_parser(
        "show-mission", help="Show one mission by ID"
    )
    show_parser.add_argument("mission_id")
    show_parser.set_defaults(handler=command_show_mission)

    evidence_parser = subparsers.add_parser(
        "record-stage-evidence",
        help="Record acceptance evidence without approving the stage",
    )
    evidence_parser.add_argument("--stage-id", required=True)
    evidence_parser.add_argument(
        "--evidence",
        required=True,
        help="JSON list containing one evidence item per acceptance criterion",
    )
    evidence_parser.set_defaults(handler=command_record_stage_evidence)

    criteria_parser = subparsers.add_parser(
        "record-acceptance-criteria",
        help="Record the seven mission acceptance criteria without closing the mission",
    )
    criteria_parser.add_argument(
        "--criteria",
        required=True,
        help="JSON object containing all seven criteria, evidence and history sources",
    )
    criteria_parser.set_defaults(handler=command_record_acceptance_criteria)

    plan_parser = subparsers.add_parser(
        "record-technical-plan",
        help="Record the six-stage technical plan pending explicit approval",
    )
    plan_parser.add_argument(
        "--plan",
        required=True,
        help="JSON list containing exactly six technical stages",
    )
    plan_parser.set_defaults(handler=command_record_technical_plan)


    remediation_parser = subparsers.add_parser("remediation")
    remediation_sub = remediation_parser.add_subparsers(dest="action", required=True)

    remediation_sub.add_parser("list").set_defaults(handler=command_remediation)

    remediation_add = remediation_sub.add_parser("add")
    remediation_add.add_argument("--id", required=True)
    remediation_add.add_argument("--stage-id", required=True)
    remediation_add.add_argument("--title", required=True)
    remediation_add.add_argument("--description", required=True)
    remediation_add.add_argument("--priority", default="MEDIUM")
    remediation_add.add_argument("--depends-on", default="[]")
    remediation_add.add_argument("--owner", default="")
    remediation_add.add_argument("--repository", default="")
    remediation_add.add_argument("--path", default="")
    remediation_add.add_argument("--optional", action="store_true")
    remediation_add.set_defaults(handler=command_remediation)

    remediation_update = remediation_sub.add_parser("update")
    remediation_update.add_argument("--id", required=True)
    remediation_update.add_argument("--status", required=True)
    remediation_update.set_defaults(handler=command_remediation)

    remediation_close = remediation_sub.add_parser("close")
    remediation_close.add_argument("--id", required=True)
    remediation_close.add_argument("--evidence", required=True)
    remediation_close.set_defaults(handler=command_remediation)

    remediation_reopen = remediation_sub.add_parser("reopen")
    remediation_reopen.add_argument("--id", required=True)
    remediation_reopen.add_argument("--reason", required=True)
    remediation_reopen.set_defaults(handler=command_remediation)

    remediation_evidence = remediation_sub.add_parser("record-evidence")
    remediation_evidence.add_argument("--id", required=True)
    remediation_evidence.add_argument("--description", required=True)
    remediation_evidence.add_argument("--source", required=True)
    remediation_evidence.add_argument("--verification", required=True)
    remediation_evidence.set_defaults(handler=command_remediation)

    remediation_evidence_list = remediation_sub.add_parser("evidence-list")
    remediation_evidence_list.add_argument("--id", required=True)
    remediation_evidence_list.set_defaults(handler=command_remediation)

    remediation_scope_freeze = remediation_sub.add_parser("scope-freeze")
    remediation_scope_freeze.add_argument("--id", required=True)
    remediation_scope_freeze.set_defaults(handler=command_remediation)

    accept_parser = subparsers.add_parser(
        "accept-stage",
        help="Accept the current stage using recorded evidence and explicit approval",
    )
    accept_parser.add_argument("--stage-id", required=True)
    accept_parser.add_argument(
        "--approval", required=True, help="Explicit user approval text"
    )
    accept_parser.set_defaults(handler=command_accept_stage)

    close_parser = subparsers.add_parser(
        "close-mission",
        help="Close Mission 1 after validating final evidence and explicit approval",
    )
    close_parser.add_argument(
        "--approval",
        required=True,
        help="Explicit user approval text accepting documented release limitations",
    )
    close_parser.set_defaults(handler=command_close_mission)

    args = parser.parse_args()
    try:
        return args.handler(args)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"WORKFLOW ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
