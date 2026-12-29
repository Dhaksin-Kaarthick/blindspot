"""Download the agents under test at fixed versions, each with its own Python environment.

Reads agents.local.json (not in git), shaped like:
{"agent_a": {"url": "https://...", "commit": "<full hash>", "packages": ["pandas==3.1.2"]}}
"""
import json
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def setup(name: str, spec: dict) -> None:
    home = ROOT / "agents" / name
    repo, env, done = home / "repo", home / "venv", home / "ready.json"
    if done.exists() and json.loads(done.read_text(encoding="utf-8")) == spec:
        print(f"{name}: already ready")
        return
    if not repo.exists():
        repo.mkdir(parents=True)
        run("git", "init", "-q", cwd=repo)
        run("git", "remote", "add", "origin", spec["url"], cwd=repo)
    run("git", "fetch", "-q", "--depth", "1", "origin", spec["commit"], cwd=repo)
    run("git", "checkout", "-q", spec["commit"], cwd=repo)
    venv.create(env, with_pip=True)
    python = env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    run(str(python), "-m", "pip", "install", "-q", "--only-binary=:all:", "--disable-pip-version-check", *spec["packages"])
    done.write_text(json.dumps(spec), encoding="utf-8")
    print(f"{name}: ready")


if __name__ == "__main__":
    config = ROOT / "agents.local.json"
    if not config.exists():
        sys.exit("agents.local.json is missing. See the top of this file for its shape.")
    agents = {k: v for k, v in json.loads(config.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    wanted = sys.argv[1:] or list(agents)
    for name in wanted:
        setup(name, agents[name])
