"""[INPUT]: A validated AAO record and its official PDF bytes.
[OUTPUT]: Conservative, page-cited Dhanasar findings for a separate enrichment record.
[POS]: Keeps automated reasoning extraction outside the append-only decision register.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from typing import Any


METHOD = "dhanasar_reasoning_v3"
PRONGS = ("substantial_merit", "national_importance", "well_positioned", "balancing")
ENDEAVOR = r"(?:(?:the(?: petitioner['’]s)?|his|her|their|its) )?proposed endeavor"
INDICATOR_PATTERNS = {
    "business_plan": re.compile(r"\bbusiness plan\b", re.I),
    "economic_impact": re.compile(r"\b(?:economic impact|economic benefit)\b", re.I),
    "expert_opinion": re.compile(r"\b(?:expert opinion|expert letter)\b", re.I),
    "job_creation": re.compile(r"\b(?:job creation|create jobs?)\b", re.I),
    "patent": re.compile(r"\bpatent(?:ed|s)?\b", re.I),
    "publication": re.compile(r"\b(?:publications?|published research|journal articles?)\b", re.I),
    "recommendation_letter": re.compile(
        r"\b(?:(?:recommendation|support) letters?|letters? of\s*(?:support|recommendation))\b", re.I),
}
NEGATIVE_PATTERNS = {
    "substantial_merit": re.compile(
        r"\b(?:has not|did not) (?:established|establish|demonstrated|demonstrate|shown|show) "
        r"(?:substantial merit|that .*? proposed endeavor .*? substantial merit)\b",
        re.I,
    ),
    "national_importance": re.compile(
        r"\b(?:has not|did not) (?:established|establish|demonstrated|demonstrate|shown|show) "
        r"(?:(?:its|the) national importance|that .*? proposed endeavor .*? national importance)\b|"
        rf"\bthe record does not establish (?:that )?{ENDEAVOR} (?:has|is of) national importance\b",
        re.I,
    ),
    "well_positioned": re.compile(
        r"\b(?:has not|did not) (?:established|establish|demonstrated|demonstrate|shown|show) "
        r"(?:that .*? is well[- ]positioned|.*? well[- ]positioned to advance|"
        r"that (?:he|she|they) (?:meets?|satisf(?:y|ies)) (?:the )?second (?:Dhanasar )?prong)\b",
        re.I,
    ),
    "balancing": re.compile(
        r"\b(?:has not|did not) (?:established|establish|demonstrated|demonstrate|shown|show) "
        r"(?:that waiving the job offer would be beneficial to the united states|"
        r"that .*? would be beneficial to the united states to waive|"
        r"that .*? beneficial .*? waive .*? job offer|"
        r"on balance.*?(?:would not be beneficial|not beneficial))\b",
        re.I,
    ),
}
POSITIVE_PATTERNS = {
    "substantial_merit": re.compile(
        r"\b(?:has|have) (?:established|demonstrated|shown) "
        r"(?:substantial merit|that .*? proposed endeavor [^,;]*? substantial merit)\b|"
        rf"\b(?:we|and) (?:conclude|find|determine) that {ENDEAVOR} "
        r"(?:has|is of) substantial merit\b", re.I),
    "national_importance": re.compile(
        r"\b(?:has|have) (?:established|demonstrated|shown) "
        r"(?:the national importance of|that .*? proposed endeavor [^,;]*? national importance)\b|"
        rf"\b(?:we|and) (?:conclude|find|determine) that {ENDEAVOR} "
        r"(?:has|is of) (?:substantial merit (?:as well as|and) )?national importance\b", re.I),
    "well_positioned": re.compile(
        r"\b(?:has|have) (?:established|demonstrated|shown) "
        r"(?:that .*? is well[- ]positioned|.*? well[- ]positioned to advance|"
        r"that (?:he|she|they) (?:meets?|satisf(?:y|ies)) (?:the )?second (?:Dhanasar )?prong)\b", re.I),
    "balancing": re.compile(
        r"\b(?:has|have) (?:established|demonstrated|shown) "
        r"(?:that waiving the job offer would be beneficial to the united states|"
        r"that .*? would be beneficial to the united states to waive|"
        r"that .*? beneficial .*? waive .*? job offer|"
        r"on balance.*?would be beneficial)\b|"
        r"\b(?:offers|provides) contributions of such value that,? on balance,? "
        r"they would benefit the united states\b", re.I),
}
RESERVED_PATTERNS = {
    "substantial_merit": re.compile(r"\bwe reserve .*?(?:substantial merit|first prong)\b", re.I),
    "national_importance": re.compile(r"\bwe reserve .*?national importance\b", re.I),
    "well_positioned": re.compile(
        r"\bwe (?:.*? )?reserve\b.*?\b(?:well positioned|second (?:and third )?(?:Dhanasar )?prongs?)\b", re.I),
    "balancing": re.compile(
        r"\bwe (?:.*? )?reserve\b.*?\b(?:third (?:Dhanasar )?prongs?|on balance|waiv(?:e|ing) the job offer)\b",
        re.I),
}
CURRENT_AAO = re.compile(
    r"\b(?:we (?:agree|conclude|find|determine|affirm|reserve|"
    r"(?:decline to reach|need not reach)[^;]*?\breserve)|upon (?:de novo )?review,? we|"
    r"on appeal,? we)\b",
    re.I,
)
PRIOR_DECISION = re.compile(
    r"\b(?:uscis|scops|the director|the service center|the prior decision) "
    r"(?:further )?(?:concluded|found|determined|stated|denied)\b",
    re.I,
)
CLAUSE_BOUNDARY = re.compile(r"[,;]\s*(?:but|whereas|while)\s+", re.I)
FIRST_PRONG_CONCLUSION = re.compile(
    r"^as the petitioner has demonstrated both the substantial merit and national importance "
    r"of (?:his|her|their) proposed (?:research|endeavor)[^,;]*, "
    r"(?:he|she|they) (?:has|have) established that (?:he|she|they) meets? the first prong "
    r"of the Dhanasar framework\b", re.I)
SECOND_PRONG_CONCLUSION = re.compile(
    r"^accordingly, the petitioner has demonstrated that (?:he|she|they) "
    r"(?:meets?|satisf(?:y|ies)) the second prong of the Dhanasar framework\b", re.I)
FIRST_PRONG_SHORTFALL = re.compile(
    r"^(?:as )?the petitioner has not (?:met|satisfied) the (?:requisite )?first prong "
    r"of the Dhanasar (?:analytical )?framework\b", re.I)
RESERVES_REMAINING = re.compile(
    r"\bwe (?:decline to reach and hereby )?reserve\b[^.;]*"
    r"\bremaining (?:Dhanasar prongs|prongs of the Dhanasar (?:analytical )?framework)\b", re.I)
NEGATION = re.compile(r"\b(?:(?:does|do|is|are|was|were|has|have|would|will) not|lacks?)\b", re.I)


def matches_finding(pattern: re.Pattern[str], field: str, status: str, clause: str,
                    after_first_prong_shortfall: bool) -> bool:
    if FIRST_PRONG_CONCLUSION.search(clause):
        return status == "established" and field in {"substantial_merit", "national_importance"}
    if status == "established" and NEGATIVE_PATTERNS[field].search(clause):
        return False
    if (status == "reserved" and field in {"well_positioned", "balancing"}
            and after_first_prong_shortfall and RESERVES_REMAINING.search(clause)):
        return True
    match = pattern.search(clause)
    return bool(match and (status != "established" or not NEGATION.search(match[0])))


def pdf_pages(raw: bytes) -> list[str]:
    """Return normalized PDF pages while retaining their source positions."""
    try:
        text = subprocess.run(
            ["pdftotext", "-", "-"], input=raw, capture_output=True, check=True, timeout=20
        ).stdout.decode("utf-8")
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise ValueError("Cannot extract decision PDF") from error
    return [" ".join(page.split()) for page in text.split("\f")]


def sentences(page: str) -> list[str]:
    return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", page) if sentence.strip()]


def attribution(clause: str, inherited: str) -> str:
    """Prefer the expressed speaker and retain the source across a conjunction."""
    if PRIOR_DECISION.search(clause):
        return "reported_prior_finding"
    if (CURRENT_AAO.search(clause) or FIRST_PRONG_CONCLUSION.search(clause)
            or SECOND_PRONG_CONCLUSION.search(clause)):
        return "current_aao"
    return inherited


def extract_reasons(row: dict[str, Any], raw: bytes) -> dict[str, Any]:
    """Extract explicit AAO findings, retaining unresolved mentions in ambiguous."""
    if row.get("proceeding") != "appeal":
        return {
            "document": row["document"],
            "sha256": row["sha256"],
            "method": METHOD,
            "findings": {prong: None for prong in PRONGS},
            "ambiguous": [],
            "indicators": [],
        }
    digest = hashlib.sha256(raw).hexdigest()
    if digest != row["sha256"]:
        raise ValueError("Decision hash mismatch")

    findings: dict[str, dict[str, Any] | None] = {prong: None for prong in PRONGS}
    ambiguous: list[dict[str, Any]] = []
    indicators: dict[str, dict[str, Any]] = {}
    conflicts = set()
    pages = pdf_pages(raw)
    order = row.get("order_page")
    if not any(pages[:order]) or (order is not None and (len(pages) < order or not pages[order - 1])):
        raise ValueError("Decision text does not reach the registered order page")
    for page_number, page in enumerate(pages[:order], 1):
        recent_shortfall = 0
        for sentence_number, sentence in enumerate(sentences(page), 1):
            if FIRST_PRONG_SHORTFALL.search(sentence):
                recent_shortfall = sentence_number
            after_shortfall = 0 < recent_shortfall >= sentence_number - 2
            source = "unattributed"
            clauses = []
            for clause in CLAUSE_BOUNDARY.split(sentence):
                source = attribution(clause, source)
                clauses.append((clause, source))
            for status, patterns in (("not_established", NEGATIVE_PATTERNS),
                                     ("established", POSITIVE_PATTERNS),
                                     ("reserved", RESERVED_PATTERNS)):
                for prong, pattern in patterns.items():
                    for clause, source in clauses:
                        if prong in conflicts or not matches_finding(pattern, prong, status, clause, after_shortfall):
                            continue
                        existing = findings[prong]
                        if source == "current_aao" and existing and existing["status"] != status:
                            ambiguous.extend({"prong": prong, "page": page, "reason": "conflicting_phrases"}
                                             for page in sorted({existing["page"], page_number}))
                            findings[prong] = None
                            conflicts.add(prong)
                        elif source == "current_aao" and existing is None:
                            findings[prong] = {
                                "status": status,
                                "page": page_number,
                                "attribution": source,
                            }
                        elif source != "current_aao":
                            ambiguous.append({"prong": prong, "page": page_number, "reason": source})
            for name, pattern in INDICATOR_PATTERNS.items():
                if pattern.search(sentence) and name not in indicators:
                    indicators[name] = {"name": name, "page": page_number, "attribution": "document_mention"}
    return {
        "document": row["document"],
        "sha256": row["sha256"],
        "method": METHOD,
        "findings": findings,
        "ambiguous": ambiguous,
        "indicators": list(indicators.values()),
    }
