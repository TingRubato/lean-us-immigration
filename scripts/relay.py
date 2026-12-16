"""[INPUT]: Installed collector, official USCIS and DOJ responses and GitHub CLI or repository deploy key.
[OUTPUT]: Complete dated receipt and publication-safe files with a permissionless push signal.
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
        raw, kind = monitor.fetch(source)
        payload = monitor.archive_bytes(source, raw)
        provenance = {}
        if source["format"] == "html":
            provenance = dict(response_sha256=hashlib.sha256(raw).hexdigest(),
                              transformation=monitor.HTML_VERSION)
        monitor.check_archive(source, payload, provenance.get("response_sha256"),
                              provenance.get("transformation"))
        key = source["source_id"]
        (directory / f"{key}.bin").write_bytes(payload)
        records[key] = dict(url=source["canonical_url"], retrieved_at=monitor.utc_now(),
                            sha256=hashlib.sha256(payload).hexdigest(), content_type=kind, **provenance)
        print(key, records[key]["sha256"], flush=True)
    if not records:
        raise monitor.SourceError("No relay sources")
    receipt = json.dumps(records, indent=2) + "\n"
    if monitor.KEY.search(receipt.encode()):
        raise monitor.SourceError("Potential credential in receipt")
    (directory / "receipt.json").write_text(receipt)


def publish(directory, branch=BRANCH):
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

    git("init", "-q", "-b", branch)
    git("remote", "add", "origin", remote)
    exists = git("ls-remote", "--heads", "origin", f"refs/heads/{branch}")
    if exists:
        git("fetch", "-q", "--depth=1", "origin", f"refs/heads/{branch}")
        git("update-ref", "HEAD", "FETCH_HEAD")
    if branch == "observations/aao":
        if exists:
            before = json.loads(git("show", "HEAD:niw.json"))
            after = json.loads((directory / "niw.json").read_text())
            if before == after and not (directory / "heartbeat.json").exists():
                return
            if before != after[:len(before)]:
                raise monitor.SourceError("Refusing to replace AAO history")
        files = ["niw.json"]
        if (directory / "heartbeat.json").exists():
            files.extend(["heartbeat.json", "incremental.json"])
        git("add", "--", *files)
    else:
        git("add", "--", "receipt.json", "*.bin")
    signal = Path(".github/workflows/spark.yml")
    (directory / signal).parent.mkdir(parents=True, exist_ok=True)
    (directory / signal).write_bytes((monitor.ROOT / signal).read_bytes())
    git("add", "--", str(signal))
    git("-c", "user.name=TingRubato", "-c", "user.email=TingRubato@users.noreply.github.com",
        "commit", "-qm", "Record official source observations")
    git("push", "origin", f"HEAD:refs/heads/{branch}")
    print("Published", git("rev-parse", "HEAD"), flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        collect(root)
        publish(root)
