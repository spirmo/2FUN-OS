import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tools" / "workflow_guard.py"

SPEC = importlib.util.spec_from_file_location(
    "workflow_guard_under_test", MODULE_PATH
)
workflow_guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(workflow_guard)


class WorkflowGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.mission_file = self.root / "PROJECT_MISSION.md"
        self.state_file = self.root / "WORKFLOW_STATE.json"
        self.history_file = self.root / "WORKFLOW_HISTORY.jsonl"
        self.catalog_file = self.root / "MISSION_CATALOG.json"

        self.mission_file.write_text(
            "2FUN mission baseline\n", encoding="utf-8"
        )

        self.state = {
            "project": "2FUN",
            "active_mission": {
                "id": 1,
                "title": "Complete the 2FUNC core",
                "status": "ACTIVE",
                "current_stage": "WORKFLOW_CONTROL_SETUP",
                "closure_approved": False,
                "acceptance_criteria": {
                    "core_components_implemented": "UNVERIFIED"
                },
            },
            "next_action": {
                "id": "WORKFLOW_CONTROL_SETUP",
                "description": "Validate workflow commands",
                "status": "IN_PROGRESS",
            },
        }

        self.acceptance_criteria = [
            "Mission document exists and its content is checked",
            "Machine-readable workflow state is valid",
            "Append-only workflow history exists",
            "Workflow guard read-only inspection commands and controlled mission-management commands are implemented and validated",
            "Mission catalog and mission-management controls are implemented",
        ]
        self.mission = {
            "id": 1,
            "title": "Complete the 2FUNC core",
            "status": "ACTIVE",
            "approval": "APPROVED",
            "scope": {
                "in_scope": ["2FUNC core"],
                "out_of_scope": ["Exchange"],
            },
            "technical_stage_plan": {
                "status": "PENDING_APPROVAL",
                "stages": [],
            },
            "stages": [
                {
                    "id": "WORKFLOW_CONTROL_SETUP",
                    "title": "Build and validate the project workflow control system",
                    "status": "ACTIVE",
                    "acceptance": self.acceptance_criteria,
                },
                {
                    "id": "MISSION_TECHNICAL_PLAN",
                    "title": "Define and approve the evidence-based technical stage plan for 2FUNC",
                    "status": "PENDING",
                    "acceptance": [
                        "Existing completed work is distinguished from unfinished work using actual evidence",
                        "Remaining technical stages and dependencies are explicitly defined",
                        "User approves the technical stage plan",
                    ],
                },
            ],
        }
        self.catalog = {
            "schema_version": 1,
            "project": "2FUN",
            "active_mission_id": 1,
            "missions": [self.mission],
        }

        self.history_file.write_text(
            json.dumps({
                "timestamp": "2026-11-05T00:00:00+00:00",
                "event": "MISSION_BASELINE_APPROVED",
                "mission_id": 1,
            }) + "\n",
            encoding="utf-8",
        )

        self.write_json(self.state_file, self.state)
        self.write_json(self.catalog_file, self.catalog)

        self.patches = [
            patch.object(workflow_guard, "MISSION_FILE", self.mission_file),
            patch.object(workflow_guard, "STATE_FILE", self.state_file),
            patch.object(workflow_guard, "HISTORY_FILE", self.history_file),
            patch.object(workflow_guard, "CATALOG_FILE", self.catalog_file),
        ]

        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def tearDown(self):
        self.temp_dir.cleanup()

    @staticmethod
    def write_json(path, value):
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def capture(self, function, args=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = function(args)
        return result, output.getvalue()

    def test_verify_accepts_matching_active_mission(self):
        errors, state, events = workflow_guard.verify()

        self.assertEqual(errors, [])
        self.assertIsNotNone(state)
        self.assertEqual(len(events), 1)

    def test_verify_rejects_invalid_gate_history(self):
        invalid_gate_event = {
            "timestamp": "2026-12-18T00:00:00+00:00",
            "event": "WORKFLOW_GATE_TRANSITION_RECORDED",
            "mission_id": 1,
            "gate_id": "TEST_GATE",
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "gate_type": "TESTNET",
            "status": "READY",
        }
        with self.history_file.open("a", encoding="utf-8") as history:
            history.write(json.dumps(invalid_gate_event) + "\n")

        errors, state, events = workflow_guard.verify()

        self.assertIsNotNone(state)
        self.assertTrue(
            any("Gate history invalid" in error for error in errors),
            errors,
        )

    def test_verify_rejects_inactive_current_stage(self):
        self.mission["stages"][0]["status"] = "COMPLETED"
        self.write_json(self.catalog_file, self.catalog)
        errors, state, events = workflow_guard.verify()
        self.assertIsNotNone(state)
        self.assertTrue(
            any("current stage" in error.lower() for error in errors),
            errors,
        )

    def test_verify_rejects_stale_next_action(self):
        self.state["next_action"]["id"] = "BUILD_EVIDENCE_BASED_TECHNICAL_STAGE_PLAN"
        self.write_json(self.state_file, self.state)
        errors, state, events = workflow_guard.verify()
        self.assertIsNotNone(state)
        self.assertTrue(
            any("next action does not match" in error.lower() for error in errors),
            errors,
        )

    def test_missions_lists_active_mission(self):
        result, output = self.capture(workflow_guard.command_missions)

        self.assertEqual(result, 0)
        self.assertIn("ACTIVE MISSION ID: 1", output)
        self.assertIn("Complete the 2FUNC core", output)
        self.assertIn("[ACTIVE]", output)

    def test_show_mission_displays_existing_mission(self):
        args = type("Args", (), {"mission_id": "1"})()
        result, output = self.capture(
            workflow_guard.command_show_mission, args
        )

        self.assertEqual(result, 0)
        displayed = json.loads(output)
        self.assertEqual(displayed["id"], 1)
        self.assertEqual(displayed["approval"], "APPROVED")

    def test_show_mission_reports_missing_id(self):
        args = type("Args", (), {"mission_id": "999"})()
        result, output = self.capture(
            workflow_guard.command_show_mission, args
        )

        self.assertEqual(result, 1)
        self.assertIn("MISSION NOT FOUND: 999", output)

    def test_verify_rejects_catalog_active_id_mismatch(self):
        invalid_catalog = dict(self.catalog)
        invalid_catalog["active_mission_id"] = 999
        self.write_json(self.catalog_file, invalid_catalog)

        errors, state, events = workflow_guard.verify()

        self.assertIsNotNone(state)
        self.assertTrue(
            any("does not match workflow state" in error for error in errors)
        )



    def draft_data(self, mission_id=2):
        return json.dumps({
            "id": mission_id,
            "title": "Future mission draft",
            "scope": {
                "in_scope": ["Defined future work"],
                "out_of_scope": ["Unrelated work"]
            },
            "depends_on": [],
            "stages": [
                {
                    "id": "INITIAL_STAGE",
                    "title": "Initial stage",
                    "status": "PENDING",
                    "acceptance": ["Evidence is recorded"]
                }
            ],
            "technical_stage_plan": {
                "status": "PENDING_APPROVAL",
                "stages": []
            },
            "closure_approval_required": True
        })


    def test_activate_mission_preserves_previous_mission(self):
        import unittest.mock

        data = json.loads(self.draft_data())
        args = type("Args", (), {
            "data": json.dumps(data, ensure_ascii=False)
        })()
        result, output = self.capture(
            workflow_guard.command_add_mission, args
        )
        self.assertEqual(result, 0, output)

        result, output = self.capture(
            workflow_guard.command_approve_mission,
            type("Args", (), {"mission_id": "2"})(),
        )
        self.assertEqual(result, 0, output)

        catalog = json.loads(
            self.catalog_file.read_text(encoding="utf-8")
        )
        previous = next(
            item for item in catalog["missions"]
            if str(item["id"]) == "1"
        )
        previous["status"] = "CLOSED"
        original_previous = json.loads(json.dumps(previous))
        self.write_json(self.catalog_file, catalog)

        state = json.loads(
            self.state_file.read_text(encoding="utf-8")
        )
        state["active_mission"]["status"] = "CLOSED"
        self.write_json(self.state_file, state)

        old_history = self.history_file.read_text(encoding="utf-8")
        fake_events = workflow_guard.load_history()

        activation_args = type("Args", (), {
            "mission_id": "2",
            "approval": "User explicitly approved activation",
        })()

        with unittest.mock.patch.object(
            workflow_guard, "verify",
            return_value=([], state, fake_events),
        ):
            result, output = self.capture(
                workflow_guard.command_activate_mission,
                activation_args,
            )

        self.assertEqual(result, 0, output)

        new_catalog = json.loads(
            self.catalog_file.read_text(encoding="utf-8")
        )
        preserved = next(
            item for item in new_catalog["missions"]
            if str(item["id"]) == "1"
        )
        self.assertEqual(preserved, original_previous)
        self.assertEqual(new_catalog["active_mission_id"], 2)

        new_state = json.loads(
            self.state_file.read_text(encoding="utf-8")
        )
        self.assertEqual(new_state["active_mission"]["id"], 2)
        self.assertEqual(new_state["active_mission"]["status"], "ACTIVE")
        self.assertEqual(
            new_state["active_mission"]["current_stage"], "INITIAL_STAGE"
        )
        self.assertEqual(new_state["next_action"]["status"], "IN_PROGRESS")

        events = workflow_guard.load_history()
        self.assertTrue(
            self.history_file.read_text(encoding="utf-8").startswith(
                old_history
            )
        )
        self.assertEqual(
            [event["event"] for event in events[-3:]],
            [
                "MISSION_STATE_SNAPSHOT",
                "MISSION_BASELINE_APPROVED",
                "MISSION_ACTIVATED",
            ],
        )
        self.assertEqual(events[-3]["catalog_mission"], original_previous)

    def test_mission_switch_pauses_current_and_activates_approved_target(self):
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        catalog["missions"].append({
            "id": 2,
            "title": "Mission 2",
            "status": "APPROVED",
            "approval": "APPROVED",
            "depends_on": [],
            "stages": [{"id": "M2_STAGE_1", "title": "Stage 1", "status": "PENDING"}],
        })
        self.write_json(self.catalog_file, catalog)

        args = type("Args", (), {
            "mission_id": "2",
            "approval": "Explicit test approval",
        })()
        with patch.object(workflow_guard, "verify", return_value=([], self.state, [])):
            result, output = self.capture(workflow_guard.command_mission_switch, args)
        self.assertEqual(result, 0, output)

        updated_catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        old = next(m for m in updated_catalog["missions"] if str(m["id"]) == "1")
        new = next(m for m in updated_catalog["missions"] if str(m["id"]) == "2")
        self.assertEqual(old["status"], "PAUSED")
        self.assertEqual(old["paused_snapshot"]["active_mission"]["current_stage"], "WORKFLOW_CONTROL_SETUP")
        self.assertEqual(new["status"], "ACTIVE")
        self.assertEqual(updated_catalog["active_mission_id"], 2)

        updated_state = json.loads(self.state_file.read_text(encoding="utf-8"))
        self.assertEqual(updated_state["active_mission"]["id"], 2)
        self.assertEqual(updated_state["active_mission"]["status"], "ACTIVE")

    def test_mission_switch_resumes_paused_mission_at_saved_stage(self):
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        catalog["missions"].extend([
            {
                "id": 2, "title": "Mission 2", "status": "APPROVED",
                "approval": "APPROVED", "depends_on": [],
                "stages": [{"id": "M2_STAGE_1", "title": "Stage 1", "status": "PENDING"}],
            },
        ])
        self.write_json(self.catalog_file, catalog)

        with patch.object(workflow_guard, "verify", return_value=([], self.state, [])):
            result, output = self.capture(
                workflow_guard.command_mission_switch,
                type("Args", (), {"mission_id": "2", "approval": "Approved"})(),
            )
        self.assertEqual(result, 0, output)

        current_state = json.loads(self.state_file.read_text(encoding="utf-8"))
        with patch.object(workflow_guard, "verify", return_value=([], current_state, [])):
            result, output = self.capture(
                workflow_guard.command_mission_switch,
                type("Args", (), {"mission_id": "1", "approval": ""})(),
            )
        self.assertEqual(result, 0, output)

        restored = json.loads(self.state_file.read_text(encoding="utf-8"))
        self.assertEqual(restored["active_mission"]["id"], 1)
        self.assertEqual(restored["active_mission"]["status"], "ACTIVE")
        self.assertEqual(restored["active_mission"]["current_stage"], "WORKFLOW_CONTROL_SETUP")
        self.assertEqual(restored["next_action"]["id"], "WORKFLOW_CONTROL_SETUP")

    def test_mission_switch_does_not_modify_closed_mission(self):
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        catalog["missions"][0]["status"] = "CLOSED"
        self.state["active_mission"]["status"] = "CLOSED"
        self.write_json(self.catalog_file, catalog)
        self.write_json(self.state_file, self.state)

        catalog["missions"].append({
            "id": 2, "title": "Mission 2", "status": "APPROVED",
            "approval": "APPROVED", "depends_on": [],
            "stages": [{"id": "M2_STAGE_1", "title": "Stage 1", "status": "PENDING"}],
        })
        self.write_json(self.catalog_file, catalog)
        before = json.loads(json.dumps(catalog["missions"][0]))

        with patch.object(workflow_guard, "verify", return_value=([], self.state, [])):
            result, output = self.capture(
                workflow_guard.command_mission_switch,
                type("Args", (), {"mission_id": "2", "approval": "Approved"})(),
            )
        self.assertEqual(result, 0, output)

        after_catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        after = next(m for m in after_catalog["missions"] if str(m["id"]) == "1")
        self.assertEqual(after, before)

    def test_activate_mission_rejects_unapproved_draft(self):
        import unittest.mock

        result, output = self.capture(
            workflow_guard.command_add_mission,
            type("Args", (), {"data": self.draft_data()})(),
        )
        self.assertEqual(result, 0, output)

        before_catalog = self.catalog_file.read_bytes()
        before_state = self.state_file.read_bytes()
        before_history = self.history_file.read_bytes()

        with unittest.mock.patch.object(
            workflow_guard, "verify",
            return_value=([], {}, workflow_guard.load_history()),
        ):
            result, output = self.capture(
                workflow_guard.command_activate_mission,
                type("Args", (), {
                    "mission_id": "2",
                    "approval": "Approved",
                })(),
            )

        self.assertEqual(result, 1)
        self.assertIn("explicitly APPROVED", output)
        self.assertEqual(self.catalog_file.read_bytes(), before_catalog)
        self.assertEqual(self.state_file.read_bytes(), before_state)
        self.assertEqual(self.history_file.read_bytes(), before_history)

    def test_add_mission_rejects_unknown_dependency(self):
        before_catalog = self.catalog_file.read_bytes()
        before_history = self.history_file.read_bytes()

        data = json.loads(self.draft_data())
        data["depends_on"] = [999]

        result, output = self.capture(
            workflow_guard.command_add_mission,
            type("Args", (), {
                "data": json.dumps(data, ensure_ascii=False)
            })(),
        )

        self.assertEqual(result, 1)
        self.assertIn("does not exist", output)
        self.assertEqual(self.catalog_file.read_bytes(), before_catalog)
        self.assertEqual(self.history_file.read_bytes(), before_history)

    def test_add_mission_creates_draft(self):
        args = type("Args", (), {"data": self.draft_data()})()
        result, output = self.capture(
            workflow_guard.command_add_mission, args
        )

        self.assertEqual(result, 0, output)
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        created = next(
            item for item in catalog["missions"] if item["id"] == 2
        )
        self.assertEqual(created["status"], "DRAFT")
        self.assertEqual(created["approval"], "PENDING")
        self.assertEqual(catalog["active_mission_id"], 1)

        events = workflow_guard.load_history()
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["event"], "MISSION_DRAFT_CREATED")
        self.assertEqual(events[-1]["mission_id"], 2)

    def test_add_mission_rejects_duplicate_id(self):
        original_catalog = self.catalog_file.read_text(encoding="utf-8")
        original_history = self.history_file.read_text(encoding="utf-8")
        args = type("Args", (), {"data": self.draft_data(1)})()

        result, output = self.capture(
            workflow_guard.command_add_mission, args
        )

        self.assertEqual(result, 1)
        self.assertIn("already exists", output.lower())
        self.assertEqual(
            self.catalog_file.read_text(encoding="utf-8"),
            original_catalog
        )
        self.assertEqual(
            self.history_file.read_text(encoding="utf-8"),
            original_history
        )

    def test_add_mission_rejects_incomplete_data(self):
        original_catalog = self.catalog_file.read_text(encoding="utf-8")
        original_history = self.history_file.read_text(encoding="utf-8")
        args = type("Args", (), {
            "data": json.dumps({"id": 2, "title": "Incomplete"})
        })()

        result, output = self.capture(
            workflow_guard.command_add_mission, args
        )

        self.assertEqual(result, 1)
        self.assertEqual(
            self.catalog_file.read_text(encoding="utf-8"),
            original_catalog
        )
        self.assertEqual(
            self.history_file.read_text(encoding="utf-8"),
            original_history
        )

    def test_add_mission_preserves_active_mission_and_state(self):
        original_state = self.state_file.read_text(encoding="utf-8")
        args = type("Args", (), {"data": self.draft_data()})()

        self.capture(workflow_guard.command_add_mission, args)

        state = json.loads(self.state_file.read_text(encoding="utf-8"))
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        self.assertEqual(state, self.state)
        self.assertEqual(catalog["active_mission_id"], 1)
        self.assertEqual(
            self.catalog["missions"][0]["status"], "ACTIVE"
        )
        self.assertEqual(
            original_state,
            self.state_file.read_text(encoding="utf-8")
        )


    def test_approve_mission_approves_draft(self):
        create_args = type("Args", (), {"data": self.draft_data()})()
        create_result, create_output = self.capture(
            workflow_guard.command_add_mission, create_args
        )
        self.assertEqual(create_result, 0, create_output)

        args = type("Args", (), {"mission_id": "2"})()
        result, output = self.capture(
            workflow_guard.command_approve_mission, args
        )

        self.assertEqual(result, 0, output)
        catalog = json.loads(
            self.catalog_file.read_text(encoding="utf-8")
        )
        approved = next(
            item for item in catalog["missions"] if item["id"] == 2
        )
        self.assertEqual(approved["status"], "APPROVED")
        self.assertEqual(approved["approval"], "APPROVED")
        self.assertEqual(catalog["active_mission_id"], 1)

        events = workflow_guard.load_history()
        self.assertEqual(events[-1]["event"], "MISSION_APPROVED")
        self.assertEqual(events[-1]["mission_id"], 2)

    def test_approve_mission_rejects_missing_id(self):
        original_catalog = self.catalog_file.read_text(encoding="utf-8")
        original_history = self.history_file.read_text(encoding="utf-8")

        args = type("Args", (), {"mission_id": "999"})()
        result, output = self.capture(
            workflow_guard.command_approve_mission, args
        )

        self.assertEqual(result, 1)
        self.assertIn("MISSION NOT FOUND", output)
        self.assertEqual(
            self.catalog_file.read_text(encoding="utf-8"),
            original_catalog,
        )
        self.assertEqual(
            self.history_file.read_text(encoding="utf-8"),
            original_history,
        )

    def test_approve_mission_rejects_active_mission(self):
        original_catalog = self.catalog_file.read_text(encoding="utf-8")
        original_history = self.history_file.read_text(encoding="utf-8")

        args = type("Args", (), {"mission_id": "1"})()
        result, output = self.capture(
            workflow_guard.command_approve_mission, args
        )

        self.assertEqual(result, 1)
        self.assertIn("not a pending draft", output.lower())
        self.assertEqual(
            self.catalog_file.read_text(encoding="utf-8"),
            original_catalog,
        )
        self.assertEqual(
            self.history_file.read_text(encoding="utf-8"),
            original_history,
        )

    def test_approve_mission_rejects_repeated_approval(self):
        create_args = type("Args", (), {"data": self.draft_data()})()
        create_result, create_output = self.capture(
            workflow_guard.command_add_mission, create_args
        )
        self.assertEqual(create_result, 0, create_output)

        args = type("Args", (), {"mission_id": "2"})()
        first_result, first_output = self.capture(
            workflow_guard.command_approve_mission, args
        )
        self.assertEqual(first_result, 0, first_output)

        history_after_first = self.history_file.read_text(encoding="utf-8")
        second_result, second_output = self.capture(
            workflow_guard.command_approve_mission, args
        )

        self.assertEqual(second_result, 1)
        self.assertIn("not a pending draft", second_output.lower())
        self.assertEqual(
            self.history_file.read_text(encoding="utf-8"),
            history_after_first,
        )



    def evidence_data(self):
        return json.dumps([
            "Mission document reviewed",
            "Workflow state JSON validated",
            "Existing history JSONL inspected",
            "Workflow commands and their tests inspected",
            "Mission catalog and management commands inspected",
        ])

    def test_record_stage_evidence_appends_all_criteria_without_state_changes(self):
        catalog_before = self.catalog_file.read_bytes()
        state_before = self.state_file.read_bytes()
        history_before = self.history_file.read_text(encoding="utf-8")

        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "evidence": self.evidence_data(),
        })()

        result, output = self.capture(
            workflow_guard.command_record_stage_evidence, args
        )

        self.assertEqual(result, 0, output)
        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]
        event = events[-1]

        self.assertEqual(event["event"], "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED")
        self.assertEqual(event["mission_id"], 1)
        self.assertEqual(event["stage_id"], "WORKFLOW_CONTROL_SETUP")
        self.assertEqual(
            event["stage_status"],
            "EVIDENCE_RECORDED_PENDING_USER_ACCEPTANCE",
        )
        self.assertEqual(
            [item["criterion"] for item in event["acceptance_evidence"]],
            self.acceptance_criteria,
        )
        self.assertEqual(
            [item["evidence"] for item in event["acceptance_evidence"]],
            json.loads(self.evidence_data()),
        )
        self.assertTrue(
            self.history_file.read_text(encoding="utf-8").startswith(history_before)
        )
        self.assertEqual(self.catalog_file.read_bytes(), catalog_before)
        self.assertEqual(self.state_file.read_bytes(), state_before)

        catalog_after = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        stages = catalog_after["missions"][0]["stages"]
        self.assertEqual(stages[0]["status"], "ACTIVE")
        self.assertEqual(stages[1]["status"], "PENDING")

    def test_record_stage_evidence_rejects_incomplete_evidence(self):
        history_before = self.history_file.read_bytes()
        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "evidence": json.dumps(["only one evidence"]),
        })()

        result, output = self.capture(
            workflow_guard.command_record_stage_evidence, args
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history_file.read_bytes(), history_before)

    def test_record_stage_evidence_rejects_unknown_or_inactive_stage(self):
        history_before = self.history_file.read_bytes()
        evidence = self.evidence_data()

        unknown_args = type("Args", (), {
            "stage_id": "UNKNOWN_STAGE",
            "evidence": evidence,
        })()
        result, _ = self.capture(
            workflow_guard.command_record_stage_evidence, unknown_args
        )
        self.assertEqual(result, 1)
        self.assertEqual(self.history_file.read_bytes(), history_before)

        self.mission["stages"][1]["status"] = "PENDING"
        inactive_args = type("Args", (), {
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "evidence": evidence,
        })()
        result, _ = self.capture(
            workflow_guard.command_record_stage_evidence, inactive_args
        )
        self.assertEqual(result, 1)
        self.assertEqual(self.history_file.read_bytes(), history_before)

    def test_record_stage_evidence_rejects_duplicate_event(self):
        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "evidence": self.evidence_data(),
        })()

        first_result, first_output = self.capture(
            workflow_guard.command_record_stage_evidence, args
        )
        self.assertEqual(first_result, 0, first_output)
        history_after_first = self.history_file.read_bytes()

        second_result, second_output = self.capture(
            workflow_guard.command_record_stage_evidence, args
        )

        self.assertEqual(second_result, 1)
        self.assertEqual(self.history_file.read_bytes(), history_after_first)


    def record_current_stage_evidence(self):
        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "evidence": self.evidence_data(),
        })()
        result, output = self.capture(
            workflow_guard.command_record_stage_evidence, args
        )
        self.assertEqual(result, 0, output)

    def accept_current_stage(self, approval="I explicitly approve this stage."):
        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "approval": approval,
        })()
        return self.capture(workflow_guard.command_accept_stage, args)

    def _valid_existing_work_assessment(self):
        return {
            "sources": {
                key: {"status": "REVIEWED", "details": f"Reviewed {key} evidence"}
                for key in workflow_guard.EXISTING_WORK_SOURCE_KEYS
            },
            "summary": "Relevant existing work assessed before stage acceptance.",
            "reusable_work": ["Existing workflow guard and regression tests"],
            "gaps": ["No assessment for an unavailable external source"],
            "limitations": ["Archived sources not accessible in this execution are marked UNKNOWN"],
        }

    def _record_existing_work_assessment(self):
        args = type("Args", (), {
            "mission_id": "1",
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "assessment": json.dumps(self._valid_existing_work_assessment()),
        })()
        return self.capture(workflow_guard.command_record_existing_work_assessment, args)

    def test_new_mission_defaults_existing_work_policy_to_disabled(self):
        data = self.valid_mission_data(2) if hasattr(self, "valid_mission_data") else None
        if data is None:
            data = {
                "id": 2, "title": "Mission 2", "scope": {"in_scope": ["core"], "out_of_scope": ["exchange"]},
                "depends_on": [], "stages": [{"id": "M2-01", "title": "Stage 1", "acceptance": ["evidence"]}],
                "technical_stage_plan": {"stages": []}, "closure_approval_required": True,
            }
        result = workflow_guard._validate_draft_data(data, {"1"})
        self.assertEqual(result["existing_work_first_policy"], "DISABLED")

    def test_draft_rejects_invalid_existing_work_policy(self):
        data = {
            "id": 2, "title": "Mission 2", "scope": {"in_scope": ["core"], "out_of_scope": ["exchange"]},
            "depends_on": [], "stages": [{"id": "M2-01", "title": "Stage 1", "acceptance": ["evidence"]}],
            "technical_stage_plan": {"stages": []}, "closure_approval_required": True,
            "existing_work_first_policy": "MAYBE",
        }
        with self.assertRaisesRegex(ValueError, "existing_work_first_policy"):
            workflow_guard._validate_draft_data(data, {"1"})

    def test_mission_list_explicitly_displays_disabled_policy_for_legacy_mission(self):
        result, output = self.capture(workflow_guard.command_missions)
        self.assertEqual(result, 0, output)
        self.assertIn("existing_work_first_policy=DISABLED", output)
        self.assertNotIn("existing_work_first_policy", self.catalog["missions"][0])

    def test_show_mission_displays_disabled_without_mutating_legacy_catalog(self):
        args = type("Args", (), {"mission_id": "1"})()
        result, output = self.capture(workflow_guard.command_show_mission, args)
        self.assertEqual(result, 0, output)
        self.assertIn('"existing_work_first_policy": "DISABLED"', output)
        self.assertNotIn("existing_work_first_policy", json.loads(self.catalog_file.read_text())["missions"][0])

    def test_policy_change_is_per_mission_and_recorded_with_approval(self):
        args = type("Args", (), {"mission_id": "1", "policy": "ENABLED", "approval": "I approve enabling the policy."})()
        result, output = self.capture(workflow_guard.command_set_existing_work_policy, args)
        self.assertEqual(result, 0, output)
        mission = json.loads(self.catalog_file.read_text())["missions"][0]
        self.assertEqual(mission["existing_work_first_policy"], "ENABLED")
        event = json.loads(self.history_file.read_text().splitlines()[-1])
        self.assertEqual(event["event"], "WORKFLOW_EXISTING_WORK_POLICY_CHANGED")
        self.assertEqual(event["approval"], "USER_EXPLICIT_APPROVAL")

    def test_enabled_policy_blocks_stage_acceptance_without_assessment(self):
        catalog = json.loads(self.catalog_file.read_text())
        catalog["missions"][0]["existing_work_first_policy"] = "ENABLED"
        self.write_json(self.catalog_file, catalog)
        self.record_current_stage_evidence()
        before = (self.state_file.read_bytes(), self.catalog_file.read_bytes(), self.history_file.read_bytes())
        result, output = self.accept_current_stage()
        self.assertEqual(result, 1, output)
        self.assertIn("existing-work assessment is required", output)
        self.assertEqual(before, (self.state_file.read_bytes(), self.catalog_file.read_bytes(), self.history_file.read_bytes()))

    def test_enabled_policy_accepts_only_after_valid_assessment(self):
        catalog = json.loads(self.catalog_file.read_text())
        catalog["missions"][0]["existing_work_first_policy"] = "ENABLED"
        self.write_json(self.catalog_file, catalog)
        assessment_result, assessment_output = self._record_existing_work_assessment()
        self.assertEqual(assessment_result, 0, assessment_output)
        self.record_current_stage_evidence()
        result, output = self.accept_current_stage()
        self.assertEqual(result, 0, output)

    def test_assessment_rejects_inaccessible_sources_without_explicit_unknown_status(self):
        catalog = json.loads(self.catalog_file.read_text())
        catalog["missions"][0]["existing_work_first_policy"] = "ENABLED"
        self.write_json(self.catalog_file, catalog)
        assessment = self._valid_existing_work_assessment()
        assessment["sources"]["archived_conversations"] = {"status": "REVIEWED", "details": "Not accessible"}
        args = type("Args", (), {"mission_id": "1", "stage_id": "WORKFLOW_CONTROL_SETUP", "assessment": json.dumps(assessment)})()
        before = self.history_file.read_bytes()
        result, output = self.capture(workflow_guard.command_record_existing_work_assessment, args)
        self.assertEqual(result, 1, output)
        self.assertEqual(before, self.history_file.read_bytes())

    def test_accept_stage_updates_catalog_state_and_history_after_evidence(self):
        self.record_current_stage_evidence()
        approval = (
            "مرحلهٔ WORKFLOW_CONTROL_SETUP را تأیید می‌کنم و "
            "اجازهٔ ورود به MISSION_TECHNICAL_PLAN را می‌دهم."
        )

        result, output = self.accept_current_stage(approval)

        self.assertEqual(result, 0, output)

        state = json.loads(self.state_file.read_text(encoding="utf-8"))
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]

        stages = catalog["missions"][0]["stages"]
        self.assertEqual(stages[0]["status"], "COMPLETED")
        self.assertEqual(stages[1]["status"], "ACTIVE")
        self.assertEqual(
            state["active_mission"]["current_stage"],
            "MISSION_TECHNICAL_PLAN",
        )
        self.assertEqual(
            state["next_action"]["id"],
            "BUILD_EVIDENCE_BASED_TECHNICAL_STAGE_PLAN",
        )
        self.assertEqual(state["active_mission"]["status"], "ACTIVE")
        self.assertFalse(state["active_mission"]["closure_approved"])
        self.assertEqual(events[-1]["event"], "WORKFLOW_STAGE_ACCEPTED")
        self.assertEqual(events[-1]["approval_text"], approval)

    def test_accept_stage_rejects_missing_evidence_without_changes(self):
        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )

        result, output = self.accept_current_stage()

        self.assertEqual(result, 1, output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )

    def test_accept_stage_rejects_blank_approval_without_changes(self):
        self.record_current_stage_evidence()
        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )

        result, output = self.accept_current_stage("   ")

        self.assertEqual(result, 1, output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )

    def test_accept_stage_rejects_duplicate_acceptance_without_changes(self):
        self.record_current_stage_evidence()
        first_result, first_output = self.accept_current_stage()
        self.assertEqual(first_result, 0, first_output)

        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )
        second_result, second_output = self.accept_current_stage()

        self.assertEqual(second_result, 1)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )

    def test_accept_stage_rejects_non_pending_next_stage_without_changes(self):
        self.record_current_stage_evidence()
        self.mission["stages"][1]["status"] = "ACTIVE"
        self.write_json(self.catalog_file, self.catalog)

        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )
        result, output = self.accept_current_stage()

        self.assertEqual(result, 1, output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )

    def test_accept_stage_rolls_back_files_when_transactional_replace_fails(self):
        self.record_current_stage_evidence()
        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )
        original_replace = workflow_guard.os.replace
        injected = {"done": False}

        def fail_catalog_once(source, destination):
            if destination == self.catalog_file and not injected["done"]:
                injected["done"] = True
                raise OSError("simulated catalog replace failure")
            return original_replace(source, destination)

        args = type("Args", (), {
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "approval": "I explicitly approve this stage.",
        })()

        with patch.object(
            workflow_guard.os, "replace", side_effect=fail_catalog_once
        ):
            result, output = self.capture(
                workflow_guard.command_accept_stage, args
            )

        self.assertTrue(injected["done"])
        self.assertEqual(result, 1)
        self.assertIn("STAGE ACCEPTANCE FAILED", output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )


    def technical_plan_data(self):
        ids = [
            "VALUE_OPERATION_INTEGRITY_IDEMPOTENCY",
            "CENTRAL_DATABASE_LIFECYCLE",
            "PERSISTENT_RELEASE_ISSUANCE",
            "ECONOMIC_SUPPLY_INTEGRATION",
            "DOCUMENTATION_RELEASE_READINESS",
            "FINAL_ASSESSMENT_MISSION_APPROVAL",
        ]
        titles = [
            "Complete value operation integrity and idempotency",
            "Verify the central database lifecycle",
            "Verify persistent release and issuance coordination",
            "Integrate and validate economic and supply rules",
            "Complete documentation and release readiness",
            "Perform final assessment and obtain mission approval",
        ]
        descriptions = [
            "Verify remaining operation identity, integrity and idempotency paths.",
            "Verify actual startup migrations and the central database schema lifecycle.",
            "Verify persistent release state, issuance limits and duplicate prevention.",
            "Validate approved value, ledger, settlement and supply rules together.",
            "Complete technical and operational documentation and release checks.",
            "Assess mission acceptance evidence; keep mission closure separately approved.",
        ]
        acceptance = [
            [
                "Remaining operation identity and idempotency paths are verified with focused tests",
                "Repeated or conflicting operations cannot create inconsistent ledger state",
            ],
            [
                "Central database startup executes registered migrations",
                "Schema creation and migration rerun are verified as idempotent",
            ],
            [
                "Release state persists across restart",
                "Issuance limits and duplicate release prevention are tested",
            ],
            [
                "Approved value and supply rules are validated across integrated paths",
                "Existing passing tests are reused and uncovered integration paths are tested",
            ],
            [
                "Technical and operational documentation is complete",
                "Release checks verify public outputs do not disclose the base price",
            ],
            [
                "Every mission acceptance criterion has recorded evidence",
                "Final mission closure is separately reviewed and explicitly approved",
            ],
        ]
        dependencies = [
            [],
            [ids[0]],
            [ids[1]],
            [ids[0], ids[1], ids[2]],
            [ids[3]],
            [ids[4]],
        ]
        return [
            {
                "id": ids[i],
                "title": titles[i],
                "description": descriptions[i],
                "depends_on": dependencies[i],
                "acceptance": acceptance[i],
            }
            for i in range(6)
        ]

    def advance_to_technical_plan(self):
        self.record_current_stage_evidence()
        result, output = self.accept_current_stage()
        self.assertEqual(result, 0, output)

    def record_technical_plan(self, plan=None):
        if plan is None:
            plan = self.technical_plan_data()
        args = type("Args", (), {
            "plan": json.dumps(plan, ensure_ascii=False),
        })()
        return self.capture(
            workflow_guard.command_record_technical_plan,
            args,
        )

    def record_technical_plan_evidence(self):
        args = type("Args", (), {
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "evidence": json.dumps([
                "Completed and unfinished work was separated using recorded implementation and test evidence.",
                "The six technical stages and their dependencies were defined and recorded.",
                "The user explicitly approved the six-stage technical plan in this conversation.",
            ], ensure_ascii=False),
        })()
        return self.capture(
            workflow_guard.command_record_stage_evidence,
            args,
        )

    def test_record_technical_plan_persists_pending_plan_and_history(self):
        self.advance_to_technical_plan()

        result, output = self.record_technical_plan()
        self.assertEqual(result, 0, output)

        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        plan = catalog["missions"][0]["technical_stage_plan"]
        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]

        self.assertEqual(plan["status"], "PENDING_APPROVAL")
        self.assertEqual(len(plan["stages"]), 6)
        self.assertEqual(
            plan["stages"][0]["id"],
            "VALUE_OPERATION_INTEGRITY_IDEMPOTENCY",
        )
        self.assertEqual(
            events[-1]["event"],
            "WORKFLOW_TECHNICAL_PLAN_RECORDED",
        )

    def test_record_technical_plan_rejects_empty_plan_without_changes(self):
        self.advance_to_technical_plan()
        invalid_plan = []

        before = (
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )
        result, output = self.record_technical_plan(invalid_plan)

        self.assertEqual(result, 1, output)
        self.assertEqual(
            before,
            (
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )

    def test_record_technical_plan_accepts_one_stage(self):
        self.advance_to_technical_plan()
        plan = self.technical_plan_data()[:1]
        result, output = self.record_technical_plan(plan)
        self.assertEqual(result, 0, output)

    def test_record_technical_plan_accepts_three_stages(self):
        self.advance_to_technical_plan()
        plan = self.technical_plan_data()[:3]
        result, output = self.record_technical_plan(plan)
        self.assertEqual(result, 0, output)

    def test_final_stage_acceptance_activates_approved_technical_plan(self):
        self.advance_to_technical_plan()

        result, output = self.record_technical_plan()
        self.assertEqual(result, 0, output)

        result, output = self.record_technical_plan_evidence()
        self.assertEqual(result, 0, output)

        approval = "نقشه فنی شش‌مرحله‌ای را صریحاً تأیید می‌کنم."
        args = type("Args", (), {
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "approval": approval,
        })()
        result, output = self.capture(
            workflow_guard.command_accept_stage,
            args,
        )
        self.assertEqual(result, 0, output)

        state = json.loads(self.state_file.read_text(encoding="utf-8"))
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]

        mission = catalog["missions"][0]
        stages = mission["stages"]
        technical_stages = stages[2:]

        self.assertEqual(stages[0]["status"], "COMPLETED")
        self.assertEqual(stages[1]["status"], "COMPLETED")
        self.assertEqual(len(technical_stages), 6)
        self.assertEqual(technical_stages[0]["status"], "ACTIVE")
        self.assertTrue(
            all(item["status"] == "PENDING" for item in technical_stages[1:])
        )
        self.assertEqual(
            mission["technical_stage_plan"]["status"],
            "APPROVED",
        )
        self.assertEqual(
            state["active_mission"]["current_stage"],
            "VALUE_OPERATION_INTEGRITY_IDEMPOTENCY",
        )
        self.assertEqual(state["active_mission"]["status"], "ACTIVE")
        self.assertFalse(state["active_mission"]["closure_approved"])
        self.assertEqual(events[-2]["event"], "WORKFLOW_STAGE_ACCEPTED")
        self.assertEqual(
            events[-1]["event"],
            "WORKFLOW_TECHNICAL_PLAN_APPROVED",
        )
        self.assertEqual(events[-1]["approval_text"], approval)

    def test_final_stage_acceptance_rejects_missing_technical_plan(self):
        self.advance_to_technical_plan()

        result, output = self.record_technical_plan_evidence()
        self.assertEqual(result, 0, output)

        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )
        args = type("Args", (), {
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "approval": "I explicitly approve this stage.",
        })()
        result, output = self.capture(
            workflow_guard.command_accept_stage,
            args,
        )

        self.assertEqual(result, 1, output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )


    def activate_first_technical_stage(self):
        self.advance_to_technical_plan()

        result, output = self.record_technical_plan()
        self.assertEqual(result, 0, output)

        result, output = self.record_technical_plan_evidence()
        self.assertEqual(result, 0, output)

        approval_args = type("Args", (), {
            "stage_id": "MISSION_TECHNICAL_PLAN",
            "approval": "I explicitly approve the technical plan.",
        })()
        result, output = self.capture(
            workflow_guard.command_accept_stage,
            approval_args,
        )
        self.assertEqual(result, 0, output)

        state = json.loads(self.state_file.read_text(encoding="utf-8"))
        current_stage_id = state["active_mission"]["current_stage"]
        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        mission = catalog["missions"][0]
        current_stage = next(
            item for item in mission["stages"]
            if item["id"] == current_stage_id
        )

        evidence_args = type("Args", (), {
            "stage_id": current_stage_id,
            "evidence": json.dumps(current_stage["acceptance"], ensure_ascii=False),
        })()
        result, output = self.capture(
            workflow_guard.command_record_stage_evidence,
            evidence_args,
        )
        self.assertEqual(result, 0, output)

        accept_args = type("Args", (), {
            "stage_id": current_stage_id,
            "approval": "I explicitly approve this technical stage.",
        })()
        result, output = self.capture(
            workflow_guard.command_accept_stage,
            accept_args,
        )
        self.assertEqual(result, 0, output)

    def test_accepting_technical_stage_synchronizes_both_stage_lists(self):
        self.activate_first_technical_stage()

        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        mission = catalog["missions"][0]
        main_status = {
            item["id"]: item["status"]
            for item in mission["stages"]
        }
        plan_status = {
            item["id"]: item["status"]
            for item in mission["technical_stage_plan"]["stages"]
        }

        self.assertEqual(plan_status, {
            stage_id: main_status[stage_id]
            for stage_id in plan_status
        })
        self.assertEqual(
            main_status["VALUE_OPERATION_INTEGRITY_IDEMPOTENCY"],
            "COMPLETED",
        )
        self.assertEqual(
            main_status["CENTRAL_DATABASE_LIFECYCLE"],
            "ACTIVE",
        )

    def test_verify_rejects_technical_plan_status_mismatch(self):
        self.activate_first_technical_stage()

        catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        plan_stage = catalog["missions"][0]["technical_stage_plan"]["stages"][0]
        plan_stage["status"] = "PENDING"
        self.write_json(self.catalog_file, catalog)

        errors, state, events = workflow_guard.verify()

        self.assertIsNotNone(state)
        self.assertTrue(
            any("technical plan stage status mismatch" in error.lower()
                for error in errors),
            errors,
        )


    def run_remediation(self, action, **kwargs):
        args = type("Args", (), {"action": action, **kwargs})()
        return self.capture(workflow_guard.command_remediation, args)

    def add_remediation(self, item_id, **kwargs):
        defaults = {
            "id": item_id,
            "stage_id": "WORKFLOW_CONTROL_SETUP",
            "title": f"Fix {item_id}",
            "description": "Test remediation item",
            "priority": "HIGH",
            "depends_on": "[]",
            "owner": "test",
            "repository": "2FUN-OS",
            "path": "tools/workflow_guard.py",
            "optional": False,
        }
        defaults.update(kwargs)
        return self.run_remediation("add", **defaults)

    def test_ad001_scope_freeze_records_snapshot_and_detects_change(self):
        result, output = self.add_remediation(
            "NATIVE_LEDGER_AD001",
            title="Establish one official Native Ledger",
            description="Fixed AD001 scope for testing",
            stage_id="WORKFLOW_CONTROL_SETUP",
        )
        self.assertEqual(result, 0, output)

        result, output = self.run_remediation(
            "scope-freeze", id="NATIVE_LEDGER_AD001"
        )
        self.assertEqual(result, 0, output)

        errors, state, events = workflow_guard.verify()
        self.assertEqual(errors, [], errors)

        freeze = [
            event for event in events
            if event.get("event") == "AD001_SCOPE_FREEZE_APPROVED"
        ]
        self.assertEqual(len(freeze), 1)
        self.assertEqual(
            set(freeze[0]["scope_snapshot"]),
            set(workflow_guard.AD001_SCOPE_FIELDS),
        )

        changed = dict(
            workflow_guard._remediation_records(events, 1)["NATIVE_LEDGER_AD001"]
        )
        changed["title"] = "Changed title"
        workflow_guard._record_remediation_event(1, "UPDATE", changed)

        errors, state, events = workflow_guard.verify()
        self.assertTrue(
            any("frozen scope has changed" in error.lower() for error in errors),
            errors,
        )

    def test_ad001_scope_freeze_rejects_duplicate(self):
        self.add_remediation("NATIVE_LEDGER_AD001")
        result, output = self.run_remediation(
            "scope-freeze", id="NATIVE_LEDGER_AD001"
        )
        self.assertEqual(result, 0, output)

        history_before = self.history_file.read_bytes()
        result, output = self.run_remediation(
            "scope-freeze", id="NATIVE_LEDGER_AD001"
        )
        self.assertEqual(result, 1)
        self.assertEqual(self.history_file.read_bytes(), history_before)

    def test_remediation_add_and_list(self):
        history_before = self.history_file.read_bytes()
        result, output = self.add_remediation("R-001")
        self.assertEqual(result, 0, output)
        self.assertIn("REMEDIATION ADDED: R-001", output)

        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(events[-1]["event"], "WORKFLOW_REMEDIATION_RECORDED")
        self.assertEqual(events[-1]["mission_id"], 1)
        self.assertEqual(events[-1]["action"], "ADD")
        self.assertEqual(events[-1]["item"]["id"], "R-001")
        self.assertTrue(
            self.history_file.read_bytes().startswith(history_before)
        )

        result, output = self.run_remediation("list")
        self.assertEqual(result, 0, output)
        self.assertIn("R-001", output)
        self.assertIn("OPEN", output)

    def test_remediation_evidence_is_independent_and_preserves_status(self):
        result, output = self.add_remediation("R-EVIDENCE")
        self.assertEqual(result, 0, output)

        history_before = self.history_file.read_bytes()
        result, output = self.run_remediation(
            "record-evidence",
            id="R-EVIDENCE",
            description="Six Native Ledger contract tests passed",
            source="tests/test_native_ledger_contracts_unittest.py",
            verification="python -m unittest tests.test_native_ledger_contracts_unittest -v",
        )
        self.assertEqual(result, 0, output)
        self.assertIn("REMEDIATION EVIDENCE RECORDED", output)

        events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]
        evidence_event = events[-1]
        self.assertEqual(
            evidence_event["event"],
            "WORKFLOW_REMEDIATION_EVIDENCE_RECORDED",
        )
        self.assertEqual(evidence_event["mission_id"], 1)
        self.assertEqual(evidence_event["remediation_id"], "R-EVIDENCE")
        self.assertTrue(self.history_file.read_bytes().startswith(history_before))

        remediation = workflow_guard._remediation_records(events, 1)
        self.assertEqual(remediation["R-EVIDENCE"]["status"], "OPEN")

        evidence = workflow_guard._remediation_evidence_records(
            events, 1, "R-EVIDENCE"
        )["R-EVIDENCE"]
        self.assertEqual(len(evidence), 1)
        self.assertEqual(
            evidence[0]["description"],
            "Six Native Ledger contract tests passed",
        )

        result, output = self.run_remediation(
            "evidence-list", id="R-EVIDENCE"
        )
        self.assertEqual(result, 0, output)
        self.assertIn("Six Native Ledger contract tests passed", output)

    def test_remediation_evidence_rejects_unknown_id_without_history_change(self):
        history_before = self.history_file.read_bytes()
        result, output = self.run_remediation(
            "record-evidence",
            id="R-UNKNOWN",
            description="Test evidence",
            source="test",
            verification="test command",
        )
        self.assertEqual(result, 1)
        self.assertIn("Unknown remediation ID", output)
        self.assertEqual(self.history_file.read_bytes(), history_before)

    def test_remediation_status_close_and_reopen(self):
        result, output = self.add_remediation("R-002")
        self.assertEqual(result, 0, output)

        result, output = self.run_remediation(
            "update", id="R-002", status="IN_PROGRESS"
        )
        self.assertEqual(result, 0, output)

        result, output = self.run_remediation(
            "update", id="R-002", status="READY_FOR_REVIEW"
        )
        self.assertEqual(result, 0, output)

        result, output = self.run_remediation(
            "close", id="R-002", evidence="Targeted verification passed"
        )
        self.assertEqual(result, 0, output)
        self.assertIn("CLOSED", output)

        result, output = self.run_remediation(
            "reopen", id="R-002", reason="Regression discovered"
        )
        self.assertEqual(result, 0, output)
        self.assertIn("OPEN", output)

        records = workflow_guard._remediation_records(
            workflow_guard.load_history(), 1
        )
        self.assertEqual(records["R-002"]["status"], "OPEN")
        self.assertEqual(
            records["R-002"]["reopen_reason"], "Regression discovered"
        )

    def test_remediation_dependency_blocks_closure(self):
        result, output = self.add_remediation("R-BASE")
        self.assertEqual(result, 0, output)

        result, output = self.add_remediation(
            "R-CHILD", depends_on='["R-BASE"]'
        )
        self.assertEqual(result, 0, output)

        result, output = self.run_remediation(
            "update", id="R-CHILD", status="READY_FOR_REVIEW"
        )
        self.assertEqual(result, 0, output)

        history_before = self.history_file.read_bytes()
        result, output = self.run_remediation(
            "close", id="R-CHILD", evidence="Child fix checked"
        )
        self.assertEqual(result, 1)
        self.assertIn("dependencies must be CLOSED", output)
        self.assertEqual(self.history_file.read_bytes(), history_before)

    def test_required_remediation_blocks_stage_acceptance(self):
        self.record_current_stage_evidence()

        result, output = self.add_remediation("R-BLOCKER")
        self.assertEqual(result, 0, output)

        history_before_acceptance = self.history_file.read_bytes()
        result, output = self.accept_current_stage()
        self.assertEqual(result, 1)
        self.assertIn("required remediation items remain open", output)
        self.assertEqual(
            self.history_file.read_bytes(), history_before_acceptance
        )

    def test_optional_remediation_does_not_block_stage_acceptance(self):
        self.record_current_stage_evidence()

        result, output = self.add_remediation("R-OPTIONAL", optional=True)
        self.assertEqual(result, 0, output)

        result, output = self.accept_current_stage()
        self.assertEqual(result, 0, output)
        self.assertNotIn("required remediation items remain open", output)


    def test_remediation_history_rejects_missing_mission_id(self):
        event = {
            "event": "WORKFLOW_REMEDIATION_RECORDED",
            "action": "ADD",
            "item": {"id": "R-INVALID"},
        }
        with self.assertRaisesRegex(ValueError, "mission_id is required"):
            workflow_guard._remediation_records([event])

    def test_remediation_history_rejects_invalid_action(self):
        event = {
            "event": "WORKFLOW_REMEDIATION_RECORDED",
            "mission_id": 1,
            "action": "DELETE",
            "item": {"id": "R-INVALID"},
        }
        with self.assertRaisesRegex(ValueError, "invalid action"):
            workflow_guard._remediation_records([event])

    def test_remediation_history_rejects_missing_item_id(self):
        event = {
            "event": "WORKFLOW_REMEDIATION_RECORDED",
            "mission_id": 1,
            "action": "ADD",
            "item": {},
        }
        with self.assertRaisesRegex(ValueError, "item.id is required"):
            workflow_guard._remediation_records([event])


    def test_accept_stage_rejects_malformed_remediation_history_without_changes(self):
        self.record_current_stage_evidence()

        malformed_event = {
            "event": "WORKFLOW_REMEDIATION_RECORDED",
            "action": "ADD",
            "item": {"id": "R-MALFORMED"},
        }
        with self.history_file.open("a", encoding="utf-8") as history:
            history.write(json.dumps(malformed_event) + "\n")

        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )

        with self.assertRaisesRegex(ValueError, "mission_id is required"):
            args = type("Args", (), {
                "stage_id": "WORKFLOW_CONTROL_SETUP",
                "approval": "I explicitly approve this stage.",
            })()
            workflow_guard.command_accept_stage(args)

        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )


    def test_cli_reports_malformed_remediation_history_as_workflow_error(self):
        self.record_current_stage_evidence()

        malformed_event = {
            "event": "WORKFLOW_REMEDIATION_RECORDED",
            "action": "ADD",
            "item": {"id": "R-MALFORMED"},
        }
        with self.history_file.open("a", encoding="utf-8") as history:
            history.write(json.dumps(malformed_event) + "\n")

        before = (
            self.state_file.read_bytes(),
            self.catalog_file.read_bytes(),
            self.history_file.read_bytes(),
        )

        with patch.object(
            workflow_guard.sys,
            "argv",
            [
                "workflow_guard.py",
                "accept-stage",
                "--stage-id",
                "WORKFLOW_CONTROL_SETUP",
                "--approval",
                "I explicitly approve this stage.",
            ],
        ):
            error_output = io.StringIO()
            with contextlib.redirect_stderr(error_output):
                result, output = self.capture(
                    lambda _args: workflow_guard.main()
                )
            output += error_output.getvalue()

        self.assertEqual(result, 1, output)
        self.assertIn("WORKFLOW ERROR:", output)
        self.assertIn("mission_id is required", output)
        self.assertEqual(
            before,
            (
                self.state_file.read_bytes(),
                self.catalog_file.read_bytes(),
                self.history_file.read_bytes(),
            ),
        )



# GATE_TRANSITION_REGRESSION_TESTS_V1

    def _prepare_generic_closure(self):
        state = json.loads(json.dumps(self.state))
        state["active_mission"].update({
            "id": 2,
            "title": "Generic test mission",
            "status": "ACTIVE",
            "current_stage": "FINAL_GENERIC",
            "closure_approved": False,
            "acceptance_criteria": {},
        })
        state["next_action"] = {
            "id": "FINAL_GENERIC",
            "description": "Complete generic final stage",
            "status": "IN_PROGRESS",
        }

        mission = json.loads(json.dumps(self.mission))
        mission.update({
            "id": 2,
            "title": "Generic test mission",
            "status": "ACTIVE",
            "technical_stage_plan": {
                "status": "PENDING_APPROVAL",
                "stages": [],
            },
            "stages": [
                {
                    "id": "INITIAL_GENERIC",
                    "title": "Initial stage",
                    "status": "COMPLETED",
                    "acceptance": ["Initial work completed"],
                },
                {
                    "id": "FINAL_GENERIC",
                    "title": "Final stage",
                    "status": "ACTIVE",
                    "acceptance": ["Final evidence is recorded"],
                },
            ],
        })

        catalog = {
            "schema_version": 1,
            "project": "2FUN",
            "active_mission_id": 2,
            "missions": [mission],
        }
        events = [
            {
                "timestamp": "2026-12-18T00:00:00+00:00",
                "event": "MISSION_BASELINE_APPROVED",
                "mission_id": 2,
            },
            {
                "timestamp": "2026-12-18T00:01:00+00:00",
                "event": "WORKFLOW_STAGE_ACCEPTANCE_EVIDENCE_RECORDED",
                "mission_id": 2,
                "stage_id": "FINAL_GENERIC",
                "acceptance_evidence": [
                    {
                        "criterion": "Final evidence is recorded",
                        "evidence": "Verified generic-stage evidence",
                    }
                ],
            },
        ]

        self.write_json(self.state_file, state)
        self.write_json(self.catalog_file, catalog)
        self.history_file.write_text(
            "".join(json.dumps(event) + "\n" for event in events),
            encoding="utf-8",
        )

        verify_patch = patch.object(
            workflow_guard, "verify", return_value=([], state, events)
        )
        catalog_patch = patch.object(
            workflow_guard, "load_catalog", return_value=catalog
        )
        verify_patch.start()
        catalog_patch.start()
        self.addCleanup(verify_patch.stop)
        self.addCleanup(catalog_patch.stop)
        return state, catalog, events

    def test_generic_mission_closes_using_its_own_final_stage_criteria(self):
        self._prepare_generic_closure()
        args = type("Args", (), {"approval": "Approved generic closure"})()

        result, output = self.capture(workflow_guard.command_close_mission, args)

        self.assertEqual(result, 0, output)
        self.assertIn("MISSION STATUS: CLOSED", output)

        saved_state = json.loads(self.state_file.read_text(encoding="utf-8"))
        saved_catalog = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        saved_events = [
            json.loads(line)
            for line in self.history_file.read_text(encoding="utf-8").splitlines()
        ]

        self.assertEqual(saved_state["active_mission"]["status"], "CLOSED")
        self.assertTrue(saved_state["active_mission"]["closure_approved"])
        self.assertEqual(saved_catalog["missions"][0]["status"], "CLOSED")
        self.assertEqual(saved_catalog["missions"][0]["stages"][-1]["status"], "COMPLETED")
        self.assertEqual(saved_events[-1]["event"], "MISSION_CLOSED")
        self.assertNotIn("release_limitations", saved_events[-1])

    def test_generic_mission_closure_rejects_missing_final_stage_evidence(self):
        state, catalog, events = self._prepare_generic_closure()
        events.pop()
        verify_patch = patch.object(
            workflow_guard, "verify", return_value=([], state, events)
        )
        verify_patch.start()
        self.addCleanup(verify_patch.stop)

        original_state = self.state_file.read_bytes()
        original_catalog = self.catalog_file.read_bytes()
        original_history = self.history_file.read_bytes()
        args = type("Args", (), {"approval": "Approved generic closure"})()

        result, output = self.capture(workflow_guard.command_close_mission, args)

        self.assertEqual(result, 1)
        self.assertIn("exactly one final-stage evidence event", output)
        self.assertEqual(self.state_file.read_bytes(), original_state)
        self.assertEqual(self.catalog_file.read_bytes(), original_catalog)
        self.assertEqual(self.history_file.read_bytes(), original_history)

    def test_generic_mission_closure_rejects_open_required_remediation(self):
        self._prepare_generic_closure()
        open_remediation = {
            "AD999": {
                "id": "AD999",
                "stage_id": "FINAL_GENERIC",
                "required": True,
                "status": "OPEN",
            }
        }
        remediation_patch = patch.object(
            workflow_guard, "_remediation_records", return_value=open_remediation
        )
        remediation_patch.start()
        self.addCleanup(remediation_patch.stop)

        original_state = self.state_file.read_bytes()
        original_catalog = self.catalog_file.read_bytes()
        original_history = self.history_file.read_bytes()
        args = type("Args", (), {"approval": "Approved generic closure"})()

        result, output = self.capture(workflow_guard.command_close_mission, args)

        self.assertEqual(result, 1)
        self.assertIn("required final-stage remediation remains open", output)
        self.assertEqual(self.state_file.read_bytes(), original_state)
        self.assertEqual(self.catalog_file.read_bytes(), original_catalog)
        self.assertEqual(self.history_file.read_bytes(), original_history)

    def test_generic_mission_closure_rejects_incomplete_preceding_stage(self):
        state, catalog, events = self._prepare_generic_closure()
        catalog["missions"][0]["stages"][0]["status"] = "ACTIVE"
        catalog_patch = patch.object(
            workflow_guard, "load_catalog", return_value=catalog
        )
        catalog_patch.start()
        self.addCleanup(catalog_patch.stop)

        args = type("Args", (), {"approval": "Approved generic closure"})()
        result, output = self.capture(workflow_guard.command_close_mission, args)

        self.assertEqual(result, 1)
        self.assertIn("preceding stage is not COMPLETED", output)

    def test_mission1_still_requires_its_existing_fixed_final_state(self):
        args = type("Args", (), {"approval": "Approval"})()
        verify_patch = patch.object(
            workflow_guard,
            "verify",
            return_value=([], self.state, [
                {
                    "timestamp": "2026-12-18T00:00:00+00:00",
                    "event": "MISSION_BASELINE_APPROVED",
                    "mission_id": 1,
                }
            ]),
        )
        verify_patch.start()
        self.addCleanup(verify_patch.stop)

        result, output = self.capture(workflow_guard.command_close_mission, args)

        self.assertEqual(result, 1)
        self.assertIn("mission is not in the approved final state", output)
        self.assertEqual(self.state["active_mission"]["id"], 1)


class GateTransitionRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.history = self.root / "history.jsonl"
        self.catalog = self.root / "catalog.json"
        self.state = self.root / "state.json"

        self.mission = {
            "id": 77,
            "title": "Temporary Gate test mission",
            "status": "ACTIVE",
            "stages": [{"id": "STAGE_A", "status": "ACTIVE"}],
        }
        self.catalog.write_text(json.dumps({
            "schema_version": 1,
            "project": "2FUN",
            "active_mission_id": 77,
            "missions": [self.mission],
        }), encoding="utf-8")
        self.state.write_text('{"test_state": "preserve"}', encoding="utf-8")
        self.history.write_text("", encoding="utf-8")

        for name, value in (
            ("HISTORY_FILE", self.history),
            ("CATALOG_FILE", self.catalog),
            ("STATE_FILE", self.state),
        ):
            patcher = patch.object(workflow_guard, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.temp.cleanup()

    def args(self, status, **overrides):
        from types import SimpleNamespace
        values = {
            "mission_id": 77,
            "gate_id": "TESTNET_GATE",
            "stage_id": "STAGE_A",
            "gate_type": "TESTNET",
            "status": status,
            "reason": "Waiting for prerequisites",
            "blockers": ["Network not deployed"],
            "conditions": ["Deployment approved"],
            "readiness_evidence": "Readiness checks passed",
            "execution_evidence": "Testnet deployment record",
            "verification_evidence": "Independent testnet validation",
            "approval": "Explicit test approval",
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    def test_complete_gate_lifecycle_preserves_mission_files(self):
        legacy_history = b'{ "legacy_event": true }' + bytes([10])
        self.history.write_bytes(legacy_history)
        history_prefix = self.history.read_bytes()
        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()

        self.assertEqual(
            workflow_guard.command_gate_transition(self.args("DEFERRED")), 0
        )
        self.assertEqual(
            workflow_guard.command_gate_transition(self.args("READY")), 0
        )
        self.assertEqual(
            workflow_guard.command_gate_transition(
                self.args("EXECUTED_VERIFIED")
            ), 0
        )

        records = workflow_guard._gate_records(workflow_guard.load_history())
        final = records[("77", "TESTNET_GATE")]
        self.assertEqual(final["status"], "EXECUTED_VERIFIED")
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)
        self.assertTrue(
            self.history.read_bytes().startswith(history_prefix),
            "Existing history bytes must remain unchanged",
        )

    def test_new_gate_cannot_skip_deferred(self):
        before = self.history.read_bytes()
        result = workflow_guard.command_gate_transition(self.args("READY"))
        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_gate_identity_cannot_change(self):
        self.assertEqual(
            workflow_guard.command_gate_transition(self.args("DEFERRED")), 0
        )
        before = self.history.read_bytes()
        result = workflow_guard.command_gate_transition(
            self.args("READY", gate_type="MAINNET")
        )
        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_closed_stage_is_protected(self):
        catalog = json.loads(self.catalog.read_text(encoding="utf-8"))
        catalog["missions"][0]["stages"][0]["status"] = "CLOSED"
        self.catalog.write_text(json.dumps(catalog), encoding="utf-8")

        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()
        history_before = self.history.read_bytes()

        result = workflow_guard.command_gate_transition(
            self.args("DEFERRED")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)
        self.assertEqual(self.history.read_bytes(), history_before)

    def test_existing_deferred_gate_can_progress_after_stage_closes(self):
        result = workflow_guard.command_gate_transition(
            self.args("DEFERRED")
        )
        self.assertEqual(result, 0)

        catalog = json.loads(self.catalog.read_text(encoding="utf-8"))
        catalog["missions"][0]["stages"][0]["status"] = "CLOSED"
        self.catalog.write_text(json.dumps(catalog), encoding="utf-8")

        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()
        stage_before = json.loads(catalog_before)["missions"][0]["stages"][0]

        result = workflow_guard.command_gate_transition(
            self.args("READY")
        )

        self.assertEqual(result, 0)
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)
        self.assertEqual(
            json.loads(self.catalog.read_bytes())["missions"][0]["stages"][0],
            stage_before,
        )

        records = workflow_guard._gate_records(
            workflow_guard.load_history()
        )
        self.assertEqual(
            records[("77", "TESTNET_GATE")]["status"],
            "READY",
        )

    def test_executed_gate_cannot_regress_to_ready(self):
        self.assertEqual(
            workflow_guard.command_gate_transition(self.args("DEFERRED")), 0
        )
        self.assertEqual(
            workflow_guard.command_gate_transition(self.args("READY")), 0
        )
        self.assertEqual(
            workflow_guard.command_gate_transition(
                self.args("EXECUTED_VERIFIED")
            ), 0
        )

        history_before = self.history.read_bytes()
        result = workflow_guard.command_gate_transition(
            self.args("READY")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), history_before)

    def test_completed_gate_cannot_be_registered_again(self):
        for status in ("DEFERRED", "READY", "EXECUTED_VERIFIED"):
            self.assertEqual(
                workflow_guard.command_gate_transition(self.args(status)), 0
            )

        history_before = self.history.read_bytes()
        result = workflow_guard.command_gate_transition(
            self.args("DEFERRED", reason="Attempt to recreate completed Gate")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), history_before)

    def test_closed_mission_is_protected(self):
        catalog = json.loads(self.catalog.read_text(encoding="utf-8"))
        catalog["missions"][0]["status"] = "CLOSED"
        self.catalog.write_text(json.dumps(catalog), encoding="utf-8")

        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()
        history_before = self.history.read_bytes()

        result = workflow_guard.command_gate_transition(self.args("DEFERRED"))

        self.assertEqual(result, 1)
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)
        self.assertEqual(self.history.read_bytes(), history_before)


if __name__ == "__main__":
    unittest.main()



class DecisionManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.history = self.root / "history.jsonl"
        self.catalog = self.root / "catalog.json"
        self.state = self.root / "state.json"

        self.mission = {
            "id": 77,
            "title": "Temporary decision test mission",
            "status": "ACTIVE",
            "stages": [{"id": "STAGE_A", "status": "ACTIVE"}],
        }

        self.catalog.write_text(json.dumps({
            "schema_version": 1,
            "project": "2FUN",
            "active_mission_id": 77,
            "missions": [self.mission],
        }), encoding="utf-8")

        self.state.write_text(
            '{"test_state": "preserve"}', encoding="utf-8"
        )
        self.history.write_text("", encoding="utf-8")

        for name, value in (
            ("HISTORY_FILE", self.history),
            ("CATALOG_FILE", self.catalog),
            ("STATE_FILE", self.state),
        ):
            patcher = patch.object(workflow_guard, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.temp.cleanup()

    def args(self, action, **overrides):
        from types import SimpleNamespace

        values = {
            "action": action,
            "mission_id": 77,
            "decision_id": "DECISION_001",
            "title": "Test decision",
            "description": "A test decision description",
            "rationale": "A test rationale",
            "approval": "Explicit approval",
            "reason": "Rejected for test",
            "status": "IN_PROGRESS",
            "evidence": "Execution evidence",
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    def add_decision(self):
        return workflow_guard.command_decision(self.args("add"))

    def approve_decision(self):
        return workflow_guard.command_decision(self.args("approve"))

    def test_complete_decision_lifecycle_preserves_mission_files(self):
        legacy = b'{ "legacy_event": true }\n'
        self.history.write_bytes(legacy)

        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()

        self.assertEqual(self.add_decision(), 0)
        self.assertEqual(self.approve_decision(), 0)

        self.assertEqual(
            workflow_guard.command_decision(
                self.args("execution", status="IN_PROGRESS")
            ),
            0,
        )
        self.assertEqual(
            workflow_guard.command_decision(
                self.args(
                    "execution",
                    status="COMPLETED",
                    evidence="Completion independently verified",
                )
            ),
            0,
        )

        records = workflow_guard._decision_records(
            workflow_guard.load_history()
        )
        record = records["DECISION_001"]

        self.assertEqual(record["decision_status"], "APPROVED")
        self.assertEqual(record["execution_status"], "COMPLETED")
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)
        self.assertTrue(self.history.read_bytes().startswith(legacy))

    def test_rejected_decision_cannot_be_executed(self):
        self.assertEqual(self.add_decision(), 0)
        self.assertEqual(
            workflow_guard.command_decision(self.args("reject")),
            0,
        )

        before = self.history.read_bytes()
        result = workflow_guard.command_decision(
            self.args("execution", status="IN_PROGRESS")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_execution_requires_approval(self):
        self.assertEqual(self.add_decision(), 0)
        before = self.history.read_bytes()

        result = workflow_guard.command_decision(
            self.args("execution", status="IN_PROGRESS")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_completed_execution_requires_evidence(self):
        self.assertEqual(self.add_decision(), 0)
        self.assertEqual(self.approve_decision(), 0)
        self.assertEqual(
            workflow_guard.command_decision(
                self.args("execution", status="IN_PROGRESS")
            ),
            0,
        )

        before = self.history.read_bytes()
        result = workflow_guard.command_decision(
            self.args("execution", status="COMPLETED", evidence="")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_execution_cannot_skip_in_progress(self):
        self.assertEqual(self.add_decision(), 0)
        self.assertEqual(self.approve_decision(), 0)

        before = self.history.read_bytes()
        result = workflow_guard.command_decision(
            self.args("execution", status="COMPLETED")
        )

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_final_decision_status_cannot_be_changed(self):
        self.assertEqual(self.add_decision(), 0)
        self.assertEqual(self.approve_decision(), 0)

        before = self.history.read_bytes()
        result = workflow_guard.command_decision(self.args("reject"))

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_duplicate_decision_id_is_rejected(self):
        self.assertEqual(self.add_decision(), 0)
        before = self.history.read_bytes()

        result = workflow_guard.command_decision(self.args("add"))

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_closed_mission_rejects_new_decision(self):
        catalog = json.loads(self.catalog.read_text(encoding="utf-8"))
        catalog["missions"][0]["status"] = "CLOSED"
        self.catalog.write_text(json.dumps(catalog), encoding="utf-8")

        before = self.history.read_bytes()
        result = self.add_decision()

        self.assertEqual(result, 1)
        self.assertEqual(self.history.read_bytes(), before)

    def test_decision_history_rejects_transition_without_registration(self):
        event = {
            "event": workflow_guard.DECISION_STATUS_EVENT,
            "timestamp": "2026-12-18T00:00:00+00:00",
            "mission_id": 77,
            "decision_id": "UNKNOWN",
            "status": "APPROVED",
            "approval": "Approval",
        }

        with self.assertRaises(ValueError):
            workflow_guard._decision_records([event])

    def test_decision_history_rejects_duplicate_registration(self):
        self.assertEqual(self.add_decision(), 0)
        events = workflow_guard.load_history()
        events.append(events[-1])

        with self.assertRaises(ValueError):
            workflow_guard._decision_records(events)

    def test_list_does_not_change_workflow_files(self):
        self.assertEqual(self.add_decision(), 0)

        history_before = self.history.read_bytes()
        catalog_before = self.catalog.read_bytes()
        state_before = self.state.read_bytes()

        result = workflow_guard.command_decision(
            self.args("list", mission_id=77)
        )

        self.assertEqual(result, 0)
        self.assertEqual(self.history.read_bytes(), history_before)
        self.assertEqual(self.catalog.read_bytes(), catalog_before)
        self.assertEqual(self.state.read_bytes(), state_before)



class MissionDependencyGraphTests(unittest.TestCase):
    def mission(self, mission_id, dependencies=None):
        return {
            "id": mission_id,
            "depends_on": dependencies or [],
        }

    def validate(self, missions):
        return workflow_guard._validate_mission_dependency_graph(missions)

    def test_valid_dependency_chain_is_accepted(self):
        self.validate([
            self.mission(1),
            self.mission(2, [1]),
            self.mission(3, [2]),
        ])

    def test_unknown_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            self.validate([self.mission(1, [99])])

    def test_self_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "itself"):
            self.validate([self.mission(1, [1])])

    def test_direct_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Circular"):
            self.validate([
                self.mission(1, [2]),
                self.mission(2, [1]),
            ])

    def test_indirect_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Circular"):
            self.validate([
                self.mission(1, [2]),
                self.mission(2, [3]),
                self.mission(3, [1]),
            ])

    def test_duplicate_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.validate([
                self.mission(1),
                self.mission(2, [1, 1]),
            ])
