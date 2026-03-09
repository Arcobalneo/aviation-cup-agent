#!/usr/bin/env python3
"""Extract FMEA-style problem cards from cleaned aviation investigation reports."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from json_repair import repair_json

REPO_ROOT = Path("/Users/gyzou/WorkSpace/nanobot")
AVIATION_ROOT = REPO_ROOT / "aviation-cup"
CORPUS_ROOT = AVIATION_ROOT / "fmea-corpus"
GRAPH_ROOT = AVIATION_ROOT / "fmea-graph"
DEFAULT_CONFIG_PATH = Path("/Users/gyzou/WorkSpace/jiaojie-doc/cf_gateway_config.json")
DEFAULT_MODEL = "openai/gpt-5.2"


SYSTEM_PROMPT = """You are extracting structured aviation fault-diagnosis graph data from
public investigation reports.

Return JSON only. No markdown. No prose.

Requirements:
- Read the provided report excerpt and extract 1-4 problem cards.
- Each card must represent one coherent failure/risk chain.
- Normalize node names into concise English labels for graph reuse.
- Keep evidence quotes in the source language.
- Only include claims supported by the excerpt.
- Prefer explicit report findings over speculative interpretation.
- If some fields are unknown, use empty strings or empty arrays.

Return this JSON object:
{
  "case": {
    "title": "string",
    "agency": "string",
    "language": "string",
    "report_type": "accident|incident|progress_report|investigation_report|other",
    "event_date": "YYYY-MM-DD or empty",
    "publish_date": "YYYY-MM-DD or empty",
    "aircraft_model": "string",
    "operator": "string",
    "flight_phase": "taxi|takeoff|initial_climb|climb|cruise|descent|approach|landing|post_landing|ground_maintenance|unknown",
    "severity": "incident|serious_incident|accident|major_accident|unknown",
    "summary": "short string"
  },
  "problem_cards": [
    {
      "card_id": "pc1",
      "problem_statement": "short string",
      "system_domain": "airframe_structure|flight_control|propulsion|hydraulic|avionics|landing_gear|sensor|maintenance|operation|safety_management|other",
      "flight_phase": "same enum as above or unknown",
      "scenario": {
        "flight_phase": "same enum or unknown",
        "weather": "string",
        "mission_type": "string",
        "airport_env": "string",
        "description": "short string"
      },
      "assets": [
        {
          "name": "string",
          "asset_type": "aircraft|engine|rotorcraft|sensor|actuator|structure|landing_gear|system|other",
          "system_domain": "enum or other",
          "description": "short string"
        }
      ],
      "functions": [
        {
          "name": "string",
          "system_domain": "enum or other",
          "description": "short string"
        }
      ],
      "failure_modes": [
        {
          "name": "string",
          "mode_class": "loss|degradation|erroneous_output|structural_damage|inspection_omission|control_error|maintenance_error|other",
          "system_domain": "enum or other",
          "description": "short string"
        }
      ],
      "effects": [
        {
          "name": "string",
          "effect_level": "local|system|mission|safety|other",
          "description": "short string"
        }
      ],
      "causes": [
        {
          "name": "string",
          "cause_type": "technical|human|maintenance|organizational|environmental|regulatory|other",
          "description": "short string"
        }
      ],
      "controls": [
        {
          "name": "string",
          "control_type": "inspection|training|procedure|warning|maintenance|safety_management|design|other",
          "status": "existing|missing|ineffective|recommended|unknown",
          "description": "short string"
        }
      ],
      "recommendations": [
        {
          "text": "string",
          "target_org": "string",
          "priority": "high|medium|low|unknown",
          "recommendation_type": "training|inspection|procedure|design|oversight|maintenance|other"
        }
      ],
      "observed_events": [
        {
          "name": "string",
          "event_type": "warning|system_state|crew_action|environment|impact|failure|inspection|other",
          "timestamp_text": "string",
          "description": "short string"
        }
      ],
      "findings": [
        {
          "text": "string",
          "finding_class": "probable_cause_related|risk_related|other|direct_cause|management_cause|key_issue",
          "confidence_level": "explicit|strongly_supported|tentative"
        }
      ],
      "evidence": [
        {
          "quote": "string",
          "section": "string",
          "page_hint": "string"
        }
      ]
    }
  ]
}
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sources",
        type=Path,
        default=CORPUS_ROOT / "metadata" / "sources.json",
    )
    parser.add_argument(
        "--cleaned-dir",
        type=Path,
        default=CORPUS_ROOT / "cleaned",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=GRAPH_ROOT / "data" / "extractions",
    )
    parser.add_argument(
        "--gateway-config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--ids", default="")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-snippet-chars", type=int, default=18000)
    return parser.parse_args()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def strip_markdown_wrapper(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    return stripped.strip()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "unknown"


def load_response_text(payload: dict[str, Any]) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise ValueError(f"LLM response missing choices: {payload}")
    message = choices[0].get("message", {})
    content = message.get("content", "")
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if text:
                    parts.append(text)
        return "\n".join(parts).strip()
    return str(content).strip()


def make_request(url: str, headers: dict[str, str], body: dict[str, Any], timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url=url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {raw[:1200]}") from exc


def important_excerpt(text: str, max_chars: int) -> str:
    patterns = [
        r"一、基本情况",
        r"二、原因和主要问题",
        r"（一）直接原因",
        r"（二）管理原因",
        r"（三）主要问题",
        r"四、整改和防范措施",
        r"壹、調查發現",
        r"與可能肇因有關之調查發現",
        r"與風險有關之調查發現",
        r"貳、改善建議",
        r"What Happened",
        r"What We Found",
        r"What We Recommended",
        r"probable cause",
        r"contributing factors",
        r"safety recommendations",
    ]
    windows: list[tuple[int, int]] = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            start = max(0, match.start() - 400)
            end = min(len(text), match.end() + 2800)
            windows.append((start, end))

    if not windows:
        return text[:max_chars]

    windows.sort()
    merged: list[tuple[int, int]] = []
    current_start, current_end = windows[0]
    for start, end in windows[1:]:
        if start <= current_end + 200:
            current_end = max(current_end, end)
        else:
            merged.append((current_start, current_end))
            current_start, current_end = start, end
    merged.append((current_start, current_end))

    parts: list[str] = []
    total = 0
    for start, end in merged:
        part = text[start:end].strip()
        if not part:
            continue
        if total + len(part) > max_chars:
            part = part[: max_chars - total]
        parts.append(part)
        total += len(part)
        if total >= max_chars:
            break

    if not parts:
        return text[:max_chars]
    return "\n\n...\n\n".join(parts)


def build_user_prompt(source: dict[str, Any], excerpt: str) -> str:
    metadata = {
        "id": source.get("id", ""),
        "title": source.get("title", ""),
        "agency": source.get("agency", ""),
        "country": source.get("country", ""),
        "language": source.get("language", ""),
        "event_date": source.get("event_date", ""),
        "published_date": source.get("published_date", ""),
        "aircraft": source.get("aircraft", ""),
        "focus": source.get("focus", ""),
        "source_url": source.get("source_url", ""),
    }
    return (
        "Extract structured aviation fault-graph cards from the report excerpt below.\n\n"
        f"Metadata:\n{json.dumps(metadata, ensure_ascii=False, indent=2)}\n\n"
        "Report excerpt:\n"
        f"{excerpt}"
    )


def normalize_extraction(source: dict[str, Any], payload: dict[str, Any], model: str) -> dict[str, Any]:
    case = payload.get("case") or {}
    case.setdefault("title", source.get("title", ""))
    case.setdefault("agency", source.get("agency", ""))
    case.setdefault("language", source.get("language", ""))
    case.setdefault("event_date", source.get("event_date", ""))
    case.setdefault("publish_date", source.get("published_date", ""))
    case.setdefault("aircraft_model", source.get("aircraft", ""))
    case.setdefault("summary", source.get("focus", ""))
    problem_cards = payload.get("problem_cards") or []
    for index, card in enumerate(problem_cards, start=1):
        card.setdefault("card_id", f"pc{index}")
        for key in [
            "assets",
            "functions",
            "failure_modes",
            "effects",
            "causes",
            "controls",
            "recommendations",
            "observed_events",
            "findings",
            "evidence",
        ]:
            if not isinstance(card.get(key), list):
                card[key] = []
        if not isinstance(card.get("scenario"), dict):
            card["scenario"] = {}

    return {
        "source_id": source["id"],
        "source_url": source.get("source_url", ""),
        "model": model,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "case": case,
        "problem_cards": problem_cards,
    }


def main() -> int:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    gateway_config = load_json(args.gateway_config)
    sources: list[dict[str, Any]] = load_json(args.sources)
    selected_ids = {item.strip() for item in args.ids.split(",") if item.strip()}
    if selected_ids:
        sources = [item for item in sources if item["id"] in selected_ids]
    if args.limit:
        sources = sources[: args.limit]

    if not sources:
        print("No sources selected.", file=sys.stderr)
        return 2

    proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy_url:
        urllib.request.install_opener(
            urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
            )
        )

    headers = {
        "cf-aig-authorization": f"Bearer {gateway_config['cloudflare_gateway_token']}",
        "Authorization": f"Bearer {gateway_config['openrouter_api_key']}",
        "Content-Type": "application/json",
        "Accept": "*/*",
        "User-Agent": "nanobot-aviation-fmea-graph/0.1",
    }

    success_count = 0
    for source in sources:
        source_id = source["id"]
        out_path = args.out_dir / f"{source_id}.json"
        if out_path.exists() and not args.force:
            print(f"SKIP {source_id} (exists)")
            success_count += 1
            continue

        cleaned_path = args.cleaned_dir / f"{source_id}.md"
        if not cleaned_path.exists():
            print(f"MISS {source_id} cleaned markdown not found: {cleaned_path}", file=sys.stderr)
            continue

        text = cleaned_path.read_text(encoding="utf-8", errors="ignore")
        excerpt = important_excerpt(text, max_chars=args.max_snippet_chars)
        body = {
            "model": args.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(source, excerpt)},
            ],
        }

        started = time.perf_counter()
        try:
            payload = make_request(
                url=gateway_config["gateway_openrouter_url"],
                headers=headers,
                body=body,
                timeout=args.timeout,
            )
            raw_text = load_response_text(payload)
            repaired = repair_json(strip_markdown_wrapper(raw_text))
            parsed = json.loads(repaired)
            normalized = normalize_extraction(source, parsed, args.model)
            out_path.write_text(
                json.dumps(normalized, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            seconds = round(time.perf_counter() - started, 2)
            print(
                f"OK   {source_id:<32} cards={len(normalized['problem_cards']):<2} seconds={seconds}"
            )
            success_count += 1
        except Exception as exc:  # noqa: BLE001
            seconds = round(time.perf_counter() - started, 2)
            print(f"FAIL {source_id:<32} seconds={seconds} error={type(exc).__name__}: {exc}")

    print(f"\nDone: {success_count}/{len(sources)} extractions available.")
    return 0 if success_count else 1


if __name__ == "__main__":
    raise SystemExit(main())
