"""[INPUT]: Lean sources, declaration register, snapshots, AAO annotations and conditional Lean checks and regression tests.
[OUTPUT]: Nonzero exit for an incomplete verification run.
[POS]: Shared offline entry point after toolchain installation.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_sources():
    register = (ROOT / "docs/legal-mapping.md").read_text().split("## Declaration register")[1]
    mapped = [name for row in register.splitlines() if row.startswith("| ")
              for name in row.split("|")[2].split() if name not in {"Declarations", "---"}]
    declarations = []
    graph = {}
    count = 0
    for path in [ROOT / "USImmigration.lean", *sorted((ROOT / "USImmigration").rglob("*.lean"))]:
        text = path.read_text()
        if re.search(r"\b(sorry|admit|native_decide|axiom|maxRecDepth)\b", text):
            raise ValueError(f"Prohibited proof construct in {path.name}")
        module = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        graph[module] = re.findall(r"^import (USImmigration[.\w]*)", text, re.M)
        declarations.extend(re.findall(r"^(?:def|structure|inductive|theorem) ([\w.]+)", text, re.M))
        count += len(re.findall(r"^theorem ", text, re.M))
    reached = set()
    pending = ["USImmigration"]
    while pending:
        module = pending.pop()
        if module not in reached:
            reached.add(module)
            pending.extend(graph[module])
    if reached != graph.keys():
        raise ValueError(f"Modules missing from audit: {graph.keys() - reached}")
    if sorted(mapped) != sorted(declarations):
        raise ValueError(f"Check declaration mappings: {set(mapped) ^ set(declarations)}")
    if count < 20:
        raise ValueError("Expected at least twenty named theorems")
    print(f"Mapped {len(mapped)} declarations including {count} named theorems", flush=True)


if __name__ == "__main__":
    os.chdir(ROOT)
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12+ required")
    check_sources()
    from monitor import KEY
    for folder in ("data", "reports", "corpus"):
        for path in Path(folder).rglob("*"):
            if path.is_file() and KEY.search(path.read_bytes()):
                raise ValueError(f"Potential credential in {path}")
    for command in [
        [sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests"],
        [sys.executable, "scripts/monitor.py", "--check"],
        [sys.executable, "scripts/ecfr.py", "--check"],
        [sys.executable, "scripts/aao.py"],
        ["lake", "build"],
        ["lake", "env", "lean", "Audit.lean"],
        [sys.executable, "scripts/check_aao.py"],
    ]:
        subprocess.run(command, check=True)
