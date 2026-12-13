"""[INPUT]: Official source bytes, before and after acquisition.
[OUTPUT]: Paragraph changes, issue hints and Markdown for review.
[POS]: Pure comparison layer called by monitor.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import difflib
import re
from html.parser import HTMLParser


class Paragraphs(HTMLParser):
    boundaries = {"p", "li", "br", "div", "section", "tr", "head", "h1", "h2", "h3", "h4", "h5"}
    ignored = {"style", "script", "noscript", "nav", "footer"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.ignored:
            self.depth += 1
        elif not self.depth:
            if tag in self.boundaries:
                self.parts.append("\n")
            if tag == "a" and (url := dict(attrs).get("href")):
                self.parts.append(f" [{url}] ")

    def handle_endtag(self, tag):
        if tag in self.ignored:
            self.depth = max(0, self.depth - 1)
        elif tag in self.boundaries and not self.depth:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.depth:
            self.parts.append(data.replace("\n", " "))


def normalized_lines(content: bytes) -> list[str]:
    if content.startswith(b"%PDF"):
        raise ValueError("Binary documents require manual comparison")
    text = content.decode("utf-8-sig")
    if re.search(r"<[a-zA-Z][^>]*>", text):
        parser = Paragraphs()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


PATTERNS = {
    "numbering": r"^\s*(?:\([a-z0-9]+\)|\d+\.|[A-Z]\.)",
    "citation": r"§|U\.?S\.?C\.?\b|CFR|I&N Dec|https?://|\bINA\b",
    "effective_date": r"effective|applies to|as of|\d{4}-\d{2}-\d{2}",
    "eligibility": r"eligib|qualif|degree|experience|require|must",
    "evidence": r"evidence|proof|document|demonstrat|establish",
    "discretion": r"discretion|balance|may grant|weigh",
}


def binary(before, after):
    return any(blob.startswith(b"%PDF") for blob in (before, after))


def classify_diff(before: bytes, after: bytes) -> dict:
    if binary(before, after):
        return {"kind": "binary_review", "hints": []}
    a, b = map(normalized_lines, (before, after))
    counts = {"added_blocks": 0, "deleted_blocks": 0, "modified_blocks": 0}
    labels = {"insert": "added_blocks", "delete": "deleted_blocks", "replace": "modified_blocks"}
    changed = []
    for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            counts[labels[op]] += 1
            changed.extend(a[i:j] + b[k:l])
    hints = [name for name, pattern in PATTERNS.items()
             if any(re.search(pattern, line, re.I) for line in changed)]
    return {**counts, "kind": "text" if changed else "markup_or_metadata", "hints": hints}


def markdown_diff(before: bytes, after: bytes) -> str:
    if binary(before, after):
        return "Binary document changed. Compare both originals manually."
    lines = difflib.unified_diff(normalized_lines(before), normalized_lines(after),
                                 "previous", "candidate", lineterm="")
    body = "\n".join(lines)
    if not body:
        return "No normalized text change. Review markup and metadata."
    fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", body)), default=0))
    return f"{fence}diff\n{body}\n{fence}\n"
