"""Run one agent on one month, in its own process and an empty folder."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .connectors.base import AgentRun, Connector, Flag
from .month import Month

PASSED_ON = ("PATH", "SYSTEMROOT", "TEMP", "TMP")


def _environment() -> dict[str, str]:
    """No keys, no tokens: only what a program needs to start."""
    return {k: os.environ[k] for k in PASSED_ON if k in os.environ} | {
        "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def start(command: list[str], folder: Path, timeout: float) -> str | None:
    """Run a program to the end. Returns None, or one line saying why it stopped."""
    # Output goes to a file, not a pipe: a pipe would keep us waiting for any child the agent leaves behind.
    with tempfile.TemporaryFile() as errors:
        try:
            agent = subprocess.Popen(command, cwd=folder, env=_environment(), stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=errors, start_new_session=sys.platform != "win32")
        except OSError as error:
            return f"The agent could not start: {error}"
        try:
            code = agent.wait(timeout)
        except subprocess.TimeoutExpired:
            _stop(agent)
            return f"The agent passed the {timeout:g}-second time limit"
        if not code:
            return None
        errors.seek(0)
        words = errors.read().decode("utf-8", "replace").strip().splitlines()
        return words[-1][:300] if words else f"The agent stopped with code {code}"


def _stop(agent: subprocess.Popen) -> None:
    """Stop the agent we started and everything it started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(agent.pid)], capture_output=True)
    else:
        os.killpg(agent.pid, signal.SIGKILL)
    agent.kill()
    agent.wait()


def _well_formed(flags: tuple[Flag, ...]) -> tuple[Flag, ...]:
    for f in flags:
        if not isinstance(f.reason, str) or not all(isinstance(i, str) for i in f.record_ids):
            raise TypeError("ids and reasons must be text")
    return flags


def run_agent(connector: Connector, month: Month, *, timeout: float = 60) -> AgentRun:
    """Never raises for the agent's own faults: they come back as `halted`."""
    with tempfile.TemporaryDirectory(prefix="blindspot_", ignore_cleanup_errors=True) as tmp:
        folder, answer = Path(tmp) / "month", Path(tmp) / "answer.json"
        folder.mkdir()
        try:
            ids = connector.write(month, folder)
        except Exception as error:  # connector code may be AI-drafted
            return AgentRun((), f"The month could not be written in the agent's format: {error}", 0.0)
        began = time.perf_counter()
        why = start(connector.command(folder, answer), Path(tmp), timeout)
        seconds = time.perf_counter() - began
        if not why and not answer.exists():
            why = "The agent gave no answer"
        if why:
            return AgentRun((), why, seconds)
        try:
            return AgentRun(_well_formed(connector.read_answer(answer, ids)), None, seconds, connector.read_notes(answer, ids))
        except (ValueError, TypeError, KeyError, AttributeError, OSError, RecursionError) as error:
            return AgentRun((), f"The agent gave an unreadable answer ({type(error).__name__})", seconds)
