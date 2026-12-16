"""[INPUT]: Reviewed collector files, push signal and macOS user launchd domain.
[OUTPUT]: Isolated local agency schedule without saved credentials.
[POS]: Installs the producer of the observations/uscis data branch.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

LABEL = "org.tingrubato.lean-us-immigration.uscis"
ROOT = Path(__file__).resolve().parents[1]
DEST = Path.home() / "Library/Application Support" / LABEL


def install():
    for command in ("gh", "git", "pdftotext"):
        if not shutil.which(command):
            raise SystemExit(f"Missing {command}")
    for name in ("scripts/relay.py", "scripts/monitor.py", "scripts/diff.py",
                 "corpus/manifest.json", ".github/workflows/spark.yml"):
        target = DEST / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    path = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    path.parent.mkdir(exist_ok=True)
    config = dict(Label=LABEL, ProgramArguments=[sys.executable, "-Eu", str(DEST / "scripts/relay.py")],
                  EnvironmentVariables={"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
                  WorkingDirectory=str(DEST), StartCalendarInterval={"Hour": 3, "Minute": 15},
                  StandardOutPath=str(DEST / "collector.log"), StandardErrorPath=str(DEST / "error.log"))
    domain = f"gui/{os.getuid()}"
    if path.exists():
        subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], check=False)
    path.write_bytes(plistlib.dumps(config))
    subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)
    subprocess.run(["launchctl", "kickstart", f"{domain}/{LABEL}"], check=True)


if __name__ == "__main__":
    install()
