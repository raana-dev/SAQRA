"""P5 admission contract: environment ready, author G4 confirmed, P5 not started."""
from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READINESS_JSON = ROOT / "docs/06_environment/p5_entry_readiness.json"
READINESS_MD = ROOT / "docs/06_environment/p5_entry_readiness.md"
LOCK_JSON = ROOT / "docs/00_protocol/test_lock_v1.json"
STATE_JSON = ROOT / "docs/01_tracking/state.json"
G4_MD = ROOT / "docs/01_tracking/gates/G4.md"
AUTHOR_CONFIRMED_AT = "2026-12-27T18:23:02+08:00"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


class P5AdmissionContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = _load(READINESS_JSON)
        cls.lock = _load(LOCK_JSON)
        cls.state = _load(STATE_JSON)

    def test_readiness_outcome_is_green_and_p5_has_not_started(self):
        p = self.report
        self.assertEqual(p["schema_version"], 1)
        self.assertEqual(p["artifact_id"], "P5-ENTRY-READINESS-v1")
        self.assertEqual(p["outcome"], "P5_ENTRY_READY")
        self.assertIs(p["entry_ready"], True)
        self.assertIs(p["p5_started"], False)
        self.assertIs(p["test_seen"], False)
        totals = p["check_totals"]
        self.assertEqual(totals["total_checks"], 34)
        self.assertEqual(totals["passed"], 34)
        self.assertEqual(totals["failed"], [])
        self.assertTrue(all(c["passed"] for c in p["checks"]))
        self.assertEqual(len(p["checks"]), 34)
        self.assertIn("locked_test run", p["not_performed"])
        self.assertIn("Test metric computation", p["not_performed"])

    def test_author_confirmation_is_recorded_without_allocating_test_results(self):
        p = self.report
        ac = p["author_confirmation"]
        self.assertEqual(ac["reply"], "confirmed")
        self.assertEqual(ac["confirmed_by"], "author")
        self.assertEqual(ac["confirmed_at"], AUTHOR_CONFIRMED_AT)
        self.assertEqual(ac["record"], "docs/01_tracking/gates/G4.md")
        self.assertEqual(self.lock["status"], "author_confirmed")
        lac = self.lock["author_confirmation"]
        self.assertEqual(lac["status"], "confirmed")
        self.assertIs(lac["author_confirmed"], True)
        self.assertEqual(lac["confirmed_by"], "author")
        self.assertEqual(lac["confirmed_at"], AUTHOR_CONFIRMED_AT)
        self.assertIs(self.lock["test_seen"], False)
        self.assertEqual(self.lock["locked_test_runs_completed"], 0)
        self.assertEqual(self.lock["locked_test_runs_allowed"], 1)
        md = G4_MD.read_text(encoding="utf-8")
        self.assertIn("G4 PASSED", md)
        self.assertNotIn("G4 PENDING", md)
        self.assertNotIn("当前没有作者签字", md)

    def test_dependency_deployment_and_import_origins_are_verified(self):
        p = self.report
        self.assertEqual(p["python"]["version"], "3.12.14")
        self.assertEqual(p["python"]["implementation"], "cpython")
        self.assertEqual(p["pip"]["check_returncode"], 0)
        self.assertIn("No broken requirements found", p["pip"]["check_output"])
        deps = p["dependencies"]
        self.assertEqual(len(deps), 9)
        expected = {
            "pandas": "3.0.1", "numpy": "2.3.5", "openpyxl": "3.1.5",
            "pillow": "12.3.0", "scikit-learn": "1.8.0", "scipy": "1.18.1",
            "joblib": "1.6.0", "threadpoolctl": "3.8.0", "cloudpickle": "3.1.3",
        }
        got = {d["distribution"]: d["installed"] for d in deps}
        self.assertEqual(got, expected)
        for d in deps:
            self.assertTrue(d["version_match"], d)
            self.assertTrue(d["import_ok"], d)
            self.assertTrue(d["origin_under_environment_site_packages"], d)
        self.assertEqual(p["import_scan"]["unknown_nonstdlib_roots"], [])
        self.assertTrue(p["import_scan"]["all_imports_resolve_to_stdlib_local_or_pinned_stack"])
        self.assertGreaterEqual(p["import_scan"]["files_scanned"], 10)

    def test_paths_fonts_and_unchanged_frozen_inputs(self):
        p = self.report
        self.assertEqual(len(p["path_constants"]), 12)
        self.assertTrue(all(r["ok"] and r["exists"] for r in p["path_constants"]))
        self.assertFalse(p["missing_required_directories"])
        self.assertTrue(all(Path(x).is_file() for x in p["cjk_font_files"]))
        self.assertTrue(p["locked_inputs"]["all_match"])
        self.assertEqual(p["locked_inputs"]["fingerprint_count"], 22)
        self.assertEqual(p["locked_inputs"]["mismatches"], [])
        for rel, rec in self.lock["file_fingerprints"].items():
            if rel == "experiments/registry.csv":
                # The signed lock captured 12 validation rows; the allowed four locked_test rows were added later.
                self.assertEqual(rec["sha256"], "0a8827b04eb7b93a6c2f083bde41ed5bf9999771eecb15cb9330eea015e94d6b")
                self.assertEqual(rec["bytes"], 14863)
                self.assertEqual(_sha(ROOT / rel), "4c5f70137e93fde80a7409a9ba0bca4292e7036fd62481c64642e95f46be89ba")
                self.assertEqual((ROOT / rel).stat().st_size, 21008)
                continue
            self.assertEqual(_sha(ROOT / rel), rec["sha256"], rel)
            self.assertEqual((ROOT / rel).stat().st_size, rec["bytes"], rel)
        self.assertEqual(p["locked_inputs"]["test_lock_json"]["sha256"], _sha(LOCK_JSON))
        self.assertEqual(p["locked_inputs"]["test_lock_md"]["sha256"], _sha(ROOT / "docs/00_protocol/test_lock_v1.md"))
        self.assertEqual(p["git"]["baseline_head"], "0af3f80956e9d6e8a64eab2e072242005aa3d9df")
        self.assertIs(p["git"]["worktree_clean_at_admission_start"], True)

    def test_prior_validation_is_intact_after_locked_test_runs(self):
        with (ROOT / "experiments/registry.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 16)
        val = [r for r in rows if r["stage"] == "validation"]
        locked = [r for r in rows if r["stage"] == "locked_test"]
        self.assertEqual(len(val), 12)
        self.assertEqual(len(locked), 4)
        self.assertTrue(all(r["status"] == "success" for r in rows))
        self.assertTrue(all(r["phase"] == "P5" for r in locked))
        self.assertEqual(len(list((ROOT / "experiments/runs").iterdir())), 16)
        self.assertEqual(self.report["check_totals"]["failed"], [])
        self.assertEqual(self.report["state_at_check"]["G4_signoff"], "confirmed")

    def test_state_is_p5_complete_after_locked_test_and_p6_phase6_1_in_progress(self):
        st = self.state
        self.assertEqual(st["current_phase"], "P6")
        self.assertEqual(st["protocol_version"], "0.3")
        self.assertEqual(st["plan_version"], "1.0")
        self.assertEqual(st["phases"]["P4"]["status"], "done")
        self.assertEqual(st["phases"]["P4"]["gate_status"], "passed")
        self.assertEqual(st["blocked_by"], [])
        self.assertEqual(st["awaiting_student"], [])
        g4 = [s for s in st["signoffs"] if s["id"] == "G4-test-lock"][0]
        self.assertEqual(g4["status"], "confirmed")
        self.assertIs(g4["author_confirmed"], True)
        self.assertEqual(g4["confirmed_at"], AUTHOR_CONFIRMED_AT)
        self.assertEqual(g4["confirmed_by"], "author")
        self.assertEqual(g4["record"], "docs/01_tracking/gates/G4.md")
        p5 = st["phases"]["P5"]
        self.assertEqual(p5["status"], "done")
        self.assertEqual(p5["gate_status"], "passed")
        self.assertIn("docs/06_environment/p5_entry_readiness.json", p5["evidence"])
        self.assertTrue(p5["entry_readiness"]["entry_ready"])
        self.assertEqual(p5["entry_readiness"]["outcome"], "P5_ENTRY_READY")
        self.assertIs(p5["entry_readiness"]["p5_started"], True)
        self.assertEqual(p5["entry_readiness"]["locked_test_runs_completed"], 1)
        self.assertIs(p5["entry_readiness"]["test_seen"], True)
        self.assertEqual(st["phases"]["P6"]["status"], "in_progress")
        self.assertEqual(st["phases"]["P6"]["gate_status"], "pending")
        self.assertTrue(st["phases"]["P6"]["evidence"])
        for rel in p5["evidence"]:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_readiness_markdown_matches_json_hash_and_boundary(self):
        self.assertTrue(READINESS_MD.is_file())
        md = READINESS_MD.read_text(encoding="utf-8")
        self.assertIn(_sha(READINESS_JSON), md)
        self.assertIn("P5 准入就绪报告（未进入 P5）", md)
        self.assertIn("未运行唯一一次 locked_test", md)
        self.assertIn("author", md)
        self.assertIn("P5_ENTRY_READY", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
