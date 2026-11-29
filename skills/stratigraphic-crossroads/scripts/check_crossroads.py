#!/usr/bin/env python3
"""Check a Stratigraphic Crossroads reading against the engine's rules.

    python3 check_crossroads.py READING.md [--chapter CHAPTER.json|.txt]
                                [--config PATH] [--json]

Exit 0 when there are no errors (warnings allowed), 1 on errors, 2 on usage
or unreadable input. Standard library only.

What it enforces, and where each rule comes from:
  canonical block   heading, two Cresting then two Deferred, Bedrock verdict
                    (docs/system/space-ops.md l.35-61 in the official repo)
  sourcing          each filled pressure gets a source from the spec's five
                    categories and at least one quoted line of evidence
  evidence          with --chapter, every quoted evidence line must appear in
                    the chapter text. A reading cannot cite what isn't there.
  folklore          every folklore item carries a provenance status; folklore
                    terms the reading itself uses must be covered there
                    (Ethics of Use: "carry the attribution forward")
  stamp             engine version and whether the reading is inferred

The rules a human must still settle are listed in
references/open-questions.md; the provisional answers live in the config.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE.parent / "config" / "crossroads.config.json"

HEADING = re.compile(r"^### Stratigraphic Crossroads — Ch\. (\S+)\s*$", re.M)
PRESSURE = re.compile(r"^- (Cresting|Deferred): (.*)$")
BEDROCK = re.compile(r"^\*\*Bedrock:\*\*\s+(\w+)\s+because\s+(\S.*)$", re.I)
SECTION = re.compile(r"^#### (.+?)\s*$", re.M)
QUOTED = re.compile(r'"([^"]+)"')
SLOTS = ["C1", "C2", "D1", "D2"]
MIN_EVIDENCE_WORDS = 3   # a one- or two-word quote matches almost any chapter
PLACEHOLDER = re.compile(r"^\[pressure [A-D]\]$|^\[\.\.\.\]$", re.I)


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------

@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


# --------------------------------------------------------------------------
# Text normalisation (pure)
# --------------------------------------------------------------------------

def normalise(text: str) -> str:
    """Fold curly quotes, non-breaking hyphens and whitespace; drop HTML tags."""
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    table = {"‘": "'", "’": "'", "“": '"', "”": '"',
             "‑": "-", " ": " "}
    for src, dst in table.items():
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text).strip()


def chapter_text(path: Path) -> str:
    """Prose of a chapter: the repo's chapter JSON (blocks[].content) or plain text."""
    raw = path.read_text(encoding="utf-8")
    if path.suffix != ".json":
        return normalise(raw)
    data = json.loads(raw)
    parts = [b.get("content", "") for b in data.get("blocks", []) if isinstance(b, dict)]
    return normalise("\n".join(parts))


def sections(text: str) -> dict[str, str]:
    """Map each '#### Title' to the text under it, up to the next heading."""
    marks = list(SECTION.finditer(text))
    out: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[m.group(1).strip().lower()] = text[m.end():end]
    return out


def term_used(term: str, text: str) -> bool:
    return re.search(r"\b" + re.escape(term) + r"(s|es)?\b", text, re.I) is not None


# --------------------------------------------------------------------------
# Canonical block
# --------------------------------------------------------------------------

def check_canonical(text: str, cfg: dict, rep: Report) -> dict[str, str]:
    """Validate heading, pressures and bedrock. Returns {slot: pressure text}."""
    heads = HEADING.findall(text)
    if len(heads) != 1:
        rep.err(f"expected one '### Stratigraphic Crossroads — Ch. N' heading, found {len(heads)}")
        if not heads:
            return {}
    start = HEADING.search(text).end()
    nxt = SECTION.search(text, start)
    block = text[start:nxt.start() if nxt else len(text)]
    lines = [ln.rstrip() for ln in block.splitlines()]
    bullets = [PRESSURE.match(ln) for ln in lines if PRESSURE.match(ln)]
    kinds = [b.group(1) for b in bullets]
    if kinds != ["Cresting", "Cresting", "Deferred", "Deferred"]:
        rep.err(f"pressures must be Cresting, Cresting, Deferred, Deferred in that order; got {kinds}")
    filled = check_pressure_texts(bullets, cfg, rep)
    check_bedrock(lines, cfg, rep)
    return filled


def check_pressure_texts(bullets: list, cfg: dict, rep: Report) -> dict[str, str]:
    marker = cfg["pressures"]["unfilled_marker"]
    filled: dict[str, str] = {}
    seen: set[str] = set()
    for slot, b in zip(SLOTS, bullets):
        body = b.group(2).strip()
        if not body or PLACEHOLDER.match(body):
            rep.err(f"{slot}: pressure is empty or still the template placeholder")
        elif body == marker:
            rep.warn(f"{slot}: left {marker} (OQ-3: chapter shows no such pressure)")
        elif body.lower() in seen:
            rep.err(f"{slot}: duplicates another pressure")
        else:
            seen.add(body.lower())
            filled[slot] = body
    return filled


def check_bedrock(lines: list[str], cfg: dict, rep: Report) -> None:
    found = [BEDROCK.match(ln) for ln in lines if ln.startswith("**Bedrock:**")]
    if len(found) != 1 or found[0] is None:
        rep.err("expected one '**Bedrock:** Holds|Fractures because <reason>' line")
        return
    verdict = found[0].group(1).capitalize()
    if verdict not in cfg["bedrock"]["verdicts"]:
        rep.err(f"bedrock verdict '{found[0].group(1)}' is not one of {cfg['bedrock']['verdicts']}")


# --------------------------------------------------------------------------
# Sourcing and evidence
# --------------------------------------------------------------------------

def sourcing_rows(body: str) -> dict[str, tuple[str, str]]:
    """Parse '| C1 | contract | "quote" |' rows into {slot: (source, evidence)}."""
    rows: dict[str, tuple[str, str]] = {}
    for ln in body.splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[0] in SLOTS:
            rows[cells[0]] = (cells[1], "|".join(cells[2:]))
    return rows


def check_sourcing(secs: dict, filled: dict, cfg: dict, chapter: str | None,
                   rep: Report) -> None:
    body = secs.get("sourcing")
    if body is None:
        rep.err("missing '#### Sourcing' section")
        return
    rows = sourcing_rows(body)
    allowed = set(cfg["source_categories"])
    for slot in filled:
        if slot not in rows:
            rep.err(f"{slot}: no row in Sourcing")
            continue
        source, evidence = rows[slot]
        parts = [p.strip().lower() for p in source.split(cfg["source_joiner"].strip())]
        bad = [p for p in parts if p not in allowed]
        if not parts or bad:
            rep.err(f"{slot}: source {bad or source!r} not in {sorted(allowed)}")
        check_evidence(slot, evidence, chapter, rep)


def check_evidence(slot: str, evidence: str, chapter: str | None, rep: Report) -> None:
    quotes = QUOTED.findall(normalise(evidence))
    if not quotes:
        rep.err(f"{slot}: evidence must quote the chapter in double quotes")
        return
    short = [q for q in quotes if len(q.split()) < MIN_EVIDENCE_WORDS]
    for q in short:
        rep.err(f"{slot}: evidence \"{q}\" is under {MIN_EVIDENCE_WORDS} words; quote enough to locate it")
    if chapter is None:
        return
    for q in quotes:
        if normalise(q) not in chapter:
            rep.err(f"{slot}: evidence not found in the chapter: \"{q[:60]}\"")


# --------------------------------------------------------------------------
# Folklore provenance, lexicon, register
# --------------------------------------------------------------------------

def check_folklore(secs: dict, cfg: dict, rep: Report) -> str:
    """Check each folklore item's provenance. Returns the items' bold titles.

    Only titles count as coverage for the lexicon check: a term that merely
    appears inside another item's quoted source text has not been given
    provenance of its own.
    """
    body = secs.get("folklore surfaced")
    if body is None:
        rep.err("missing '#### Folklore surfaced' section (write '- None surfaced.' if none)")
        return ""
    items = [ln for ln in body.splitlines() if ln.startswith("- ")]
    statuses = [s for s in cfg["provenance_statuses"] if not s.startswith("_")]
    for ln in items:
        if ln.strip() == "- None surfaced.":
            continue
        m = re.search(r"Provenance:\s*(.+)", ln)
        status = next((s for s in statuses if m and m.group(1).startswith(s)), None)
        if status is None:
            rep.err(f"folklore item lacks a provenance status {statuses}: {ln[:70]}")
        elif cfg["provenance_statuses"][status] == "warn":
            rep.warn(f"provenance is {status} (OQ-11): {ln[:70]}")
        if re.search(r"cite\w*turn\w*", ln):
            rep.err(f"folklore item prints a dead citation token: {ln[:70]}")
    titles = [m.group(1) for ln in items for m in [re.match(r"- \*\*(.+?)\*\*", ln)] if m]
    return "\n".join(titles)


def engine_lines(text: str) -> str:
    """The reading's own claims: pressure and bedrock lines, not quoted evidence."""
    keep = [ln for ln in text.splitlines()
            if PRESSURE.match(ln) or ln.startswith("**Bedrock:**")]
    return "\n".join(keep)


def check_lexicon(text: str, folklore: str, cfg: dict, rep: Report) -> None:
    claims = engine_lines(text)
    lex = cfg["folklore_lexicon"]
    for level, log in (("strict", rep.err), ("soft", rep.warn)):
        for term in lex[level]:
            if term_used(term, claims) and not term_used(term, folklore):
                log(f"'{term}' is used in the reading but no Folklore surfaced item is titled for it")
    for phrase in cfg["instruction_phrases"]["warn"]:
        if phrase in claims.lower():
            rep.warn(f"'{phrase}' reads as instruction; the Almanac is narrative mechanics, not procedure")


def check_stamp(text: str, cfg: dict, rep: Report) -> None:
    stamps = [ln for ln in text.splitlines() if ln.startswith(cfg["stamp_prefix"])]
    if len(stamps) != 1:
        rep.err("expected one provenance stamp line starting '<!-- crossroads:'")
        return
    s = stamps[0]
    if f"engine {cfg['engine_version']}" not in s:
        rep.err(f"stamp does not name engine {cfg['engine_version']}")
    if not re.search(r"reading: (inferred|author)\b", s):
        rep.err("stamp must say 'reading: inferred' (Claude's reading) or 'reading: author'")


# --------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------

def check(text: str, cfg: dict, chapter: str | None = None) -> Report:
    rep = Report()
    filled = check_canonical(text, cfg, rep)
    secs = sections(text)
    check_sourcing(secs, filled, cfg, chapter, rep)
    folklore = check_folklore(secs, cfg, rep)
    check_lexicon(text, folklore, cfg, rep)
    check_stamp(text, cfg, rep)
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check a Stratigraphic Crossroads reading.")
    ap.add_argument("reading", type=Path)
    ap.add_argument("--chapter", type=Path, help="chapter JSON or text the evidence must come from")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        text = args.reading.read_text(encoding="utf-8")
        chapter = chapter_text(args.chapter) if args.chapter else None
    except (OSError, ValueError) as exc:
        print(f"check_crossroads: cannot read input: {exc}", file=sys.stderr)
        return 2
    rep = check(text, cfg, chapter)
    if args.json:
        print(json.dumps({"errors": rep.errors, "warnings": rep.warnings}, indent=2))
    else:
        for e in rep.errors:
            print(f"ERROR  {e}")
        for w in rep.warnings:
            print(f"warn   {w}")
        print(f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s)"
              + ("" if chapter else " (evidence not checked: no --chapter)"))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
