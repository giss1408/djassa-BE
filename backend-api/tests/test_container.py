"""Container settings that keep the server alive for weeks: no zombie processes.

A shell-form health check runs `/bin/sh -c "<cmd>"`. When a check times out Docker kills
the shell, and its child is re-parented to PID 1 (uvicorn or celery), which may never reap
it: one zombie per timed-out check, until pids_limit is reached and the server can no
longer start a worker or run its health check (scolaris and eventAfrik, 2026-12-07: 188
zombies). Two guards: every check in exec form, and an init process (tini,
`init: true`) as PID 1. Also: deploy.sh picks the image and can skip migrations."""

import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parents[1]  # backend-api


def _services() -> dict:
    # safe_load resolves the `<<: *common` merges
    return yaml.safe_load((HERE / "compose.platform.yaml").read_text())["services"]


def test_every_dockerfile_healthcheck_is_in_exec_form():
    lines = []
    for path in HERE.glob("Dockerfile*"):
        text = re.sub(r"\\\n\s*", " ", path.read_text())
        lines += [(path.name, x.strip()) for x in text.splitlines() if x.startswith("HEALTHCHECK")]
    shell_form = [x for x in lines if not re.search(r"\bCMD \[", x[1]) and not x[1].endswith("NONE")]
    assert not shell_form, f"shell-form HEALTHCHECK leaks a zombie per timed-out check: {shell_form}"


def test_every_compose_healthcheck_is_in_exec_form():
    shell_form = {
        name: s["healthcheck"]["test"]
        for name, s in _services().items()
        if "healthcheck" in s and s["healthcheck"]["test"][0] != "CMD"
    }
    assert not shell_form, f"shell-form healthcheck in compose: {shell_form}"


def test_every_platform_service_runs_an_init_process():
    missing = [name for name, s in _services().items() if s.get("init") is not True]
    assert not missing, f"services without `init: true` (PID 1 would not reap zombies): {missing}"


def test_deploy_chooses_the_image_and_can_skip_migrations():
    text = (HERE / "compose.platform.yaml").read_text()
    assert "${FIDELIA_IMAGE:-fidelia-backend:local}" in text, "the image must follow FIDELIA_IMAGE"
    web = _services()["web"]
    assert web.get("environment", {}).get("RUN_MIGRATIONS") == "${RUN_MIGRATIONS:-1}"
    assert '[ "$${RUN_MIGRATIONS:-1}" = 0 ] ||' in web["command"][2], "migrations must be skippable"


def test_the_worker_check_pings_its_own_node():
    worker = _services()["worker"]
    node = f"celery@{worker['hostname']}"
    test = worker["healthcheck"]["test"]
    assert test[test.index("-d") + 1] == node, "without -d the ping waits out its whole timeout"
