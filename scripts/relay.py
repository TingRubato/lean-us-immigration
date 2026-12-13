"""[INPUT]: Installed collector, official USCIS and DOJ responses and GitHub CLI or repository deploy key.
[OUTPUT]: Complete dated receipt and raw files on a data-only branch.
[POS]: Trusted local acquisition boundary, never executes remote repository code.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time

import monitor

REMOTE = "https://github.com/TingRubato/lean-us-immigration.git"
BRANCH = "observations/uscis"


def collect(directory):
    records = {}
    for source in monitor.load_manifest():
        if not monitor.uses_relay(source):
            continue
        if records:
            time.sleep(1)
        payload, kind = monitor.fetch(source)
        if any(pattern.search(payload) for pattern in monitor.SENSITIVE_PATTERNS):
            raise monitor.SourceError("Potential personal identifier")
        key = source["source_id"]
        (directory / f"{key}.bin").write_bytes(payload)
        records[key] = dict(url=source["canonical_url"], retrieved_at=monitor.utc_now(),
                            sha256=hashlib.sha256(payload).hexdigest(), content_type=kind)
        print(key, records[key]["sha256"], flush=True)
    if not records:
        raise monitor.SourceError("No relay sources")
    (directory / "receipt.json").write_text(json.dumps(records, indent=2) + "\n")


def publish(directory):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    remote = REMOTE
    if key := env.get("NIW_DEPLOY_KEY"):
        remote = REMOTE.replace("https://github.com/", "git@github.com:")
        env["GIT_SSH_COMMAND"] = shlex.join([
            "ssh", "-F", "/dev/null", "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=20", "-i", key,
        ])
    else:
        env["GH_TOKEN"] = subprocess.check_output(
            ["gh", "auth", "token", "-u", "TingRubato"], text=True).strip()

    def git(*args):
        return subprocess.check_output(["git", "-c", "credential.helper=", "-c",
                                        "credential.helper=!gh auth git-credential", *args],
                                       cwd=directory, env=env, text=True).strip()

    git("init", "-q", "-b", BRANCH)
    git("remote", "add", "origin", remote)
    if git("ls-remote", "--heads", "origin", f"refs/heads/{BRANCH}"):
        git("fetch", "-q", "--depth=1", "origin", f"refs/heads/{BRANCH}")
        git("update-ref", "HEAD", "FETCH_HEAD")
    git("add", "--", "receipt.json", "*.bin")
    git("-c", "user.name=TingRubato", "-c", "user.email=TingRubato@users.noreply.github.com",
        "commit", "-qm", "Record official USCIS and DOJ retrieval")
    git("push", "origin", f"HEAD:refs/heads/{BRANCH}")
    print("Published", git("rev-parse", "HEAD"), flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        collect(root)
        publish(root)
