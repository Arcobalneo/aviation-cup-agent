#!/usr/bin/env python3
"""轻量图谱查询脚本。"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_JSON = SKILL_ROOT / "assets" / "graph.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--graph-json", type=Path, default=DEFAULT_GRAPH_JSON)
    parser.add_argument("--top-nodes", type=int, default=10)
    parser.add_argument("--max-neighbors", type=int, default=18)
    return parser.parse_args()


def load_graph(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def tokenize(text: str) -> list[str]:
    lowered = text.lower().strip()
    pieces: list[str] = []
    pieces.extend(re.findall(r"[a-z0-9][a-z0-9_/-]{1,}", lowered))
    pieces.extend(part.strip() for part in re.findall(r"[\u4e00-\u9fff]{2,}", text))
    unique: list[str] = []
    seen = set()
    for piece in pieces:
        if not piece or piece in seen:
            continue
        seen.add(piece)
        unique.append(piece)
    return unique


def build_haystack(node: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in [
        "label",
        "description",
        "summary",
        "system_domain",
        "mode_class",
        "cause_type",
        "effect_level",
        "flight_phase",
        "scenario_description",
        "finding_class",
    ]:
        value = node.get(key)
        if value:
            parts.append(str(value))
    for key in ["source_cases", "evidence_quotes"]:
        value = node.get(key) or []
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
    return "\n".join(parts).lower()


def score_node(node: dict[str, Any], tokens: list[str]) -> int:
    haystack = build_haystack(node)
    label = str(node.get("label", "")).lower()
    score = 0
    for token in tokens:
        token_l = token.lower()
        if token_l in label:
            score += 10
        elif token_l in haystack:
            score += 4
    node_type = node.get("node_type", "")
    if node_type == "FailureMode":
        score += 2
    if node_type == "Cause":
        score += 1
    return score


def main() -> int:
    args = parse_args()
    graph = load_graph(args.graph_json)
    nodes = {node["id"]: node for node in graph["nodes"]}
    adjacency: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in graph["edges"]:
        adjacency[edge["source"]].append(edge)
        adjacency[edge["target"]].append(edge)

    tokens = tokenize(args.query)
    scored = []
    for node in graph["nodes"]:
        score = score_node(node, tokens)
        if score > 0:
            scored.append((score, node))
    scored.sort(key=lambda item: (-item[0], item[1]["node_type"], item[1]["label"]))
    top_nodes = [node for _, node in scored[: args.top_nodes]]
    selected_edges: list[dict[str, Any]] = []
    selected_nodes: dict[str, dict[str, Any]] = {node["id"]: node for node in top_nodes}
    for node in top_nodes:
        count = 0
        for edge in adjacency[node["id"]]:
            selected_edges.append(edge)
            other_id = edge["target"] if edge["source"] == node["id"] else edge["source"]
            if other_id in nodes:
                selected_nodes[other_id] = nodes[other_id]
            count += 1
            if count >= args.max_neighbors:
                break

    cases: dict[str, dict[str, Any]] = {}
    for node in selected_nodes.values():
        for case_id in node.get("source_cases") or []:
            cases[case_id] = {"source_id": case_id}

    result = {
        "query": args.query,
        "tokens": tokens,
        "matched_nodes": [
            {
                "id": node["id"],
                "node_type": node["node_type"],
                "label": node["label"],
                "source_cases": node.get("source_cases", []),
                "description": node.get("description", ""),
            }
            for node in top_nodes
        ],
        "subgraph_nodes": list(selected_nodes.values()),
        "subgraph_edges": selected_edges,
        "case_ids": sorted(cases),
        "summary": {
            "matched_node_count": len(top_nodes),
            "subgraph_node_count": len(selected_nodes),
            "subgraph_edge_count": len(selected_edges),
        },
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
