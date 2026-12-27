"""Phase 6.2 documentation-compliance revision tests (documents only; no rescoring)."""
from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class P62DisclosureRevisionContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = ROOT
        cls.p5 = (r / "docs/04_results/p5_validation_report.md").read_text(encoding="utf-8")
        cls.rq3 = (r / "docs/04_results/rq3_findings.md").read_text(encoding="utf-8")
        cls.p4add = (r / "docs/04_results/p4_validation_report_addendum.md").read_text(encoding="utf-8")
        cls.rev = json.loads((r / "docs/03_reviews/p6_2_disclosure_revision.json").read_text(encoding="utf-8"))
        cls.revmd = (r / "docs/03_reviews/p6_2_disclosure_revision.md").read_text(encoding="utf-8")
        cls.state = json.loads((r / "docs/01_tracking/state.json").read_text(encoding="utf-8"))
        cls.lock = json.loads((r / "docs/00_protocol/test_lock_v1.json").read_text(encoding="utf-8"))
        cls.output = json.loads((r / "docs/04_results/p5_locked_test_results.json").read_text(encoding="utf-8"))

    def test_01_three_reports_carry_all_four_mandatory_disclosures(self):
        required = {
            "old_boundary": ["2014-07—2015-12", "18 月/288 行", "17 个统计单位", "117 月/1,872 行"],
            "silent": ["2022-04 Changning 18.4", "Hongkou 24.8", "Chongming 26.1",
                       "2022-06 Hongkou 20.7", "2022-07 Hongkou 20.7", "仅 [136] 标引",
                       "非官方月报直接值"],
            "equal_weight": ["等权", "不是人口", "人口暴露"],
            "computed": ["computed", "重建/补齐", "非直接实测", "不进入"],
        }
        for name, text in (("p5", self.p5), ("rq3", self.rq3), ("p4_addendum", self.p4add)):
            for group, terms in required.items():
                for term in terms:
                    self.assertIn(term, text, (name, group, term))
        self.assertIn("### 1.1 强制限制披露（P6.2 按作者授权补写", self.p5)
        self.assertIn("旧区划断点", self.p5)
        self.assertIn("旧区划断点", self.rq3)
        self.assertIn("旧区划断点", self.p4add)
        self.assertIn("P6.2", self.p5)
        self.assertIn("未进入 P7", self.p5)
        self.assertIn("未进入 P7", self.rq3)
        self.assertNotIn("不进入 P6", self.p5)

    def test_02_revision_record_before_after_hashes_and_all_checks(self):
        self.assertEqual(self.rev["schema_version"], "P6.2-DISCLOSURE-REVISION-v1")
        self.assertEqual(self.rev["status"], "remediation_completed_pending_author_G6_review")
        self.assertTrue(self.rev["disclosure_checks_all_pass"])
        self.assertEqual(len(self.rev["disclosure_checks"]), 4)
        for check in self.rev["disclosure_checks"]:
            self.assertEqual(len(check["results"]), 3)
            for _p, observed in check["results"].items():
                self.assertEqual(observed, check["key_terms"], check["id"])
        for d in self.rev["changed_documents"]:
            path = ROOT / d["path"]
            self.assertEqual(sha(path), d["after"]["sha256"])
            self.assertEqual(path.stat().st_size, d["after"]["bytes"])
            self.assertNotEqual(d["before"]["sha256"], d["after"]["sha256"])
        locked_original = self.rev["preserved_documents"]["p4_validation_report"]
        self.assertTrue(locked_original["unchanged"])
        self.assertEqual(sha(ROOT / locked_original["path"]), locked_original["after_sha256"])
        self.assertEqual(locked_original["after_sha256"], self.lock["file_fingerprints"]["docs/04_results/p4_validation_report.md"]["sha256"])
        self.assertEqual(self.rev["new_document_for_blocked_original"], "docs/04_results/p4_validation_report_addendum.md")
        self.assertIn("为什么采用补遗而不改原报告", self.p4add)
        self.assertIn("fef45c9e3852306da8597f0145ebaa5add6fc1474badd58717bf2d902df2a1f1", self.p4add)
        for p in ("docs/03_reviews/p6_2_disclosure_revision.md", "docs/03_reviews/p6_2_author_review_record.md"):
            self.assertTrue((ROOT / p).is_file(), p)
        self.assertIn("G6 仍 PENDING", self.revmd)
        self.assertIn("17/17", self.revmd)

    def test_03_numeric_outputs_unchanged_and_no_second_locked_test(self):
        # Rehash every artifact currently claimed by the P5 result manifest.
        entries = []
        def walk(x):
            if isinstance(x, dict):
                if isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str):
                    entries.append((x["path"], x["sha256"], x.get("bytes")))
                else:
                    for v in x.values():
                        walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(self.output["outputs"])
        uniq = {}
        for p, h, b in entries:
            uniq[p] = (h, b)
        self.assertEqual(len(uniq), 17)
        for p, (h, b) in uniq.items():
            path = ROOT / p
            self.assertTrue(path.is_file(), p)
            self.assertEqual(sha(path), h, p)
            self.assertEqual(path.stat().st_size, b, p)
        self.assertTrue(self.rev["numerical_immutability"]["protected_outputs_changed"] == [])
        self.assertEqual(self.rev["numerical_immutability"]["protected_outputs_count"], 17)
        self.assertEqual(self.rev["numerical_immutability"]["protected_outputs_matched"], 17)
        self.assertTrue(self.rev["numerical_immutability"]["numerical_prediction_parameter_result_files_modified"] is False)
        self.assertEqual(sha(ROOT / "docs/04_results/p5_locked_test_results.json"), "671eb84d06f833f88acf4b1dc011b1981abdef247bf82ec5a9014dddbb847543")
        self.assertEqual(sha(ROOT / "docs/00_protocol/test_lock_v1.json"), "2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c")
        self.assertEqual(sha(ROOT / "docs/00_protocol/research_protocol.md"), "b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2")
        ex = json.loads((ROOT / "docs/04_results/p5_locked_test_execution.json").read_text(encoding="utf-8"))
        self.assertEqual(ex["execution_index"], 1)
        self.assertEqual(ex["scoring_passes"], 1)
        self.assertEqual(ex["locked_test_runs_completed"], 1)
        self.assertTrue(ex["test_seen"])
        att = json.loads((ROOT / "experiments/p5_locked_test_attempt.json").read_text(encoding="utf-8"))
        self.assertEqual(att["allowed_locked_test_scoring_passes"], 1)
        with (ROOT / "experiments/registry.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        locked = [x for x in rows if x["stage"] == "locked_test"]
        self.assertEqual(len(rows), 16)
        self.assertEqual(len(locked), 4)
        self.assertTrue(all(x["status"] == "success" for x in locked))

    def test_04_state_records_author_confirmed_g6_closed_and_phase6_2_done(self):
        self.assertEqual(self.state["current_phase"], "P6")
        p6 = self.state["phases"]["P6"]
        self.assertEqual(p6["status"], "done")
        self.assertEqual(p6["gate_status"], "passed")
        self.assertEqual(p6["phase_6_2"]["status"], "remediation_completed_author_confirmed_G6_closed")
        self.assertTrue(p6["phase_6_2"]["author_signed"])
        self.assertTrue(p6["phase_6_2"]["g6_passed"])
        self.assertEqual(p6["phase_6_2_authorization"]["authorized_at"], "2026-12-27T21:04:08+08:00")
        par = p6["pending_author_review"]
        self.assertTrue(par["phase_6_2_started"])
        self.assertTrue(par["phase_6_2_completed"])
        self.assertTrue(par["g6_passed"])
        self.assertEqual(par["review_record"], "docs/03_reviews/p6_2_author_review_record.md")
        sign = next(x for x in self.state["signoffs"] if x["id"] == "G6-repro-review")
        self.assertEqual(sign["status"], "confirmed")
        self.assertTrue(sign["author_signed"])
        self.assertTrue(sign["author_confirmed"])
        self.assertEqual(sign["confirmed_at"], "2026-12-27T21:54:37+08:00")
        self.assertEqual(self.state["phases"]["P7"]["status"], "planned")
        self.assertEqual(self.state["phases"]["P7"]["gate_status"], "pending")
        self.assertIn("6.1", p6["scope_note"])
        self.assertIn("6.2", p6["scope_note"])
        for p in ("docs/04_results/p4_validation_report_addendum.md",
                  "docs/03_reviews/p6_2_disclosure_revision.md",
                  "docs/03_reviews/p6_2_disclosure_revision.json",
                  "docs/03_reviews/p6_2_author_review_record.md"):
            self.assertIn(p, p6["evidence"])


if __name__ == "__main__":
    unittest.main()
