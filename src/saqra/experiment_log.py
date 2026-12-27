"""Unified automatic experiment ledger for SAQRA (plan §5.3).

Every run gets its own newly created directory under experiments/runs and
never reuses an old run_id.  The programme itself computes metrics; this
module only stores numbers supplied by the validation entry point and builds
the required experiments/registry.csv from successful or failed run records.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd

from saqra.data import REPO_ROOT, sha256_file

LOCAL_TZ = timezone(timedelta(hours=8))
RUN_SCHEMA_VERSION = 1
RUN_ARTIFACT_ID = "SAQRA-EXPERIMENT-RUN-v1"
EXPERIMENTS_DIR = REPO_ROOT / "experiments"
RUNS_DIR = EXPERIMENTS_DIR / "runs"
REGISTRY_PATH = EXPERIMENTS_DIR / "registry.csv"
ALLOWED_STAGES = ("validation", "locked_test", "post_test_diagnostic", "exploratory")
ALLOWED_STATUSES = ("success", "failed", "invalidated")
REGISTRY_COLUMNS = (
    "run_id", "ts", "phase", "stage", "purpose", "git_commit",
    "worktree_dirty", "data_sha256", "config_sha256", "feature_version",
    "split_version", "model", "params_json", "seed", "command", "metrics_json",
    "predictions_path", "status", "notes",
)


def now_iso() -> str:
    return datetime.now(LOCAL_TZ).isoformat(timespec="seconds")


def _rel(path: str | Path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def file_record(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    return {"path": _rel(p), "sha256": sha256_file(p), "bytes": p.stat().st_size}


def _json_text(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _compact_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def git_state() -> dict[str, Any]:
    """Capture Git HEAD plus the exact porcelain dirty state at launch."""
    def git(*args: str) -> str:
        cp = subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        return cp.stdout.decode("utf-8", errors="replace")
    head = git("rev-parse", "HEAD").strip()
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    porcelain = git("status", "--porcelain=v1", "--untracked-files=all")
    rows = porcelain.splitlines()
    return {
        "head": head,
        "branch": branch,
        "dirty": bool(rows),
        "wip": bool(rows),
        "porcelain": rows,
        "porcelain_sha256": hashlib.sha256(porcelain.encode("utf-8")).hexdigest(),
        "note": "wip=true means the worktree had unstaged/uncommitted changes at launch; validation runs are not locked-test runs.",
    }


def environment_info() -> dict[str, Any]:
    def version(name: str) -> str | None:
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None
    return {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "numpy": version("numpy"),
        "pandas": version("pandas"),
        "scikit-learn": version("scikit-learn"),
        "scipy": version("scipy"),
        "joblib": version("joblib"),
        "threadpoolctl": version("threadpoolctl"),
        "Pillow": version("pillow"),
    }


def build_data_fingerprint(metadata_path: str | Path | None = None) -> dict[str, Any]:
    """Hash the dataset, metadata and split manifest; keep the P3 version IDs."""
    if metadata_path is None:
        metadata_path = REPO_ROOT / "docs" / "05_data" / "forecast_dataset_metadata.json"
    metadata_path = Path(metadata_path)
    meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    dataset = REPO_ROOT / meta["dataset"]["path"]
    dataset_rec = file_record(dataset)
    if dataset_rec["sha256"] != meta["dataset"]["sha256"]:
        raise ValueError("dataset SHA does not match P3 metadata")
    sm = meta["split_manifest"]
    sj = file_record(REPO_ROOT / sm["json"]["path"])
    sc = file_record(REPO_ROOT / sm["csv"]["path"])
    if sj["sha256"] != sm["json"]["sha256"] or sc["sha256"] != sm["csv"]["sha256"]:
        raise ValueError("split manifest SHA does not match P3 metadata")
    return {
        "dataset_version": meta["dataset_version"],
        "feature_version": meta["feature_version"],
        "feature_definition_sha256": meta["feature_definition_sha256"],
        "split_version": "forecast_split_manifest:" + sj["sha256"],
        "dataset": dataset_rec,
        "metadata": file_record(metadata_path),
        "split_manifest_json": sj,
        "split_manifest_csv": sc,
        "protocol": file_record(REPO_ROOT / "docs" / "00_protocol" / "research_protocol.md"),
        "main_panel": file_record(REPO_ROOT / "data" / "processed" / "pm25_panel.csv"),
    }


def config_snapshot(paths: Sequence[str | Path]) -> list[dict[str, Any]]:
    """Return full parsed JSON config documents plus their file fingerprints."""
    out: list[dict[str, Any]] = []
    for path in paths:
        p = Path(path)
        doc = json.loads(p.read_text(encoding="utf-8"))
        rec = file_record(p)
        rec["document"] = doc
        out.append(rec)
    return out


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:56] or "run"


def allocate_run_dir(label: str, prefix: str = "p4val") -> tuple[str, Path]:
    """Atomically allocate a new run_id; never reuse or overwrite a run."""
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(LOCAL_TZ).strftime("%Y%m%dT%H%M%S")
    for seq in range(1, 10000):
        run_id = f"{prefix}-{stamp}-{seq:02d}-{_slug(label)}"
        directory = RUNS_DIR / run_id
        try:
            directory.mkdir(exist_ok=False)
        except FileExistsError:
            continue
        return run_id, directory
    raise RuntimeError("could not allocate a unique run id")


class RunRecorder:
    """One auto-created experiment run directory and its manifest."""

    def __init__(self, *, purpose: str, model: str, parameters: Mapping[str, Any],
                 seed: int | None, command: str, data_fingerprint: Mapping[str, Any],
                 config_snapshot_docs: Sequence[Mapping[str, Any]],
                 phase: str = "P4", stage: str = "validation",
                 label: str | None = None, notes: str = "",
                 prefix: str = "p4val") -> None:
        if stage not in ALLOWED_STAGES:
            raise ValueError(f"invalid stage: {stage}")
        self.started_at = now_iso()
        self.run_id, self.run_dir = allocate_run_dir(label or model, prefix=prefix)
        self.finalized = False
        self._git = git_state()
        self._record: dict[str, Any] = {
            "schema_version": RUN_SCHEMA_VERSION,
            "artifact_id": RUN_ARTIFACT_ID,
            "run_id": self.run_id,
            "phase": phase,
            "stage": stage,
            "purpose": purpose,
            "model": model,
            "parameters": dict(parameters),
            "seed": seed,
            "started_at": self.started_at,
            "finished_at": None,
            "status": "running",
            "notes": notes,
            "command": command,
            "git": self._git,
            "data_fingerprint": dict(data_fingerprint),
            "environment": environment_info(),
            "metrics": None,
            "error": None,
            "run_dir": _rel(self.run_dir),
        }
        self._write_new_text("command.txt", command + "\n")
        self._write_new_json("parameters.json", dict(parameters))
        self._write_new_json("config_snapshot.json", list(config_snapshot_docs))
        self._write_new_json("data_fingerprint.json", dict(data_fingerprint))
        self._write_new_json("git_state.json", self._git)
        self._write_new_json("environment.json", self._record["environment"])
        self._flush_manifest()
        self.append_log("run allocated; validation stage; worktree_dirty=%s; wip=%s" % (self._git["dirty"], self._git["wip"]))

    def _write_new_text(self, name: str, text: str) -> Path:
        target = self.run_dir / name
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        return target

    def write_text(self, name: str, text: str) -> Path:
        return self._write_new_text(name, text)

    def _write_new_json(self, name: str, data: Any) -> Path:
        return self._write_new_text(name, _json_text(data))

    def write_json(self, name: str, data: Any) -> Path:
        return self._write_new_json(name, data)

    def write_predictions(self, frame: pd.DataFrame) -> Path:
        target = self.run_dir / "predictions.csv"
        if target.exists():
            raise FileExistsError(target)
        frame.to_csv(target, index=False, lineterminator="\n")
        return target

    def append_log(self, message: str) -> None:
        with (self.run_dir / "log.txt").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"[{now_iso()}] {message}\n")

    def _flush_manifest(self) -> None:
        (self.run_dir / "run.json").write_text(_json_text(self._record), encoding="utf-8", newline="\n")

    def finalize(self, *, status: str = "success", metrics: Mapping[str, Any] | None = None,
                 notes: str | None = None, error: Mapping[str, Any] | None = None) -> None:
        if self.finalized:
            raise RuntimeError("run already finalized")
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"invalid final status: {status}")
        if status == "success":
            if metrics is None or not (self.run_dir / "metrics.json").is_file():
                raise ValueError("success requires metrics.json and metrics payload")
            if not (self.run_dir / "predictions.csv").is_file():
                raise ValueError("success requires predictions.csv")
        if notes is not None:
            self._record["notes"] = notes
        self._record["finished_at"] = now_iso()
        self._record["status"] = status
        self._record["metrics"] = dict(metrics) if metrics is not None else None
        self._record["error"] = dict(error) if error is not None else None
        if metrics is not None and not (self.run_dir / "metrics.json").exists():
            self._write_new_json("metrics.json", dict(metrics))
        if error is not None:
            self._write_new_json("error.json", dict(error))
        self._flush_manifest()
        self.append_log(f"finalized status={status}")
        rebuild_registry()
        self.finalized = True

    def fail_from_exception(self, exc: BaseException) -> None:
        if self.finalized:
            return
        self.append_log("FAILED: " + "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        self.finalize(status="failed", metrics=None, error={
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
        })

    def __enter__(self) -> "RunRecorder":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc is not None and not self.finalized:
            self.fail_from_exception(exc)
        return False


def create_run(**kwargs: Any) -> RunRecorder:
    return RunRecorder(**kwargs)


def _registry_row(rec: Mapping[str, Any]) -> dict[str, Any]:
    git = rec.get("git", {})
    fingerprint = rec.get("data_fingerprint", {})
    dataset = fingerprint.get("dataset", {})
    metrics = rec.get("metrics") or {}
    params = rec.get("parameters") or {}
    has_pred = (REPO_ROOT / rec["run_dir"] / "predictions.csv").is_file()
    return {
        "run_id": rec["run_id"],
        "ts": rec["started_at"],
        "phase": rec["phase"],
        "stage": rec["stage"],
        "purpose": rec["purpose"],
        "git_commit": git.get("head", ""),
        "worktree_dirty": 1 if git.get("dirty") else 0,
        "data_sha256": dataset.get("sha256", ""),
        "config_sha256": fingerprint.get("p4_config_sha256", ""),
        "feature_version": fingerprint.get("feature_version", ""),
        "split_version": fingerprint.get("split_version", ""),
        "model": rec["model"],
        "params_json": _compact_json(params),
        "seed": "" if rec.get("seed") is None else rec.get("seed"),
        "command": rec.get("command", ""),
        "metrics_json": _compact_json(metrics),
        "predictions_path": rec["run_dir"] + "/predictions.csv" if has_pred else "",
        "status": rec["status"],
        "notes": rec.get("notes", ""),
    }


def rebuild_registry() -> Path:
    """Build experiments/registry.csv from run.json files; no manual metrics."""
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    recs: list[dict[str, Any]] = []
    for manifest in sorted(RUNS_DIR.glob("*/run.json")):
        rec = json.loads(manifest.read_text(encoding="utf-8"))
        if rec.get("status") in ALLOWED_STATUSES:
            recs.append(rec)
    recs.sort(key=lambda r: (r.get("started_at", ""), r.get("run_id", "")))
    tmp = REGISTRY_PATH.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(REGISTRY_COLUMNS), lineterminator="\n")
        writer.writeheader()
        for rec in recs:
            writer.writerow(_registry_row(rec))
    tmp.replace(REGISTRY_PATH)
    return REGISTRY_PATH


def read_registry() -> pd.DataFrame:
    return pd.read_csv(REGISTRY_PATH, dtype=str, keep_default_na=False)
