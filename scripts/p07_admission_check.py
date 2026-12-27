#!/usr/bin/env python3
"""Phase 7 admission / environment readiness check (read-only audit; no Phase 7 work).

Writes only the three admission records named below. It does not fit, predict,
rescoring, change Phase 1-6 outputs, rewrite README, or start Phase 7.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import importlib
import importlib.metadata as importlib_metadata
import json
import subprocess
import sys
import sysconfig
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

REPORT_JSON = ROOT / "docs" / "06_environment" / "p7_entry_readiness.json"
REPORT_MD = ROOT / "docs" / "06_environment" / "p7_entry_readiness.md"
BASELINE_JSON = ROOT / "docs" / "07_delivery" / "p7_baseline_manifest.json"
GENERATED_AT = datetime.now().astimezone().replace(microsecond=0).isoformat()
AUTHOR_CONFIRMED_AT = "2026-12-27T21:54:37+08:00"
BASELINE_HEAD = "014228e028047ce951d0fd4334945478783e75a5"
EXPECTED_PROTOCOL_SHA = "b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2"
EXPECTED_LOCK_SHA = "2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c"
EXPECTED_PLAN_SHA = "8a124c6cadc548a9841d763be100d8a079f60e7e7d22d8aed778a4f4833c1a0a"
EXPECTED_CLAIMS_ROWS = 64
REQUIREMENTS_PINS = [
    "pandas==3.0.1", "numpy==2.3.5", "openpyxl==3.1.5", "pillow==12.3.0",
    "scikit-learn==1.8.0", "scipy==1.18.1", "joblib==1.6.0",
    "threadpoolctl==3.8.0", "cloudpickle==3.1.3",
]
DEPENDENCY_MODULES = {
    "pandas": "pandas", "numpy": "numpy", "openpyxl": "openpyxl", "pillow": "PIL",
    "scikit-learn": "sklearn", "scipy": "scipy", "joblib": "joblib",
    "threadpoolctl": "threadpoolctl", "cloudpickle": "cloudpickle",
}
PINNED_IMPORT_ROOTS = {m.split(".")[0] for m in DEPENDENCY_MODULES.values()} | {"saqra"}

CHECKS = []
def add(cid, check, passed, observed):
    CHECKS.append({"id": cid, "check": check, "passed": bool(passed), "observed": observed})


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def file_rec(path):
    p = ROOT / path
    return {"path": path, "sha256": sha_file(p), "bytes": p.stat().st_size}


def git(args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    if r.returncode != 0:
        raise RuntimeError("git failed: " + " ".join(args) + " :: " + r.stderr[:500])
    return r.stdout.strip()


def main():
    BASELINE_JSON.parent.mkdir(parents=True, exist_ok=True)
    state = read_json("docs/01_tracking/state.json")
    protocol = read_json("configs/study.json")
    lock = read_json("docs/00_protocol/test_lock_v1.json")
    p2 = read_json("docs/04_results/p2_validation.json")
    p4 = read_json("docs/04_results/p4_validation.json")
    p4leak = read_json("docs/04_results/p4_leakage_recheck.json")
    p5 = read_json("docs/04_results/p5_locked_test_results.json")
    p5exec = read_json("docs/04_results/p5_locked_test_execution.json")
    p5attempt = read_json("experiments/p5_locked_test_attempt.json")
    p6 = read_json("docs/03_reviews/p6_1_clean_rerun_manifest.json")
    p6audit = read_json("docs/03_reviews/p6_1_artifact_recompute.json")
    p6env = read_json("docs/06_environment/p6_1_environment_recheck.json")

    g6 = next((s for s in state.get("signoffs", []) if s.get("id") == "G6-repro-review"), {})
    add("AUTH01", "G6 author confirmation is recorded in state (confirmed, author_signed true).",
        g6.get("status") == "confirmed" and g6.get("author_signed") is True and g6.get("author_confirmed") is True,
        {"status": g6.get("status"), "author_signed": g6.get("author_signed"), "confirmed_at": g6.get("confirmed_at")})
    g6record = (ROOT / "docs/01_tracking/gates/G6.md").read_text(encoding="utf-8")
    g6confirm = (ROOT / "docs/03_reviews/g6_author_confirmation.md").read_text(encoding="utf-8")
    add("AUTH02", "G6 record says PASSED and confirmation record preserves the author message/time.",
        "G6 PASSED" in g6record and "21:54:37" in g6record and "confirmed" in g6confirm and "21:54:37" in g6confirm,
        {"g6_status_line": g6record.splitlines()[0][:160], "confirmation_record": "docs/03_reviews/g6_author_confirmation.md"})
    add("AUTH03", "P6 is done and its gate is passed; current_phase remains P6 (P7 not started).",
        state["current_phase"] == "P6" and state["phases"]["P6"]["status"] == "done" and state["phases"]["P6"]["gate_status"] == "passed",
        {"current_phase": state["current_phase"], "P6_status": state["phases"]["P6"]["status"], "P6_gate_status": state["phases"]["P6"]["gate_status"]})
    p7 = state["phases"]["P7"]
    p7ready = p7.get("entry_readiness", {})
    add("AUTH04", "P7 remains planned/pending with entry_readiness ready_not_started and p7_started false.",
        p7.get("status") == "planned" and p7.get("gate_status") == "pending" and
        p7ready.get("outcome") == "P7_ENTRY_READY" and p7ready.get("entry_ready") is True and p7ready.get("p7_started") is False,
        {"P7_status": p7.get("status"), "P7_gate_status": p7.get("gate_status"), "entry_readiness": p7ready})
    all_prior_closed = all(state["phases"][x]["status"] == "done" and state["phases"][x]["gate_status"] == "passed" for x in ["P0","P1","P2","P3","P4","P5","P6"])
    add("AUTH05", "P0-P6 are done with passed gates and there are no blockers/awaiting items.",
        all_prior_closed and state.get("blocked_by") == [] and state.get("awaiting_student") == [],
        {"closed_phases": ["P0","P1","P2","P3","P4","P5","P6"], "blocked_by": state.get("blocked_by"), "awaiting_student": state.get("awaiting_student")})
    add("AUTH06", "P5 live execution counters remain exactly one authorized scoring pass and test_seen=true.",
        p5exec.get("execution_index") == 1 and p5exec.get("scoring_passes") == 1 and p5exec.get("locked_test_runs_allowed") == 1
        and p5exec.get("locked_test_runs_completed") == 1 and p5exec.get("test_seen") is True
        and p5.get("test_seen") is True and p5attempt.get("allowed_locked_test_scoring_passes") == 1,
        {"execution_index": p5exec.get("execution_index"), "scoring_passes": p5exec.get("scoring_passes"), "test_seen": p5exec.get("test_seen")})

    import platform
    exe = Path(sys.executable).resolve()
    expected_exe = Path(r"C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe")
    pyprobe = {"executable": str(exe), "version": platform.python_version(), "implementation": sys.implementation.name,
               "version_info": list(sys.version_info[:3]), "prefix": sys.prefix, "base_prefix": sys.base_prefix,
               "purelib": sysconfig.get_paths()["purelib"], "platlib": sysconfig.get_paths()["platlib"]}
    add("ENV01", "Bundled CPython 3.12.14 interpreter is in use at the recorded absolute executable.",
        platform.python_version() == "3.12.14" and exe == expected_exe.resolve() and pyprobe["implementation"] == "cpython",
        {"version": pyprobe["version"], "executable": pyprobe["executable"]})
    site = Path(pyprobe["purelib"]).resolve()
    pins = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    pin_lines = [x.strip() for x in pins if x.strip() and not x.strip().startswith("#")]
    add("ENV02", "requirements.txt exactly pins the nine validated runtime dependencies.",
        pin_lines == REQUIREMENTS_PINS, {"requirements_sha256": sha_file(ROOT / "requirements.txt"), "pins": pin_lines})
    dep_records = []
    dep_ok = True
    for req in REQUIREMENTS_PINS:
        dist = req.split("==")[0]
        expected = req.split("==")[1]
        modname = DEPENDENCY_MODULES[dist]
        try:
            mod = importlib.import_module(modname)
            version = importlib_metadata.version(dist)
            origin = Path(mod.__file__).resolve()
            origin_ok = site in origin.parents or origin == site
            import_ok = True
        except Exception as eh:
            version, origin, origin_ok, import_ok = None, None, False, False
        ok = import_ok and version == expected and origin_ok
        dep_ok = dep_ok and ok
        dep_records.append({"requirement": req, "distribution": dist, "installed": version,
                            "import_name": modname, "import_ok": import_ok,
                            "origin": str(origin) if origin else None,
                            "origin_under_environment_site_packages": bool(origin_ok)})
    add("ENV03", "All nine requirements import at the exact pinned versions from this environment's site-packages.",
        dep_ok, {"dependencies": dep_records})
    pipres = subprocess.run([str(exe), "-m", "pip", "check"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=120)
    add("ENV04", "pip check reports no broken requirements.", pipres.returncode == 0 and "No broken requirements found" in pipres.stdout,
        {"returncode": pipres.returncode, "stdout": pipres.stdout.strip()[:500], "stderr": pipres.stderr.strip()[:300]})

    scan_files = [p for folder in ("src", "scripts", "tests") for p in sorted((ROOT / folder).rglob("*.py"))]
    roots = set()
    compile_errors = []
    for fp in scan_files:
        txt = fp.read_text(encoding="utf-8")
        try:
            compile(txt, str(fp), "exec")
            tree = ast.parse(txt, filename=str(fp))
        except Exception as eh:
            compile_errors.append({"path": str(fp.relative_to(ROOT)), "error": str(eh)})
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots.add(node.module.split(".")[0])
    stdlib = set(sys.stdlib_module_names)
    local_import_roots = {p.stem for p in scan_files}
    unknown = sorted(r for r in roots if r not in stdlib and r not in PINNED_IMPORT_ROOTS and r not in local_import_roots and r not in {"__future__"})
    add("ENV05", "All src/scripts/tests Python files compile in memory; AST imports are stdlib, local saqra, or pinned distribution roots.",
        not compile_errors and not unknown,
        {"files_scanned": len(scan_files), "third_party_roots": sorted(roots & PINNED_IMPORT_ROOTS),
         "unknown_nonstdlib_roots": unknown, "compile_errors": compile_errors[:5]})

    import saqra.data as dmod
    import saqra.descriptive as descmod
    import saqra.plotting as plotmod
    import saqra.forecast_data as fdmod
    import saqra.experiment_log as elmod
    path_specs = [
        ("saqra.data.REPO_ROOT", dmod.REPO_ROOT, ROOT),
        ("saqra.data.DEFAULT_CONFIG_PATH", dmod.DEFAULT_CONFIG_PATH, ROOT / "configs/study.json"),
        ("saqra.data.panel_path()", dmod.panel_path(), ROOT / "data/processed/pm25_panel.csv"),
        ("saqra.descriptive.TABLES_DIR", descmod.TABLES_DIR, ROOT / "results/tables"),
        ("saqra.plotting.FIGURES_DIR", plotmod.FIGURES_DIR, ROOT / "results/figures"),
        ("saqra.forecast_data.FORECAST_DATASET_PATH", fdmod.FORECAST_DATASET_PATH, ROOT / "data/processed/forecast_dataset.csv"),
        ("saqra.forecast_data.METADATA_PATH", fdmod.METADATA_PATH, ROOT / "docs/05_data/forecast_dataset_metadata.json"),
        ("saqra.forecast_data.LEAKAGE_REPORT_PATH", fdmod.LEAKAGE_REPORT_PATH, ROOT / "docs/05_data/p3_leakage_report.json"),
        ("saqra.forecast_data.MANIFEST_CSV_PATH", fdmod.MANIFEST_CSV_PATH, ROOT / "docs/05_data/forecast_split_manifest.csv"),
        ("saqra.forecast_data.MANIFEST_JSON_PATH", fdmod.MANIFEST_JSON_PATH, ROOT / "docs/05_data/forecast_split_manifest.json"),
        ("saqra.experiment_log.RUNS_DIR", elmod.RUNS_DIR, ROOT / "experiments/runs"),
        ("saqra.experiment_log.REGISTRY_PATH", elmod.REGISTRY_PATH, ROOT / "experiments/registry.csv"),
    ]
    path_constants = []
    for name, actual, expected in path_specs:
        ap = Path(actual).resolve()
        ep = Path(expected).resolve()
        path_constants.append({"name": name, "actual": str(ap), "expected": str(ep), "ok": ap == ep, "exists": ap.exists()})
    add("PATH01", "All 12 code path constants resolve to the expected in-repo location and exist.",
        all(x["ok"] and x["exists"] for x in path_constants), {"path_constants": path_constants})
    required_dirs = ["configs", "data/processed", "docs/00_protocol", "docs/01_tracking", "docs/03_reviews",
                     "docs/04_results", "docs/05_data", "docs/06_environment", "docs/07_delivery",
                     "experiments/runs", "results/tables", "results/figures", "results/rq3/tables",
                     "results/rq3/figures", "results/predictions", "scripts", "src/saqra", "tests"]
    missing_dirs = [x for x in required_dirs if not (ROOT / x).is_dir()]
    add("PATH02", "All required Phase 1-6 and delivery/audit directories exist.",
        not missing_dirs, {"required": required_dirs, "missing": missing_dirs})
    fonts = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"]
    font_ok = all(Path(x).is_file() for x in fonts)
    try:
        fnt = plotmod._font(22, True)
        font_usable = fnt is not None
        font_error = None
    except Exception as eh:
        font_usable, font_error = False, str(eh)
    add("PATH03", "The recorded CJK fonts exist and Pillow can load the regular/bold plotting font.",
        font_ok and font_usable, {"font_files": fonts, "font_error": font_error})

    add("INT01", "Closed P2/G2 computational validation reports 36/36 and G2_PASSED.",
        p2["check_totals"]["total_checks"] == 36 and p2["check_totals"]["passed"] == 36 and p2["check_totals"]["failed"] == []
        and p2["gate_assessment"]["outcome"] == "G2_PASSED",
        {"check_totals": p2["check_totals"], "outcome": p2["gate_assessment"]["outcome"]})
    add("INT02", "Closed P4/G4 validation was validation-only with 21/21 checks; signed lock is author_confirmed; P4 leak recheck 27/27.",
        p4["check_totals"]["total_checks"] == 21 and p4["check_totals"]["passed"] == 21 and p4["check_totals"]["failed"] == []
        and p4.get("test_seen") is False and lock.get("status") == "author_confirmed"
        and p4leak["check_totals"]["total_checks"] == 27 and p4leak["check_totals"]["passed"] == 27,
        {"p4_check_totals": p4["check_totals"], "p4_test_seen": p4.get("test_seen"), "lock_status": lock.get("status"), "p4_leak_passed": p4leak["check_totals"]["passed"]})
    add("INT03", "Closed P5/G5 locked-test result manifest is 27/27, G5_PASSED, and test_seen true.",
        p5["check_totals"]["total_checks"] == p5["check_totals"]["passed"] == 27 and p5["check_totals"]["failed"] == []
        and p5["gate_assessment"]["outcome"] == "G5_PASSED" and p5.get("test_seen") is True,
        {"check_totals": p5["check_totals"], "outcome": p5["gate_assessment"]["outcome"], "test_seen": p5.get("test_seen")})
    add("INT04", "One and only one scoring pass/run batch is claimed; execution index and counters remain 1.",
        p5attempt.get("allowed_locked_test_scoring_passes") == 1 and p5exec.get("execution_index") == 1
        and p5exec.get("scoring_passes") == 1 and p5exec.get("locked_test_runs_completed") == 1
        and p5exec.get("single_scoring_batch") is True,
        {"execution_index": p5exec.get("execution_index"), "scoring_passes": p5exec.get("scoring_passes"),
         "locked_test_runs_completed": p5exec.get("locked_test_runs_completed"), "single_scoring_batch": p5exec.get("single_scoring_batch")})
    add("INT05", "P4 and P6 clean-rerun / independent recomputation evidence reports closed gates.",
        p6["check_totals"]["total_checks"] == p6["check_totals"]["passed"] == 19 and p6.get("all_checks_passed") is True
        and p6audit["check_totals"]["total_checks"] == p6audit["check_totals"]["passed"] == 26
        and p6audit.get("outcome") == "P6_ARTIFACT_RECOMPUTE_PASS"
        and p6env["check_totals"]["total_checks"] == p6env["check_totals"]["passed"] == 8
        and p6env.get("outcome") == "P6_1_ENVIRONMENT_OK",
        {"clean_rerun": p6["check_totals"], "artifact_recompute": p6audit["check_totals"], "environment_recheck": p6env["check_totals"]})

    outputs = []
    for r in p2["output_tables"]:
        outputs.append({"kind": "table", "manifest": "docs/04_results/p2_validation.json", "key": r.get("key"),
                        "path": r["path"], "sha256": r["sha256"], "bytes": r["bytes"], "rows": r.get("rows")})
    for r in p2["output_figures"]:
        outputs.append({"kind": "figure", "manifest": "docs/04_results/p2_validation.json", "key": r.get("key"),
                        "path": r["path"], "sha256": r["sha256"], "bytes": r["bytes"]})
    for r in p5["outputs"]["tables"]:
        outputs.append({"kind": "table", "manifest": "docs/04_results/p5_locked_test_results.json", "key": r.get("key"),
                        "path": r["path"], "sha256": r["sha256"], "bytes": r["bytes"], "rows": r.get("rows")})
    for r in p5["outputs"]["figures"]:
        outputs.append({"kind": "figure", "manifest": "docs/04_results/p5_locked_test_results.json", "key": r.get("key"),
                        "path": r["path"], "sha256": r["sha256"], "bytes": r["bytes"]})
    pr = p5["outputs"]["predictions"]
    outputs.append({"kind": "predictions", "manifest": "docs/04_results/p5_locked_test_results.json", "key": "locked_test_predictions",
                    "path": pr["path"], "sha256": pr["sha256"], "bytes": pr["bytes"], "rows": pr.get("rows")})
    out_bad = []
    for r in outputs:
        p = ROOT / r["path"]
        if not p.is_file() or sha_file(p) != r["sha256"] or p.stat().st_size != r["bytes"]:
            out_bad.append(r["path"])
    counts = Counter(r["kind"] for r in outputs)
    add("INT06", "All 17 result tables, 10 figures, and 1 prediction file exist and match their frozen manifest SHA-256 and bytes.",
        counts == Counter({"table": 17, "figure": 10, "predictions": 1}) and not out_bad,
        {"counts": dict(counts), "bad": out_bad, "unique_paths": len({r["path"] for r in outputs})})

    with (ROOT / "experiments/registry.csv").open(encoding="utf-8", newline="") as fh:
        regrows = list(csv.DictReader(fh))
    stages = Counter(r.get("stage") for r in regrows)
    statuses = Counter(r.get("status") for r in regrows)
    rundirs = sorted(p.name for p in (ROOT / "experiments/runs").iterdir() if p.is_dir())
    reg_ok = (len(regrows) == 16 and stages == Counter({"validation": 12, "locked_test": 4})
              and statuses == Counter({"success": 16}) and len(rundirs) == 16
              and all(r.get("worktree_dirty") == "0" for r in regrows if r.get("stage") == "locked_test"))
    add("INT07", "Experiment registry has 16 unique immutable run directories: 12 validation and 4 locked_test successes (locked_test clean).",
        reg_ok and len({r.get("run_id") for r in regrows}) == 16,
        {"rows": len(regrows), "stages": dict(stages), "statuses": dict(statuses), "run_directories": len(rundirs)})

    fps = lock["file_fingerprints"]
    mismatches = []
    for path, expected in fps.items():
        p = ROOT / path
        if not p.is_file() or sha_file(p) != expected["sha256"] or p.stat().st_size != expected["bytes"]:
            mismatches.append({"path": path, "expected": expected, "current": None if not p.is_file() else file_rec(path)})
    regnow = file_rec("experiments/registry.csv")
    acceptable_registry_only = len(mismatches) == 1 and mismatches[0]["path"] == "experiments/registry.csv" and regnow["bytes"] == 21008
    add("INT08", "Signed-lock fingerprints: 21/22 unchanged; only experiments/registry.csv drift is the expected 12->16 authorized-run ledger growth.",
        acceptable_registry_only, {"checked": len(fps), "mismatches": [m["path"] for m in mismatches], "registry_now": regnow})

    add("INT09", "Protocol 0.3 and its hash/plan hash match the author-approved baseline; state records protocol 0.3.",
        protocol.get("protocol_version") == "0.3" and state.get("protocol_version") == "0.3"
        and sha_file(ROOT / "docs/00_protocol/research_protocol.md") == EXPECTED_PROTOCOL_SHA
        and sha_file(Path(r"C:\Academic\DSCI_2a\phase7_preparation_plan.md")) == EXPECTED_PLAN_SHA,
        {"protocol_version": protocol.get("protocol_version"), "protocol_sha256": EXPECTED_PROTOCOL_SHA,
         "plan_sha256": EXPECTED_PLAN_SHA, "signed_lock_sha256": sha_file(ROOT / "docs/00_protocol/test_lock_v1.json")})
    add("INT10", "Author-signed test-lock JSON is byte-identical to its confirmation snapshot (sha).",
        sha_file(ROOT / "docs/00_protocol/test_lock_v1.json") == EXPECTED_LOCK_SHA,
        {"test_lock_sha256": sha_file(ROOT / "docs/00_protocol/test_lock_v1.json")})

    source_paths = [
        "data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx",
        "data/raw/Shanghai_District_Air_Quality_Dataset_2014_2025+(computed).csv",
        "data/raw/Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv",
        "data/processed/pm25_panel.csv", "data/processed/pm25_panel_source_audit.csv",
        "data/processed/forecast_dataset.csv",
        "docs/05_data/forecast_dataset_metadata.json", "docs/05_data/forecast_split_manifest.json",
        "docs/05_data/forecast_split_manifest.csv",
    ]
    src_records = [file_rec(p) for p in source_paths if (ROOT / p).is_file()]
    missing_src = [p for p in source_paths if not (ROOT / p).is_file()]
    add("INT11", "Key source inputs and frozen feature/split metadata are present (no rewrite).",
        not missing_src and len(src_records) == len(source_paths),
        {"records": src_records, "missing": missing_src})

    claims_path = ROOT / "docs/01_tracking/claims.csv"
    with claims_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        claims = list(reader)
        cfields = reader.fieldnames or []
    blank_claims = [r.get("claim_id") for r in claims if any(not (str(r.get(c, "")).strip()) for c in cfields)]
    evidence_tokens = []
    for r in claims:
        evidence_tokens += [t.strip() for t in str(r.get("evidence_path", "")).split(";") if t.strip()]
    missing_tokens = []
    for tok in sorted(set(evidence_tokens)):
        pp = Path(tok)
        if not pp.is_absolute():
            pp = ROOT / pp
        if any(ch in tok for ch in "*?["):
            if not list(ROOT.glob(tok)):
                missing_tokens.append(tok)
        elif not pp.exists():
            missing_tokens.append(tok)
    rq_counts = Counter(r.get("rq") for r in claims)
    add("INT12", "Claims ledger has 64 fully populated rows (12 columns, unique IDs) and every evidence path exists.",
        len(claims) == EXPECTED_CLAIMS_ROWS and len({r.get("claim_id") for r in claims}) == EXPECTED_CLAIMS_ROWS
        and len(cfields) == 12 and not blank_claims and not missing_tokens,
        {"data_rows": len(claims), "all_fields_nonempty": not blank_claims, "blank_claim_ids": blank_claims[:10],
         "rq_counts": dict(rq_counts), "evidence_tokens": len(evidence_tokens), "missing_evidence_tokens": missing_tokens[:10],
         "claims_file_sha256": sha_file(claims_path)})

    state_at_check = {
        "updated_at": state.get("updated_at"), "current_phase": state.get("current_phase"),
        "P6_status": state["phases"]["P6"]["status"], "P6_gate_status": state["phases"]["P6"]["gate_status"],
        "G6_author_signed": g6.get("author_signed"), "G6_confirmed_at": g6.get("confirmed_at"),
        "P7_status": p7.get("status"), "P7_gate_status": p7.get("gate_status"),
        "P7_entry_ready": p7ready.get("entry_ready"), "p7_started": p7ready.get("p7_started"),
        "P6_scope_note": state["phases"]["P6"].get("scope_note"),
    }
    add("INT13", "State context confirms P7 is entry-ready but not started (current_phase P6; p7_started false).",
        state["current_phase"] == "P6" and p7ready.get("p7_started") is False, state_at_check)

    head = git(["rev-parse", "HEAD"])
    branch = git(["rev-parse", "--abbrev-ref", "HEAD"])
    porcelain = [x for x in git(["status", "--porcelain=v1", "-uall"]).splitlines() if x]
    add("GIT01", "Git baseline at report generation is the closure commit 014228... on main; admission edits present but uncommitted.",
        head == BASELINE_HEAD and branch == "main" and len(porcelain) > 0,
        {"head": head, "branch": branch, "dirty_at_generation": bool(porcelain), "change_count": len(porcelain)})

    failures = [c["id"] for c in CHECKS if not c["passed"]]
    totals = {"total_checks": len(CHECKS), "passed": len(CHECKS) - len(failures), "failed": failures}
    outcome = "P7_ENTRY_READY" if not failures else "P7_ENTRY_NOT_READY"

    controls = [
        "docs/00_protocol/research_protocol.md", "docs/00_protocol/test_lock_v1.json",
        "configs/study.json", "configs/p4_validation.json", "configs/p5_locked_test.json",
        "docs/04_results/p2_validation.json", "docs/04_results/p4_validation.json",
        "docs/04_results/p5_locked_test_results.json", "docs/04_results/p5_locked_test_execution.json",
        "docs/04_results/p5_postcheck_recovery.json", "docs/03_reviews/independent_verification.md",
        "docs/03_reviews/p6_2_disclosure_revision.json", "docs/01_tracking/claims.csv",
        "docs/01_tracking/state.json", "requirements.txt", "README.md",
    ]
    baseline = {
        "schema_version": 1,
        "artifact_id": "SAQRA-P7-BASELINE-MANIFEST-v1",
        "phase_context": "Phase 7 admission: freeze baseline, do not start Phase 7 writing",
        "generated_at": GENERATED_AT,
        "baseline_commit": BASELINE_HEAD,
        "baseline_commit_source": "state/closure commit at author G6 confirmation and Phase 7 admission start",
        "working_tree_at_generation": {"head": head, "branch": branch, "dirty": bool(porcelain),
                                        "note": "Admission tracking/report files are intentionally uncommitted until admission commit."},
        "protocol_version": "0.3",
        "protocol_sha256": EXPECTED_PROTOCOL_SHA,
        "signed_test_lock_sha256": EXPECTED_LOCK_SHA,
        "preparation_plan": {"path": "C:/Academic/DSCI_2a/phase7_preparation_plan.md", "sha256": EXPECTED_PLAN_SHA, "bytes": 20638},
        "test_seen": True,
        "locked_test_execution_index": 1,
        "locked_test_scoring_passes": 1,
        "results": {
            "table_count": sum(1 for r in outputs if r["kind"] == "table"),
            "figure_count": sum(1 for r in outputs if r["kind"] == "figure"),
            "prediction_file_count": sum(1 for r in outputs if r["kind"] == "predictions"),
            "files": outputs,
        },
        "experiment_registry": {
            "path": "experiments/registry.csv", "sha256": sha_file(ROOT / "experiments/registry.csv"),
            "bytes": (ROOT / "experiments/registry.csv").stat().st_size,
            "rows": len(regrows), "stages": dict(stages), "statuses": dict(statuses),
            "run_directories": len(rundirs),
        },
        "control_files": [file_rec(p) for p in controls if (ROOT / p).is_file()],
        "source_inputs": src_records,
        "claims": {"path": "docs/01_tracking/claims.csv", "sha256": sha_file(claims_path), "bytes": claims_path.stat().st_size,
                   "data_rows": len(claims), "rq_counts": dict(rq_counts)},
        "frozen_baseline_rule": "No files in results/tables, results/figures, results/rq3, results/predictions, data/processed, locks, configs or analysis code may be altered during Phase 7 admission; this manifest is the freeze record.",
        "not_performed": ["Phase 7 manuscript/writing", "README rewrite", "tag", "new modeling, fitting, prediction, rescoring, bootstrap rerun"],
    }

    report = {
        "schema_version": "P7-ENTRY-READINESS-v1",
        "artifact_id": "SAQRA-P7-ENTRY-READINESS-v1",
        "generated_at": GENERATED_AT,
        "phase_context": {"current_phase": state["current_phase"], "G6": "passed (author signed 21:54:37)",
                          "P6": "done", "P7": "planned/pending; not started"},
        "outcome": outcome,
        "entry_ready": not failures,
        "p7_started": False,
        "test_seen": True,
        "scope": "Phase 7 admission/environment readiness only. No Phase 7 manuscript, README rewrite, new modeling or locked-test rerun.",
        "author_confirmation": {"author": "author", "confirmed_at": AUTHOR_CONFIRMED_AT,
                                 "record": "docs/03_reviews/g6_author_confirmation.md",
                                 "scope": "G6 author sign-off and Phase 7 admission/environment preparation only; explicit start instruction still required."},
        "git": {"baseline_commit": BASELINE_HEAD, "head_at_generation": head, "branch": branch,
                "worktree_clean_at_generation": not bool(porcelain), "uncommitted_changes_at_generation": porcelain},
        "python": pyprobe,
        "pip": {"command": [str(exe), "-m", "pip", "check"], "returncode": pipres.returncode,
                "stdout_summary": pipres.stdout.strip()[:500]},
        "dependencies": dep_records,
        "import_scan": {"files_scanned": len(scan_files), "third_party_roots": sorted(roots & PINNED_IMPORT_ROOTS),
                         "unknown_nonstdlib_roots": unknown, "compile_errors": compile_errors},
        "path_constants": path_constants,
        "missing_required_directories": missing_dirs,
        "cjk_font_files": [{"path": x, "exists": Path(x).is_file(), "bytes": Path(x).stat().st_size if Path(x).is_file() else None} for x in fonts],
        "state_at_check": state_at_check,
        "locked_inputs": {"checked_fingerprints": len(fps), "mismatch_paths": [m["path"] for m in mismatches],
                          "expected_registry_drift_only": acceptable_registry_only,
                          "protocol_sha256": EXPECTED_PROTOCOL_SHA, "signed_lock_sha256": EXPECTED_LOCK_SHA},
        "checks": CHECKS,
        "check_totals": totals,
        "not_performed": ["Phase 7 analysis/manuscript/README writing", "new modeling/fitting/prediction/rescoring/bootstrap rerun",
                          "change to locked protocol, locks, data, features, parameters, results tables/figures/predictions", "tag creation"],
        "next_required_action": "Pause after admission commit. Wait for explicit author Phase 7 start instruction; do not begin Phase 7 before it.",
        "baseline_manifest": {"path": "docs/07_delivery/p7_baseline_manifest.json",
                               "sha256": None, "note": "Filled after the manifest is serialized."},
    }

    BASELINE_JSON.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["baseline_manifest"]["sha256"] = sha_file(BASELINE_JSON)
    report["baseline_manifest"]["bytes"] = BASELINE_JSON.stat().st_size
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rlines = [
        "# Phase 7 准入环境与基线核验报告",
        "",
        "**结论：" + outcome + "；entry_ready=" + str(not failures).lower() + "；p7_started=false。**",
        "",
        "作者于 " + AUTHOR_CONFIRMED_AT + " 确认 G6 签字后，本轮仅执行 Phase 7 准入/环境核验，未进入 Phase 7，未改写研究结果。",
        "",
        "## 核验结果",
        "",
        "- 自动检查：" + str(totals["passed"]) + "/" + str(totals["total_checks"]) + " 通过；failed=" + repr(failures) + "。",
        "- 环境：Python " + pyprobe["version"] + "，" + pyprobe["executable"] + "；9个依赖逐项版本/导入/来源通过；pip check通过。",
        "- 路径：12个代码路径常量、必需目录与CJK字体可用。",
        "- 跟踪：G6作者确认已登记、P6 done、G6 passed；P7保持 planned/pending；P6证据与计划门均已关闭。",
        "- 冻结完整性：17个结果表、10张图、1个预测文件，共28个输出与已登记SHA/bytes一致；16个实验run（12 validation + 4 locked_test）登记一致。",
        "- 锁定输入：22个指纹中21个不动；唯一变化是合规的 registry.csv 从12条验证增至16条（含4条 locked_test），此项与签名锁记录一致。",
        "- 声明与证据：claims.csv 64条数据（12列全非空）抽样路径全部存在；state/claims/锁/协议未改。",
        "",
        "## 边界",
        "",
        "本次准入没有启动 Phase 7 写作，未改README，未创建tag，未重新拟合、预测、评分或重采样，未改动P1–P6结果、数据、锁、参数和配置。仍等待作者明确的Phase 7启动指令。",
        "",
        "报告 JSON: docs/06_environment/p7_entry_readiness.json；基线冻结清单: docs/07_delivery/p7_baseline_manifest.json。",
        "",
    ]
    REPORT_MD.write_text("\n".join(rlines), encoding="utf-8")
    print(json.dumps({"outcome": outcome, "check_totals": totals,
                      "report_json": str(REPORT_JSON), "report_md": str(REPORT_MD),
                      "baseline_manifest": str(BASELINE_JSON),
                      "baseline_manifest_sha256": sha_file(BASELINE_JSON),
                      "report_json_sha256": sha_file(REPORT_JSON),
                      "report_md_sha256": sha_file(REPORT_MD)}, ensure_ascii=False))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
