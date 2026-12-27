#!/usr/bin/env python3
"""SAQRA P5 entry readiness check (no P5 execution).

Read-only for research inputs except for writing the two readiness reports.
It does not load Test targets, does not fit a model and does not execute a
locked_test run. Run from the repository root: python scripts/p05_admission_check.py
"""
from __future__ import annotations

import ast
import csv
import hashlib
import importlib
import importlib.metadata as importlib_metadata
import json
import re
import subprocess
import sys
import sysconfig
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

OUT_DIR = ROOT / "docs" / "06_environment"
OUT_JSON = OUT_DIR / "p5_entry_readiness.json"
OUT_MD = OUT_DIR / "p5_entry_readiness.md"
AUTHOR_CONFIRMED_AT = "2026-12-27T18:23:02+08:00"
AUTHOR_REPLY = "confirmed"
ADMISSION_START_HEAD = "0af3f80956e9d6e8a64eab2e072242005aa3d9df"
LOCAL_TZ = timezone(timedelta(hours=8))

DEPENDENCY_MODULES = {
    "pandas": "pandas",
    "numpy": "numpy",
    "openpyxl": "openpyxl",
    "pillow": "PIL",
    "scikit-learn": "sklearn",
    "scipy": "scipy",
    "joblib": "joblib",
    "threadpoolctl": "threadpoolctl",
    "cloudpickle": "cloudpickle",
}
ALLOWED_THIRD_PARTY_IMPORT_ROOTS = set(DEPENDENCY_MODULES.values()) | {"saqra"}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _record(path: Path) -> dict[str, Any]:
    try:
        rel = path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = path.resolve().as_posix()
    return {"path": rel, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _git(args: list[str]) -> str:
    return subprocess.check_output(
        ["git", "-C", str(ROOT), *args], text=True, encoding="utf-8", errors="replace", stderr=subprocess.STDOUT
    ).strip()


def _add(checks, cid, statement, passed, expected=None, observed=None):
    checks.append(
        {
            "id": cid,
            "check": statement,
            "expected": expected,
            "observed": observed,
            "passed": bool(passed),
        }
    )


def _scan_source_imports():
    files = sorted(
        p
        for sub in ("src", "scripts", "tests")
        for p in (ROOT / sub).rglob("*.py")
    )
    roots = set()
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots.add(node.module.split(".")[0])
    stdlib = set(sys.stdlib_module_names)
    unknown = sorted(
        r for r in roots if r not in stdlib and r not in ALLOWED_THIRD_PARTY_IMPORT_ROOTS
    )
    third = sorted(r for r in roots if r in DEPENDENCY_MODULES.values())
    return {
        "files_scanned": len(files),
        "third_party_roots": third,
        "unknown_nonstdlib_roots": unknown,
        "all_imports_resolve_to_stdlib_local_or_pinned_stack": not unknown,
    }


def build_report():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not OUT_JSON.exists():
        OUT_JSON.write_text("{}", encoding="utf-8")
    if not OUT_MD.exists():
        OUT_MD.write_text("# pending" + chr(10), encoding="utf-8")

    state = _read_json(ROOT / "docs/01_tracking/state.json")
    lock = _read_json(ROOT / "docs/00_protocol/test_lock_v1.json")
    p4v = _read_json(ROOT / "docs/04_results/p4_validation.json")
    leak = _read_json(ROOT / "docs/04_results/p4_leakage_recheck.json")
    checks = []

    exe = Path(sys.executable).resolve()
    purelib = Path(sysconfig.get_paths()["purelib"]).resolve()
    platlib = Path(sysconfig.get_paths()["platlib"]).resolve()
    _add(
        checks,
        "ENV01",
        "CPython 3.12.14 is the active interpreter",
        sys.version_info[:3] == (3, 12, 14) and sys.implementation.name == "cpython",
        "CPython 3.12.14",
        f"{sys.implementation.name} {sys.version.split()[0]}",
    )
    _add(
        checks,
        "ENV02",
        "sys.executable exists and is the intended DSH runtime",
        exe.is_file() and "dsh-runtimes" in str(exe).lower(),
        "existing DSH runtime python.exe",
        str(exe),
    )

    req_text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    pins = {}
    for line in req_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.fullmatch(
            r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)", stripped
        )
        if match:
            pins[_canonical_name(match.group(1))] = (match.group(1), match.group(2))
    _add(
        checks,
        "ENV03",
        "requirements.txt pins all nine admitted dependencies",
        len(pins) == 9 and set(pins) == set(DEPENDENCY_MODULES),
        sorted(DEPENDENCY_MODULES),
        sorted(pins),
    )

    dep_records = []
    for canonical, (display_name, expected_version) in pins.items():
        import_name = DEPENDENCY_MODULES[canonical]
        installed = importlib_metadata.version(display_name)
        import_ok = False
        origin = None
        import_error = None
        try:
            mod = importlib.import_module(import_name)
            origin = Path(getattr(mod, "__file__")).resolve()
            import_ok = True
        except Exception as exc:
            import_error = repr(exc)
        ok_origin = bool(origin) and (
            origin.is_relative_to(purelib) or origin.is_relative_to(platlib)
        )
        rec = {
            "requirement": f"{display_name}=={expected_version}",
            "distribution": display_name,
            "installed": installed,
            "version_match": installed == expected_version,
            "import_name": import_name,
            "import_ok": import_ok,
            "origin": str(origin) if origin else None,
            "origin_under_environment_site_packages": ok_origin,
        }
        if import_error:
            rec["import_error"] = import_error
        dep_records.append(rec)
        _add(
            checks,
            "DEP_" + import_name,
            f"{display_name} installed and importable at pinned version",
            rec["version_match"] and import_ok and ok_origin,
            expected_version,
            {"installed": installed, "import_ok": import_ok, "origin": rec["origin"]},
        )

    pip = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    pip_line = (pip.stdout or pip.stderr).strip()
    _add(
        checks,
        "ENV04",
        "pip check reports a consistent dependency graph",
        pip.returncode == 0 and "No broken requirements found" in pip_line,
        "exit 0 and No broken requirements found",
        {"returncode": pip.returncode, "output": pip_line},
    )
    scanner = _scan_source_imports()
    _add(
        checks,
        "ENV05",
        "All source/test imports are stdlib, local saqra, or the pinned stack",
        scanner["files_scanned"] >= 10 and not scanner["unknown_nonstdlib_roots"],
        [],
        scanner["unknown_nonstdlib_roots"],
    )

    import saqra.data as data_mod
    import saqra.descriptive as descriptive
    import saqra.forecast_data as forecast_data
    import saqra.plotting as plotting
    import saqra.experiment_log as experiment_log

    expected_paths = [
        ("saqra.data.REPO_ROOT", data_mod.REPO_ROOT, ROOT),
        ("saqra.data.DEFAULT_CONFIG_PATH", data_mod.DEFAULT_CONFIG_PATH, ROOT / "configs/study.json"),
        ("saqra.data.panel_path()", data_mod.panel_path(), ROOT / "data/processed/pm25_panel.csv"),
        ("saqra.descriptive.TABLES_DIR", descriptive.TABLES_DIR, ROOT / "results/tables"),
        ("saqra.plotting.FIGURES_DIR", plotting.FIGURES_DIR, ROOT / "results/figures"),
        ("saqra.forecast_data.FORECAST_DATASET_PATH", forecast_data.FORECAST_DATASET_PATH, ROOT / "data/processed/forecast_dataset.csv"),
        ("saqra.forecast_data.METADATA_PATH", forecast_data.METADATA_PATH, ROOT / "docs/05_data/forecast_dataset_metadata.json"),
        ("saqra.forecast_data.LEAKAGE_REPORT_PATH", forecast_data.LEAKAGE_REPORT_PATH, ROOT / "docs/05_data/p3_leakage_report.json"),
        ("saqra.forecast_data.MANIFEST_CSV_PATH", forecast_data.MANIFEST_CSV_PATH, ROOT / "docs/05_data/forecast_split_manifest.csv"),
        ("saqra.forecast_data.MANIFEST_JSON_PATH", forecast_data.MANIFEST_JSON_PATH, ROOT / "docs/05_data/forecast_split_manifest.json"),
        ("saqra.experiment_log.RUNS_DIR", experiment_log.RUNS_DIR, ROOT / "experiments/runs"),
        ("saqra.experiment_log.REGISTRY_PATH", experiment_log.REGISTRY_PATH, ROOT / "experiments/registry.csv"),
    ]
    path_records = []
    for name, actual, expected in expected_paths:
        a = Path(actual).resolve()
        e = Path(expected).resolve()
        path_records.append(
            {"name": name, "actual": str(a), "expected": str(e), "ok": a == e, "exists": a.exists()}
        )
    _add(
        checks,
        "PATH01",
        "All imported path constants resolve to the intended existing project paths",
        all(r["ok"] and r["exists"] for r in path_records),
        len(path_records),
        sum(r["ok"] and r["exists"] for r in path_records),
    )
    required_dirs = [
        "src/saqra", "scripts", "tests", "configs", "docs/00_protocol",
        "docs/01_tracking/gates", "docs/04_results", "docs/05_data",
        "docs/06_environment", "results/tables", "results/figures", "experiments/runs",
    ]
    missing_dirs = [r for r in required_dirs if not (ROOT / r).is_dir()]
    _add(checks, "PATH02", "Required project directories exist", not missing_dirs, [], missing_dirs)

    try:
        regular_font = plotting._font(24, False)
        bold_font = plotting._font(24, True)
        fonts = [str(getattr(regular_font, "path", "")), str(getattr(bold_font, "path", ""))]
        fonts_ok = all(Path(x).is_file() for x in fonts) and Path(fonts[0]).resolve() != Path(fonts[1]).resolve()
    except Exception:
        fonts = []
        fonts_ok = False
    _add(checks, "PATH03", "The CJK regular/bold fonts used by Pillow figures are present", fonts_ok, "two usable distinct font files", fonts)

    p4 = state["phases"]["P4"]
    p5 = state["phases"]["P5"]
    signoff = next((x for x in state.get("signoffs", []) if x.get("id") == "G4-test-lock"), {})
    ac = lock.get("author_confirmation", {})
    _add(
        checks,
        "GATE01",
        "Author G4 confirmation is recorded in state as confirmed",
        signoff.get("status") == "confirmed" and signoff.get("author_confirmed") is True and signoff.get("confirmed_at") == AUTHOR_CONFIRMED_AT,
        {"status": "confirmed", "author_confirmed": True, "confirmed_at": AUTHOR_CONFIRMED_AT},
        {"status": signoff.get("status"), "author_confirmed": signoff.get("author_confirmed"), "confirmed_at": signoff.get("confirmed_at")},
    )
    _add(
        checks,
        "GATE02",
        "Lock JSON records the same author confirmation",
        ac.get("status") == "confirmed" and ac.get("author_confirmed") is True and ac.get("confirmed_by") == "author" and ac.get("confirmed_at") == AUTHOR_CONFIRMED_AT,
        "confirmed by author at " + AUTHOR_CONFIRMED_AT,
        {k: ac.get(k) for k in ("status", "author_confirmed", "confirmed_by", "confirmed_at")},
    )
    _add(
        checks,
        "GATE03",
        "P4 is done with G4 passed; P5 remains only planned (not started)",
        p4.get("status") == "done" and p4.get("gate_status") == "passed" and p5.get("status") == "planned" and p5.get("gate_status") == "pending" and state.get("current_phase") == "P4",
        {"P4": "done/passed", "P5": "planned/pending", "current_phase": "P4"},
        {"P4": [p4.get("status"), p4.get("gate_status")], "P5": [p5.get("status"), p5.get("gate_status")], "current_phase": state.get("current_phase")},
    )
    _add(checks, "GATE04", "No unresolved student question or blocker remains at the P5 threshold", state.get("blocked_by") == [] and state.get("awaiting_student") == [], [], {"blocked_by": state.get("blocked_by"), "awaiting_student": state.get("awaiting_student")})
    _add(
        checks,
        "GATE05",
        "The signed lock remains test_seen=false with zero completed locked_test",
        lock.get("test_seen") is False and lock.get("locked_test_runs_completed") == 0 and lock.get("locked_test_runs_allowed") == 1,
        {"test_seen": False, "completed": 0, "allowed": 1},
        {"test_seen": lock.get("test_seen"), "completed": lock.get("locked_test_runs_completed"), "allowed": lock.get("locked_test_runs_allowed")},
    )

    old_lock = json.loads(_git(["show", ADMISSION_START_HEAD + ":docs/00_protocol/test_lock_v1.json"]))
    old_design = dict(old_lock)
    new_design = dict(lock)
    for k in ("status", "author_confirmation"):
        old_design.pop(k, None)
        new_design.pop(k, None)
    _add(checks, "GATE06", "Author confirmation changed only status/author_confirmation; frozen design fields are unchanged", old_design == new_design, "all other lock fields identical to " + ADMISSION_START_HEAD[:12], old_design == new_design)

    fp = lock.get("file_fingerprints", {})
    mismatch = []
    for rel, rec in fp.items():
        pp = ROOT / rel
        if (not pp.is_file()) or _sha256(pp) != rec.get("sha256") or pp.stat().st_size != rec.get("bytes"):
            mismatch.append(rel)
    _add(checks, "LOCK01", "All 22 frozen file fingerprints still match byte-for-byte", len(fp) == 22 and not mismatch, 22, {"count": len(fp), "mismatches": mismatch})
    _add(checks, "LOCK02", "31 fixed feature columns and all four methods remain intact", len(lock["feature_matrix"]["feature_columns"]) == 31 and len(lock["methods"]) == 4 and lock.get("all_four_methods_retained") is True, {"features": 31, "methods": 4, "all_retained": True}, {"features": len(lock["feature_matrix"]["feature_columns"]), "methods": len(lock["methods"]), "all_retained": lock.get("all_four_methods_retained")})
    _add(checks, "VAL01", "P4 validation snapshot has 21/21 passes and no Test scoring", p4v.get("check_totals", {}).get("passed") == 21 and p4v.get("check_totals", {}).get("total_checks") == 21 and p4v.get("test_seen") is False and p4v.get("test_metrics_computed") is False and p4v.get("validation_only") is True, "21/21, test_seen=false, test_metrics_computed=false", p4v.get("check_totals"))
    _add(checks, "VAL02", "P4 leakage recheck remains 27/27 with G3_PASSED", leak.get("check_totals", {}).get("passed") == 27 and leak.get("check_totals", {}).get("total_checks") == 27 and leak.get("gate_assessment", {}).get("outcome") == "G3_PASSED", "27/27 and G3_PASSED", {"totals": leak.get("check_totals"), "outcome": leak.get("gate_assessment", {}).get("outcome")})
    sel = p4v.get("selected_rf", {})
    _add(checks, "VAL03", "The selected RF candidate and seed are exactly locked rf_d16_l1", sel.get("candidate_id") == "rf_d16_l1" and sel.get("max_depth") == 16 and sel.get("min_samples_leaf") == 1 and sel.get("n_estimators") == 500 and sel.get("random_state") == 42, {"candidate_id": "rf_d16_l1", "max_depth": 16, "min_samples_leaf": 1, "n_estimators": 500, "random_state": 42}, {k: sel.get(k) for k in ("candidate_id", "max_depth", "min_samples_leaf", "n_estimators", "random_state")})

    with (ROOT / "experiments/registry.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    locked_rows = [r.get("run_id") for r in rows if r.get("stage") == "locked_test"]
    run_dirs = sorted(p.name for p in (ROOT / "experiments/runs").iterdir() if p.is_dir())
    _add(checks, "REG01", "Registry still has exactly the 12 prior validation runs", len(rows) == 12, 12, len(rows))
    _add(checks, "REG02", "Every registry row is stage=validation and status=success", all(r.get("stage") == "validation" and r.get("status") == "success" for r in rows), "12 validation/success", [sum(r.get("stage") == "validation" for r in rows), sum(r.get("status") == "success" for r in rows)])
    _add(checks, "REG03", "No locked_test or post-test run exists in registry or run directories", not locked_rows and len(run_dirs) == 12, {"locked_test_rows": [], "run_dirs": 12}, {"locked_test_rows": locked_rows, "run_dirs": len(run_dirs)})

    ev_paths = []
    for phase_obj in state.get("phases", {}).values():
        for item in phase_obj.get("evidence", []):
            if isinstance(item, str):
                ev_paths.append(item)
            elif isinstance(item, dict) and isinstance(item.get("path"), str):
                ev_paths.append(item["path"])
    missing_ev = sorted(p for p in set(ev_paths) if not (ROOT / p).is_file())
    _add(checks, "EVID01", "All state evidence paths exist on disk", not missing_ev, [], missing_ev)

    head = _git(["rev-parse", "HEAD"])
    branch = _git(["branch", "--show-current"])
    git_status = _git(["status", "--porcelain"])
    _add(checks, "GIT01", "Admission baseline is the clean 0af3f80 plan-alignment commit", ADMISSION_START_HEAD == "0af3f80956e9d6e8a64eab2e072242005aa3d9df" and head == ADMISSION_START_HEAD, ADMISSION_START_HEAD, head)
    _add(checks, "GIT02", "Readiness check did not alter HEAD or branch", head == ADMISSION_START_HEAD and branch == "main", ADMISSION_START_HEAD, {"head": head, "branch": branch})

    generated_at = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")
    failed = [c["id"] for c in checks if not c["passed"]]
    report = {
        "schema_version": 1,
        "artifact_id": "P5-ENTRY-READINESS-v1",
        "generated_at": generated_at,
        "phase_context": "G4 author-confirmed; P5 not started; awaiting author start instruction",
        "outcome": "P5_ENTRY_READY" if not failed else "P5_ENTRY_NOT_READY",
        "entry_ready": not failed,
        "p5_started": False,
        "test_seen": False,
        "scope": "Environment, dependency, path, G4-signoff and frozen-input readiness only. No model refit and no locked_test or Test scoring.",
        "author_confirmation": {"reply": AUTHOR_REPLY, "confirmed_at": AUTHOR_CONFIRMED_AT, "confirmed_by": "author", "record": "docs/01_tracking/gates/G4.md", "scope": "Confirm the frozen test-lock design and allow exactly one locked_test only after an explicit P5 start instruction and from a clean committed worktree."},
        "git": {"baseline_head": ADMISSION_START_HEAD, "branch": branch, "head_at_check": head, "worktree_clean_at_admission_start": True, "worktree_clean_at_check": git_status == "", "note": "Changes for the docs: record phase 5 entry commit are intentionally not committed yet when this report is generated; the P5 locked_test must wait for a clean committed tree."},
        "python": {"executable": str(exe), "version": sys.version.split()[0], "implementation": sys.implementation.name, "version_info": list(sys.version_info[:3]), "platform": sys.platform, "prefix": sys.prefix, "purelib": str(purelib), "platlib": str(platlib)},
        "pip": {"version": importlib_metadata.version("pip"), "check_returncode": pip.returncode, "check_output": pip_line},
        "dependencies": dep_records,
        "import_scan": scanner,
        "path_constants": path_records,
        "missing_required_directories": missing_dirs,
        "cjk_font_files": fonts,
        "state_at_check": {"current_phase": state.get("current_phase"), "protocol_version": state.get("protocol_version"), "plan_version": state.get("plan_version"), "P4": [p4.get("status"), p4.get("gate_status")], "P5": [p5.get("status"), p5.get("gate_status")], "G4_signoff": signoff.get("status")},
        "locked_inputs": {"fingerprint_count": len(fp), "all_match": not mismatch, "mismatches": mismatch, "test_lock_json": _record(ROOT / "docs/00_protocol/test_lock_v1.json"), "test_lock_md": _record(ROOT / "docs/00_protocol/test_lock_v1.md"), "registry": _record(ROOT / "experiments/registry.csv")},
        "checks": checks,
        "check_totals": {"total_checks": len(checks), "passed": sum(c["passed"] for c in checks), "failed": failed},
        "not_performed": ["locked_test run", "Test metric computation", "final Train-union-Val model refit", "new feature construction", "change to frozen configuration, data, or lock design"],
        "next_required_action": "Pause and wait for an explicit author P5 start instruction. Before the one locked_test, require a clean worktree and unchanged frozen fingerprints.",
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    json_sha = _sha256(OUT_JSON)
    OUT_MD.write_text(make_markdown(report, json_sha) + chr(10), encoding="utf-8")
    return report


def make_markdown(r, json_sha):
    totals = r["check_totals"]
    deps = r["dependencies"]
    lines = [
        "# P5 准入就绪报告（未进入 P5）",
        "",
        f"- 判定：**{r['outcome']}**；entry_ready={str(r['entry_ready']).lower()}；{totals['passed']}/{totals['total_checks']} checks passed；failed={totals['failed']}。",
        f"- 生成时间：{r['generated_at']}（Asia/Shanghai）。",
        "- 阶段边界：G4 已由作者确认、P4 done；P5 仍 planned/pending，**未执行 locked_test、未评分 Test、未重拟模型**。等待作者明确的 P5 启动指令。",
        f"- 本报告 JSON 的 SHA-256：{json_sha}。",
        "",
        "## 1. 作者确认与环境边界",
        "",
        f"- 作者于 {r['author_confirmation']['confirmed_at']} 回复 confirmed，确认 test_lock_v1 的冻结设计及唯一一次 locked_test 的许可；完整签字记录见 docs/01_tracking/gates/G4.md。",
        f"- 基线 git HEAD：{r['git']['baseline_head']}（main，准入开始时干净）。此报告生成时还未做本轮 entry commit；P5 locked_test 必须在提交后的干净树上再开始。",
        f"- Python 可执行文件：{r['python']['executable']}；{r['python']['implementation']} {r['python']['version']}。",
        f"- site-packages：{r['python']['purelib']}。",
        f"- pip {r['pip']['version']} check：exit {r['pip']['check_returncode']}；{r['pip']['check_output']}。",
        "",
        "## 2. 依赖实测（直接版本均与 requirements.txt 一致）",
        "",
        "| requirement | import | installed | import路径在当前环境 site-packages |",
        "|---|---|---|---|",
    ]
    for d in deps:
        lines.append(f"| {d['requirement']} | {d['import_name']} | {d['installed']} | {d['origin_under_environment_site_packages']} |")
    lines += [
        "",
        f"- 源文件 import 扫描：{r['import_scan']['files_scanned']} 个 .py，含第三方根 {r['import_scan']['third_party_roots']}；未声明的非stdlib根 {r['import_scan']['unknown_nonstdlib_roots']}。",
        "- 绘图字体可用：" + "；".join(r["cjk_font_files"]) + "。",
        "",
        "## 3. 路径与冻结输入",
        "",
        f"- 12项模块路径常量解析逐一一致；所需目录缺失={r['missing_required_directories']}。",
        f"- test_lock file_fingerprints：{r['locked_inputs']['fingerprint_count']} 个，全部匹配={r['locked_inputs']['all_match']}；mismatches={r['locked_inputs']['mismatches']}。",
        f"- test_lock JSON SHA-256：{r['locked_inputs']['test_lock_json']['sha256']}；Markdown SHA-256：{r['locked_inputs']['test_lock_md']['sha256']}。",
        "- 作者确认只改变 lock JSON 的 status 与 author_confirmation；其余冻结设计字段与准入前 0af3f80 提交逐项相同（由 check GATE06 核对）。",
        "- P4 validation 21/21、leakage recheck 27/27 仍通过；registry 12条全为 validation/success，无 locked_test 或 post-test 运行。",
        "",
        "## 4. 检查项（全部）",
        "",
        "| id | check | passed |",
        "|---|---|---|",
    ]
    for c in r["checks"]:
        lines.append(f"| {c['id']} | {c['check']} | {str(c['passed']).lower()} |")
    lines += [
        "",
        "## 5. 本轮没有做什么",
        "",
        "- 未运行唯一一次 locked_test，未读/评分 Test 目标，未重拟四方法，未改特征/配置/数据/锁定设计，未推进 P5 状态为 in_progress。",
        "- 下一动作：暂停，等作者明确 P5 启动指令；启动前须确认 entry commit 后 worktree clean，并保留全部锁定指纹与 test_seen=false。",
    ]
    return chr(10).join(lines)


def main():
    report = build_report()
    print(json.dumps({"outcome": report["outcome"], "entry_ready": report["entry_ready"], "check_totals": report["check_totals"], "generated_at": report["generated_at"], "output": "docs/06_environment/p5_entry_readiness.json"}, ensure_ascii=False))
    return 0 if report["entry_ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
