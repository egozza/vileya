#!/usr/bin/env python3
"""Build two independent components, then integrate; originals are read-only by task contract."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

BASE = Path(__file__).resolve().parent
LOCK = threading.Lock()
STATE = {"started": time.time(), "stages": {}}
CLI = shutil.which("hermes")
if not CLI:
    raise SystemExit("hermes executable not found")

def record(name, values):
    with LOCK:
        STATE["stages"].setdefault(name, {}).update(values)
        (BASE / "pipeline-state.json").write_text(json.dumps(STATE, ensure_ascii=False, indent=2))
        print(name, json.dumps(values, ensure_ascii=False), flush=True)

def stage(name, budget, turns):
    command = [CLI, "chat", "--oneshot", "-Q", "--provider", "openai-codex", "-m", "gpt-6.1-sol",
               "--max-turns", str(turns), "--run-budget", str(budget), "--query-file", str(BASE / ("task-" + name + ".txt"))]
    env = os.environ.copy()
    env["HERMES_HOME"] = "/Users/user/.hermes/profiles/personal"
    with (BASE / (name + ".log")).open("w") as log:
        proc = subprocess.Popen(command, cwd=BASE, env=env, stdout=log, stderr=subprocess.STDOUT)
        record(name, {"status": "running", "pid": proc.pid, "started": time.time(), "log": str(BASE / (name + ".log"))})
        try:
            code = proc.wait(timeout=budget + 240)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            code = 124
        record(name, {"status": "exited", "exit_code": code, "finished": time.time()})
        return code

if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(stage, "2d", 2400, 105), pool.submit(stage, "3d", 2400, 105)]
        codes = [future.result() for future in futures]
    print("Component processes ended:", codes, flush=True)
    code = stage("integrate", 2400, 110)
    names = ["vileya-project.dxf", "vileya-project.html", "vileya-project.zip", "integration-tests.json", "README.md"]
    files = {name: {"exists": (BASE/name).is_file(), "bytes": (BASE/name).stat().st_size if (BASE/name).is_file() else 0} for name in names}
    record("delivery", {"files": files, "status": "ready_for_parent_verification" if all(x["exists"] and x["bytes"] for x in files.values()) else "incomplete"})
    log = (BASE / "integrate.log").read_text(errors="replace")
    print("INTEGRATION OUTPUT:\n" + log[-12000:], flush=True)
    raise SystemExit(0 if code == 0 and all(x["exists"] and x["bytes"] for x in files.values()) else 1)
