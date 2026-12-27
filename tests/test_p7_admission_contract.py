"""Phase 7 admission/environment contract tests (admission only; P7 not started)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/06_environment/p7_entry_readiness.json"
REPORT_MD = ROOT / "docs/06_environment/p7_entry_readiness.md"
BASELINE = ROOT / "docs/07_delivery/p7_baseline_manifest.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class P7AdmissionContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_text(encoding="utf-8"))
        cls.report_md = REPORT_MD.read_text(encoding="utf-8")
        cls.manifest = json.loads(BASELINE.read_text(encoding="utf-8"))
        cls.state = json.loads((ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8"))
        cls.lock = json.loads((ROOT / "docs/00_protocol/test_lock_v1.json").read_text(encoding="utf-8"))
        cls.checks = {c["id"]: c for c in cls.report["checks"]}

    def test_01_outcome_is_ready_with_28_checks_and_not_started(self):
        r = self.report
        self.assertEqual(r["outcome"], "P7_ENTRY_READY")
        self.assertIs(r["entry_ready"], True)
        self.assertIs(r["p7_started"], False)
        self.assertIs(r["test_seen"], True)
        self.assertEqual(r["check_totals"], {"total_checks": 28, "passed": 28, "failed": []})
        self.assertEqual(len(r["checks"]), 28)
        self.assertEqual(len(self.checks), 28)
        self.assertTrue(all(c["passed"] is True for c in r["checks"]))
        self.assertTrue(all(c["check"] and c["observed"] is not None for c in r["checks"]))
        expected = {"AUTH01","AUTH02","AUTH03","AUTH04","AUTH05","AUTH06","ENV01","ENV02","ENV03","ENV04","ENV05",
                    "PATH01","PATH02","PATH03","INT01","INT02","INT03","INT04","INT05","INT06","INT07","INT08",
                    "INT09","INT10","INT11","INT12","INT13","GIT01"}
        self.assertEqual(set(self.checks), expected)
        self.assertIn("P7_ENTRY_READY", self.report_md)
        self.assertIn("28/28", self.report_md)
        self.assertIn("p7_started=false", self.report_md)
        self.assertIn("未进入 Phase 7", self.report_md)
        self.assertNotIn("P7_ENTRY_NOT_READY", self.report_md)

    def test_02_environment_dependencies_paths_and_import_scan(self):
        r = self.report
        self.assertEqual(r["python"]["version"], "3.12.14")
        self.assertEqual(r["python"]["implementation"], "cpython")
        self.assertTrue(Path(r["python"]["executable"]).is_file())
        self.assertEqual(Path(r["python"]["executable"]), Path(sys.executable).resolve())
        self.assertEqual(r["pip"]["returncode"], 0)
        self.assertIn("No broken requirements found", r["pip"]["stdout_summary"])
        self.assertEqual(len(r["dependencies"]), 9)
        self.assertTrue(all(d["import_ok"] for d in r["dependencies"]))
        self.assertTrue(all(d["origin_under_environment_site_packages"] for d in r["dependencies"]))
        self.assertEqual([d["requirement"] for d in r["dependencies"]][0], "pandas==3.0.1")
        self.assertEqual([d["requirement"] for d in r["dependencies"]][-1], "cloudpickle==3.1.3")
        pins = [x.strip() for x in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
                if x.strip() and not x.strip().startswith("#")]
        self.assertEqual(pins, [d["requirement"] for d in r["dependencies"]])
        self.assertEqual(len(r["path_constants"]), 12)
        self.assertTrue(all(x["ok"] and x["exists"] for x in r["path_constants"]))
        self.assertEqual(r["missing_required_directories"], [])
        self.assertEqual(r["import_scan"]["unknown_nonstdlib_roots"], [])
        self.assertEqual(r["import_scan"]["compile_errors"], [])
        self.assertGreaterEqual(r["import_scan"]["files_scanned"], 29)
        self.assertTrue(all(f["exists"] for f in r["cjk_font_files"]))

    def test_03_author_g6_confirmed_p6_closed_and_p7_still_planned(self):
        s = self.state
        self.assertEqual(s["current_phase"], "P6")
        self.assertEqual(s["protocol_version"], "0.3")
        self.assertEqual(s["phases"]["P6"]["status"], "done")
        self.assertEqual(s["phases"]["P6"]["gate_status"], "passed")
        for i in range(7):
            self.assertEqual(s["phases"][f"P{i}"]["status"], "done")
            self.assertEqual(s["phases"][f"P{i}"]["gate_status"], "passed")
        self.assertEqual(s["blocked_by"], [])
        self.assertEqual(s["awaiting_student"], [])
        g6 = next(x for x in s["signoffs"] if x["id"] == "G6-repro-review")
        self.assertEqual(g6["status"], "confirmed")
        self.assertIs(g6["author_signed"], True)
        self.assertIs(g6["author_confirmed"], True)
        self.assertEqual(g6["confirmed_at"], "2026-12-27T21:54:37+08:00")
        self.assertEqual(g6["confirmed_by"], "author")
        self.assertEqual(g6["confirmation_record"], "docs/03_reviews/g6_author_confirmation.md")
        self.assertTrue((ROOT / g6["confirmation_record"]).is_file())
        p7 = s["phases"]["P7"]
        self.assertEqual(p7["status"], "planned")
        self.assertEqual(p7["gate_status"], "pending")
        er = p7["entry_readiness"]
        self.assertEqual(er["outcome"], "P7_ENTRY_READY")
        self.assertIs(er["entry_ready"], True)
        self.assertIs(er["p7_started"], False)
        self.assertEqual(er["report_json"], "docs/06_environment/p7_entry_readiness.json")
        self.assertEqual(er["report_md"], "docs/06_environment/p7_entry_readiness.md")
        self.assertEqual(er["baseline_manifest"], "docs/07_delivery/p7_baseline_manifest.json")
        for p in p7["evidence"]:
            self.assertTrue((ROOT / p).is_file(), p)
        self.assertIn("docs/06_environment/p7_entry_readiness.json", p7["evidence"])
        self.assertIn("docs/07_delivery/p7_baseline_manifest.json", p7["evidence"])
        p62 = s["phases"]["P6"]["phase_6_2"]
        self.assertEqual(p62["status"], "remediation_completed_author_confirmed_G6_closed")
        self.assertIs(p62["author_signed"], True)
        self.assertIs(p62["g6_passed"], True)
        self.assertIs(p62["p7_started"], False)
        g7 = next(x for x in s["signoffs"] if x["id"] == "G7-final-acceptance")
        self.assertEqual(g7["status"], "pending")

    def test_04_baseline_manifest_matches_report_and_all_frozen_outputs(self):
        b = self.manifest
        r = self.report
        self.assertEqual(b["baseline_commit"], "014228e028047ce951d0fd4334945478783e75a5")
        self.assertEqual(b["protocol_version"], "0.3")
        self.assertEqual(b["protocol_sha256"], "b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2")
        self.assertEqual(b["signed_test_lock_sha256"], "2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c")
        self.assertEqual(sha(BASELINE), r["baseline_manifest"]["sha256"])
        self.assertEqual(BASELINE.stat().st_size, r["baseline_manifest"]["bytes"])
        self.assertEqual(b["results"]["table_count"], 17)
        self.assertEqual(b["results"]["figure_count"], 10)
        self.assertEqual(b["results"]["prediction_file_count"], 1)
        files = b["results"]["files"]
        self.assertEqual(len(files), 28)
        self.assertEqual(len({x["path"] for x in files}), 28)
        kinds = Counter(x["kind"] for x in files)
        self.assertEqual(kinds, Counter({"table": 17, "figure": 10, "predictions": 1}))
        for rec in files:
            p = ROOT / rec["path"]
            self.assertTrue(p.is_file(), rec["path"])
            self.assertEqual(p.stat().st_size, rec["bytes"], rec["path"])
            self.assertEqual(sha(p), rec["sha256"], rec["path"])
        self.assertEqual(len(b["control_files"]), 16)
        for rec in b["control_files"]:
            p = ROOT / rec["path"]
            self.assertEqual(p.stat().st_size, rec["bytes"], rec["path"])
            self.assertEqual(sha(p), rec["sha256"], rec["path"])
        self.assertEqual(len(b["source_inputs"]), 9)
        for rec in b["source_inputs"]:
            p = ROOT / rec["path"]
            self.assertEqual(sha(p), rec["sha256"], rec["path"])
        self.assertEqual(b["claims"]["data_rows"], 64)
        self.assertEqual(b["claims"]["sha256"], sha(ROOT / "docs/01_tracking/claims.csv"))
        self.assertIs(b["test_seen"], True)
        self.assertEqual(b["locked_test_execution_index"], 1)
        self.assertEqual(b["locked_test_scoring_passes"], 1)

    def test_05_registry_stages_and_signed_lock_drift_are_exact(self):
        b = self.manifest
        reg = b["experiment_registry"]
        self.assertEqual(reg["rows"], 16)
        self.assertEqual(reg["run_directories"], 16)
        self.assertEqual(reg["stages"], {"validation": 12, "locked_test": 4})
        self.assertEqual(reg["statuses"], {"success": 16})
        self.assertEqual(reg["bytes"], 21008)
        self.assertEqual(reg["sha256"], sha(ROOT / "experiments/registry.csv"))
        with (ROOT / "experiments/registry.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 16)
        self.assertEqual(Counter(x["stage"] for x in rows), Counter({"validation": 12, "locked_test": 4}))
        self.assertTrue(all(x["status"] == "success" for x in rows))
        self.assertTrue(all(x["worktree_dirty"] == "0" for x in rows if x["stage"] == "locked_test"))
        li = self.report["locked_inputs"]
        self.assertEqual(li["checked_fingerprints"], 22)
        self.assertEqual(li["mismatch_paths"], ["experiments/registry.csv"])
        self.assertIs(li["expected_registry_drift_only"], True)
        self.assertEqual(li["protocol_sha256"], "b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2")
        self.assertEqual(sha(ROOT / "docs/00_protocol/test_lock_v1.json"), li["signed_lock_sha256"])
        self.assertEqual(self.lock["status"], "author_confirmed")

    def test_06_claims_are_64_complete_and_evidence_paths_exist(self):
        with (ROOT / "docs/01_tracking/claims.csv").open(encoding="utf-8", newline="") as fh:
            rd = csv.DictReader(fh)
            rows = list(rd)
            fields = rd.fieldnames or []
        self.assertEqual(len(rows), 64)
        self.assertEqual(len(fields), 12)
        self.assertEqual(len({r["claim_id"] for r in rows}), 64)
        self.assertTrue(all(all(str(r.get(c, "")).strip() for c in fields) for r in rows))
        self.assertTrue(any(r["claim_id"] == "C-P7-002" and r["rq"] == "SCOPE" for r in rows))
        self.assertTrue(any(r["claim_id"] == "C-P7-004" and r["rq"] == "SCOPE" for r in rows))
        for r in rows:
            for tok in [x.strip() for x in r["evidence_path"].split(";") if x.strip()]:
                p = Path(tok) if Path(tok).is_absolute() else ROOT / tok
                if any(ch in str(p) for ch in "*?["):
                    self.assertTrue(list(ROOT.glob(tok)), tok)
                else:
                    self.assertTrue(p.exists(), tok)
        self.assertEqual(self.report["checks"][25]["id"], "INT12")
        self.assertIs(self.report["checks"][25]["passed"], True)

    def test_07_admission_only_and_no_phase7_or_new_scoring(self):
        r = self.report
        joined = " ".join(r["not_performed"]).lower()
        self.assertIn("phase 7", joined)
        self.assertIn("modeling", joined)
        self.assertIn("tag", joined)
        self.assertIn("wait for explicit author phase 7 start instruction", r["next_required_action"].lower())
        self.assertEqual(r["phase_context"]["P7"], "planned/pending; not started")
        self.assertFalse((ROOT / "README.md").read_text(encoding="utf-8").strip().startswith("# SAQRA Phase 7"))
        # No extra execution ledger rows: the closed P5 registry/lock counts remain exact.
        self.assertEqual(r["check_totals"]["failed"], [])
        self.assertEqual(r["state_at_check"]["current_phase"], "P6")
        self.assertIs(r["state_at_check"]["p7_started"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
