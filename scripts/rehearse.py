"""[INPUT]: Archived 2022 and 2025 USCIS policy alerts.
[OUTPUT]: A review-only historical comparison outside the snapshot archive.
[POS]: Manual Actions exercise of the standard PR publication path.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import subprocess
from pathlib import Path
from diff import markdown_diff
from monitor import latest_snapshot, ROOT


def extract(record):
    return subprocess.check_output(["pdftotext", "-layout", str(ROOT / record.content_path), "-"])


if __name__ == "__main__":
    old, new = (latest_snapshot(key) for key in ("pa-2022-02", "pa-2025-03"))
    body = markdown_diff(extract(old), extract(new))
    if not body.startswith("```diff"):
        raise ValueError("Expected distinct archived alert text")
    path = Path("reports/rehearsal/archived-alerts.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Historical comparison exercise\n\n"
                    "Two distinct alerts, not a detected revision. Do not merge.\n\n"
                    f"[2022]({old.canonical_url}) SHA-256 `{old.sha256}`\n\n"
                    f"[2025]({new.canonical_url}) SHA-256 `{new.sha256}`\n\n" + body)
