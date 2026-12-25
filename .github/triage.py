"""Add routing labels only. Never approve observations or change research status."""
import json
import os
import re
import subprocess

AREAS = {
    "lean": (r"\.lean$|^lean-toolchain$", r"\b(lean|theorem|proof)\b|定理|证明"),
    "sources": (r"^(corpus/|data/(snapshots|changes|ecfr)/|reports/policy-changes/|scripts/(monitor|ecfr|diff)\.py)", r"\b(USCIS|eCFR|sources?|snapshots?)\b|法源"),
    "aao": (r"^(data/decisions/|reports/aao/|scripts/[^/]*aao|\.github/workflows/aao\.yml)", r"\bAAO\b|上诉"),
    "site": (r"^(site/|scripts/build_pages\.py)", r"\b(site|pages|dashboard)\b|网站"),
    "infra": (r"^(\.github/|scripts/(relay|install_relay|niw-))", r"\[Daily pipeline\]|\b(CI|workflow|relay|pipeline)\b|工作流"),
}
KINDS = {
    "incident": r"^\[Daily pipeline\].*failed$",
    "source-review": r"^Review official source snapshots",
    "case-review": r"Review new AAO reasoning and orders",
    "bug": r"^(fix|bug)\b|\b(broken|fails?|failed|error)\b|故障",
    "docs": r"^docs?\b",
    "infra": r"^(ci|infra|build|chore)\b",
}
SENSITIVE = r"^(\.github/workflows/|USImmigration/Kernel\.lean|Audit\.lean|scripts/verify_all\.py|lean-toolchain|lakefile\.toml)"


def missing(title, paths, labels):
    """Classify PRs by path, Issues by title. Respect manual choices per family."""
    existing = set(labels)
    add = set()
    if "triage:skip" in existing:
        return []
    if not any(label.startswith("area:") for label in existing):
        for area, (files, words) in AREAS.items():
            if (any(re.search(files, p) for p in paths) if paths else re.search(words, title, re.I)):
                add.add("area:" + area)
    if not any(label.startswith("kind:") for label in existing) and not existing & {
        "bug", "enhancement", "documentation", "dependencies", "question"
    }:
        for kind, pattern in KINDS.items():
            if re.search(pattern, title, re.I):
                add.add("kind:" + kind)
                break
    if any(re.search(SENSITIVE, p) for p in paths):
        add.add("high-impact")
    return sorted(add - existing)


def main():
    repo = "repos/" + os.environ["GITHUB_REPOSITORY"]
    number = os.getenv("NUMBER")
    event = os.getenv("GITHUB_EVENT_NAME")
    preview = event not in {"issues", "pull_request_target", "schedule"}
    if event == "workflow_dispatch":
        preview = os.getenv("DRY_RUN") != "false"

    def read(path):
        return json.loads(subprocess.check_output(["gh", "api", repo + path]))

    def pages(path):
        result = subprocess.check_output(["gh", "api", "--paginate", "--slurp", repo + path])
        return [item for page in json.loads(result) for item in page]

    items = [read(f"/issues/{int(number)}")] if number else pages("/issues?state=open&per_page=100")
    for item in items:
        if item["state"] != "open":
            continue
        num = item["number"]
        paths = []
        if "pull_request" in item:
            pr = read(f"/pulls/{num}")
            if pr["base"]["ref"] != "main":
                continue
            files = pages(f"/pulls/{num}/files?per_page=100")
            if len(files) != pr["changed_files"]:
                raise RuntimeError(f"Incomplete file list for #{num}")
            paths = [f[key] for f in files for key in ("filename", "previous_filename") if key in f]
        labels = missing(item["title"], paths, [label["name"] for label in item["labels"]])
        print(f"#{num} {'preview' if preview else 'add'}: {', '.join(labels) or 'no changes'}")
        if labels and not preview:
            subprocess.run(["gh", "api", "--silent", "--method", "POST",
                            f"{repo}/issues/{num}/labels", "--input", "-"],
                           input=json.dumps({"labels": labels}), text=True, check=True)


if __name__ == "__main__":
    main()
