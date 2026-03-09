#!/usr/bin/env python3
"""Fetch official aviation investigation sources and normalize them into Markdown."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "raw"
CLEAN_DIR = ROOT / "cleaned"
META_DIR = ROOT / "metadata"
MANIFEST = META_DIR / "sources.json"
INDEX_MD = META_DIR / "report-index.md"


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    lines = []
    previous_blank = False
    previous_line = None
    for raw_line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            if not previous_blank:
                lines.append("")
            previous_blank = True
            continue
        if previous_line == line:
            continue
        lines.append(line)
        previous_blank = False
        previous_line = line
    return "\n".join(lines).strip()


def normalize_pdf_text(text: str) -> str:
    text = normalize_whitespace(text)
    cleaned_lines = []
    for line in text.splitlines():
        if re.fullmatch(r"\d+", line):
            continue
        if re.fullmatch(r"F-[A-Z0-9]+.*-\d+-", line):
            continue
        if len(line) <= 2 and line.lower() not in {"af", "mu"}:
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def download_source(item: dict) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    suffix = ".pdf" if item["format"] == "pdf" else ".html"
    target = RAW_DIR / f"{item['id']}{suffix}"
    if target.exists():
        return target
    response = requests.get(item["source_url"], timeout=60)
    response.raise_for_status()
    target.write_bytes(response.content)
    return target


def extract_caac_html(path: Path) -> str:
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    node = soup.select_one(".TRS_Editor") or soup.select_one(".content") or soup.body
    return normalize_whitespace(node.get_text("\n", strip=True) if node else "")


def extract_ntsb_html(path: Path) -> str:
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    parts: list[str] = []
    for section_id in ("whatSection", "findingsSection", "whySection", "recommendationSection"):
        node = soup.find(id=section_id)
        if not node:
            continue
        text = normalize_whitespace(node.get_text("\n", strip=True))
        if text:
            parts.append(text)
    if not parts:
        node = soup.select_one("main") or soup.body
        if node:
            parts.append(normalize_whitespace(node.get_text("\n", strip=True)))
    return "\n\n".join(p for p in parts if p)


def extract_generic_html(path: Path) -> str:
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    node = soup.select_one("main") or soup.body
    return normalize_whitespace(node.get_text("\n", strip=True) if node else "")


def extract_pdf(path: Path) -> str:
    txt_path = path.with_suffix(".txt")
    subprocess.run(
        ["pdftotext", "-layout", str(path), str(txt_path)],
        check=True,
    )
    return normalize_pdf_text(txt_path.read_text(encoding="utf-8", errors="ignore"))


def extract_text(item: dict, path: Path) -> str:
    if item["format"] == "pdf":
        return extract_pdf(path)
    if item["agency"] == "CAAC":
        return extract_caac_html(path)
    if item["agency"] == "NTSB":
        return extract_ntsb_html(path)
    return extract_generic_html(path)


def render_markdown(item: dict, cleaned_text: str) -> str:
    meta_lines = [
        f"- `id`: `{item['id']}`",
        f"- `agency`: `{item['agency']}`",
        f"- `country`: `{item['country']}`",
        f"- `language`: `{item['language']}`",
        f"- `event_date`: `{item['event_date']}`",
        f"- `published_date`: `{item['published_date']}`",
        f"- `aircraft`: {item['aircraft']}",
        f"- `focus`: {item['focus']}",
        f"- `source_url`: {item['source_url']}",
    ]
    return "\n".join(
        [
            f"# {item['title']}",
            "",
            "## Metadata",
            "",
            *meta_lines,
            "",
            "## Cleaned Text",
            "",
            cleaned_text,
            "",
        ]
    )


def build_index(items: list[dict]) -> str:
    lines = [
        "# Aviation FMEA Corpus Index",
        "",
        "This index tracks the official public investigation reports collected for the aviation fault GraphRAG corpus.",
        "",
    ]
    for item in items:
        lines.extend(
            [
                f"## {item['title']}",
                "",
                f"- `id`: `{item['id']}`",
                f"- `agency`: `{item['agency']}`",
                f"- `aircraft`: {item['aircraft']}",
                f"- `focus`: {item['focus']}",
                f"- `source_url`: {item['source_url']}",
                f"- `cleaned_md`: `cleaned/{item['id']}.md`",
                "",
            ]
        )
    return "\n".join(lines)


def main() -> None:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)
    for item in items:
        raw_path = download_source(item)
        cleaned_text = extract_text(item, raw_path)
        md_path = CLEAN_DIR / f"{item['id']}.md"
        md_path.write_text(render_markdown(item, cleaned_text), encoding="utf-8")
    INDEX_MD.write_text(build_index(items), encoding="utf-8")


if __name__ == "__main__":
    main()
