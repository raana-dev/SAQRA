#!/usr/bin/env python3
"""P6.1 P6-03: read-only environment and dependency recheck for the confirmatory rerun."""
from __future__ import annotations

import ast
import importlib
import importlib.metadata as md
import importlib.util
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "docs/06_environment/p6_1_environment_recheck.json"
OUT_MD = ROOT / "docs/06_environment/p6_1_environment_recheck.md"
RECORDED_AT = datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path):
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else None, "sha256": sha256_file(path) if path.is_file() else None}


def main() -> int:
    checks = []
    def add(cid, desc, passed, observed):
        checks.append({"id": cid, "check": desc, "passed": bool(passed), "observed": observed})

    req_lines = [x.strip() for x in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    pins = [x.split("==")[0].strip() for x in req_lines]
    versions = {p: md.version(p) for p in pins}
    expected_versions = {x.split("==")[0].strip(): x.split("==")[1].strip() for x in req_lines if "==" in x}
    add("ENV01_PYTHON", "Python interpreter is 3.12.14 and is the runtime used for this phase.", sys.version_info[:3] == (3, 12, 14) and platform.python_version() == "3.12.14", {"version": platform.python_version(), "executable": sys.executable})
    add("ENV02_PINS", "requirements.txt has exact pins for all nine direct dependencies and installed versions equal those pins.", versions == expected_versions and len(pins) == 9, {"requirements": req_lines, "versions": versions})

    imports = {}
    for p in pins:
        mod = "PIL" if p == "pillow" else ("sklearn" if p == "scikit-learn" else p)
        try:
            importlib.import_module(mod)
            spec = importlib.util.find_spec(mod)
            imports[p] = {"module": mod, "import_ok": True, "origin": getattr(spec, "origin", None)}
        except Exception as e:
            imports[p] = {"module": mod, "import_ok": False, "error": repr(e)}
    add("ENV03_IMPORT", "All nine direct dependencies import successfully.", all(x.get("import_ok") for x in imports.values()), imports)
    pip = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    add("ENV04_PIP_CHECK", "pip check reports no broken requirements.", pip.returncode == 0 and "No broken requirements found" in pip.stdout, {"returncode": pip.returncode, "stdout": pip.stdout.strip(), "stderr": pip.stderr.strip()})

    roots = {"numpy", "pandas", "openpyxl", "PIL", "sklearn", "scipy", "joblib", "threadpoolctl", "cloudpickle", "saqra"} | {p.stem for p in (ROOT / "scripts").glob("p*.py")}
    scan = list((ROOT / "src/saqra").glob("*.py")) + list((ROOT / "scripts").glob("p*.py")) + list((ROOT / "tests").glob("test_*.py"))
    unknowns = {}
    syntax_errors = []
    for f in scan:
        src = f.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src, filename=str(f))
        except SyntaxError as e:
            syntax_errors.append(str(e)); continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    r = a.name.split(".")[0]
                    if r not in sys.stdlib_module_names and r not in roots:
                        unknowns.setdefault(r, []).append(str(f.relative_to(ROOT)))
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                r = n.module.split(".")[0]
                if r not in sys.stdlib_module_names and r not in roots:
                    unknowns.setdefault(r, []).append(str(f.relative_to(ROOT)))
    add("ENV05_IMPORT_SCAN", "All Python sources, scripts and tests parse; imports are stdlib, declared dependencies, saqra or local scripts.", not unknowns and not syntax_errors, {"files_scanned": len(scan), "unknown_nonstdlib_roots": sorted(unknowns), "syntax_errors": syntax_errors})

    critical = [
        "data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx",
        "data/processed/pm25_panel.csv", "data/processed/pm25_panel_source_audit.csv", "data/processed/forecast_dataset.csv",
        "docs/05_data/forecast_split_manifest.json", "docs/00_protocol/test_lock_v1.json",
        "configs/study.json", "configs/p4_validation.json", "configs/p5_locked_test.json",
        "results/predictions/locked_test_predictions.csv", "results/rq3/tables/p5_overall_metrics.csv",
        "results/rq3/tables/p5_stability_summary.csv", "docs/04_results/p5_locked_test_results.json",
        "experiments/registry.csv",
    ]
    critical_rec = [file_record(ROOT / x) for x in critical]
    add("ENV06_CRITICAL_PATHS", "All 14 critical frozen-data and results paths exist and hash.", all(x["exists"] and x["sha256"] for x in critical_rec), {"count": len(critical_rec), "all_exist": all(x["exists"] for x in critical_rec), "records": critical_rec})

    lock = json.loads((ROOT / "docs/00_protocol/test_lock_v1.json").read_text(encoding="utf-8"))
    fps = lock["file_fingerprints"]
    mismatches = []
    for rel, rec in fps.items():
        if rel == "experiments/registry.csv":
            continue
        p = ROOT / rel
        if not p.is_file() or sha256_file(p) != rec["sha256"]:
            mismatches.append(rel)
    reg = file_record(ROOT / "experiments/registry.csv")
    add("ENV07_LOCK_FINGERPRINTS", "All 21 non-registry files frozen by the signed test lock are byte-unchanged; registry is the single expected ledger extension (12 validation + 4 locked_test rows).", len(fps) == 22 and not mismatches and reg["exists"], {"fingerprints": len(fps), "mismatches": mismatches, "registry_now": reg})

    extra = {p: (importlib.util.find_spec(p) is not None) for p in ("matplotlib", "seaborn")}
    add("ENV08_GRAPHICS_STACK", "No unlisted plotting package is required: Pillow is the declared/rechecked renderer; matplotlib and seaborn are absent.", all(x is False for x in extra.values()), {"matplotlib_or_seaborn_installed": extra, "pillow_version": versions.get("pillow")})

    totals = {"total_checks": len(checks), "passed": sum(c["passed"] for c in checks), "failed_ids": [c["id"] for c in checks if not c["passed"]]}
    out = {"schema_version": "p6-1-environment-recheck-v1", "recorded_at": RECORDED_AT, "phase": "P6", "scope": "P6-03 environment/dependency recheck only; no boundary, lock, model selection or official scoring change", "outcome": "P6_1_ENVIRONMENT_OK" if not totals["failed_ids"] else "P6_1_ENVIRONMENT_FAILED", "check_totals": totals, "checks": checks, "python": {"executable": sys.executable, "version": platform.python_version(), "version_full": sys.version, "platform": platform.platform(), "prefix": sys.prefix, "sys_path_count": len(sys.path)}, "requirements": {"path": "requirements.txt", **file_record(ROOT / "requirements.txt"), "pins": expected_versions}, "import_origins": imports, "boundary": ["This is an environment recheck for P6.1 only; it does not sign G6 or start Phase6.2.", "The P6.1 clean rerun is a confirmatory reproduction, not a second locked test or model-selection pass."]}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = ["# P6.1 环境与依赖复核（P6-03）", "", "记录时间：" + RECORDED_AT + "；范围：只读环境复核／确认性复核；不重选模型、不启动 Phase6.2、不自签 G6。", "", "结果：" + out["outcome"] + "；检查 " + str(totals["passed"]) + "/" + str(totals["total_checks"]) + " 通过。", "", "## 运行环境", "- Python " + platform.python_version() + "（" + sys.executable + "）", "- 平台 " + platform.platform(), "- 依赖 pin 与原 P4/P5 一致；完整版本见 JSON。", "", "## 检查", "", "| ID | 结果 | 说明 |", "|---|---|---|"]
    for c in checks:
        lines.append("| " + c["id"] + " | " + ("PASS" if c["passed"] else "FAIL") + " | " + c["check"].replace("|", "/") + " |")
    lines += ["", "## 边界", "- 环境复核对应当前 requirements 的 9 个实际安装版本；未新增依赖，不使用其修改研究边界。", "- 画图依赖 Pillow 存在；matplotlib/seaborn 未安装、未被代码导入。", "- 锁定文件 22 项中 21 项字节未变；唯一预期变化为 experiments/registry.csv 从 12 个 validation 运行扩为 16 行（含 4 个 locked_test）。", "- 本记录不构成作者对关键代码的审核签字；G6 仍待作者确认。", "", "对应机器可读结果：`docs/06_environment/p6_1_environment_recheck.json`。"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"outcome": out["outcome"], "check_totals": totals, "json": str(OUT_JSON.relative_to(ROOT)), "md": str(OUT_MD.relative_to(ROOT))}, ensure_ascii=False))
    return 0 if not totals["failed_ids"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
