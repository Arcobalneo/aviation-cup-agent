#!/usr/bin/env python3
"""Render a lightweight aviation FMEA graph from extracted problem cards."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from html import escape
from pathlib import Path
from typing import Any

from pyvis.network import Network

REPO_ROOT = Path("/Users/gyzou/WorkSpace/nanobot")
AVIATION_ROOT = REPO_ROOT / "aviation-cup"
GRAPH_ROOT = AVIATION_ROOT / "fmea-graph"

NODE_STYLES = {
    "Case": {"color": "#0f4c81", "size": 36, "shape": "box"},
    "ProblemCard": {"color": "#f08c00", "size": 24, "shape": "diamond"},
    "Scenario": {"color": "#7f8c8d", "size": 20, "shape": "ellipse"},
    "Asset": {"color": "#4c6ef5", "size": 18, "shape": "dot"},
    "Function": {"color": "#15aabf", "size": 18, "shape": "dot"},
    "FailureMode": {"color": "#e03131", "size": 22, "shape": "dot"},
    "Effect": {"color": "#d6336c", "size": 18, "shape": "dot"},
    "Cause": {"color": "#2b8a3e", "size": 18, "shape": "dot"},
    "Control": {"color": "#5f3dc4", "size": 18, "shape": "dot"},
    "Recommendation": {"color": "#7950f2", "size": 18, "shape": "box"},
    "ObservedEvent": {"color": "#fd7e14", "size": 16, "shape": "dot"},
    "Finding": {"color": "#1098ad", "size": 16, "shape": "box"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--extractions-dir",
        type=Path,
        default=GRAPH_ROOT / "data" / "extractions",
    )
    parser.add_argument(
        "--graph-json",
        type=Path,
        default=GRAPH_ROOT / "data" / "graph" / "graph.json",
    )
    parser.add_argument(
        "--graph-html",
        type=Path,
        default=GRAPH_ROOT / "data" / "graph" / "graph.html",
    )
    return parser.parse_args()


def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return value or "unknown"


def tooltip_from_attrs(title: str, attrs: dict[str, Any]) -> str:
    lines = [f"<b>{escape(title)}</b>"]
    for key in [
        "node_type",
        "description",
        "summary",
        "system_domain",
        "mode_class",
        "cause_type",
        "effect_level",
        "flight_phase",
        "scenario_description",
        "finding_class",
        "target_org",
        "source_cases",
        "evidence_quotes",
    ]:
        value = attrs.get(key)
        if not value:
            continue
        if isinstance(value, list):
            value = "<br>".join(escape(str(item)) for item in value[:8])
        else:
            value = escape(str(value))
        lines.append(f"<b>{escape(key)}</b>: {value}")
    return "<br>".join(lines)


def append_unique_list(node: dict[str, Any], key: str, values: list[str]) -> None:
    items = node.setdefault(key, [])
    seen = set(items)
    for value in values:
        if value and value not in seen:
            items.append(value)
            seen.add(value)


def build_graph(extractions: list[dict[str, Any]]) -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str], dict[str, Any]] = {}
    counters = Counter()

    def add_node(
        node_id: str,
        node_type: str,
        label: str,
        **attrs: Any,
    ) -> str:
        counters[node_type] += 1
        node = nodes.get(node_id)
        if node is None:
            node = {
                "id": node_id,
                "node_type": node_type,
                "label": label[:80],
            }
            node.update(attrs)
            nodes[node_id] = node
        else:
            for key, value in attrs.items():
                if not value:
                    continue
                if key in {"source_cases", "evidence_quotes"}:
                    append_unique_list(node, key, value)
                elif not node.get(key):
                    node[key] = value
        return node_id

    def add_edge(source: str, target: str, relation: str, **attrs: Any) -> None:
        key = (source, target, relation)
        edge = edges.get(key)
        if edge is None:
            edge = {"source": source, "target": target, "relation": relation}
            edge.update(attrs)
            edges[key] = edge
        else:
            evidence_quotes = attrs.get("evidence_quotes") or []
            append_unique_list(edge, "evidence_quotes", evidence_quotes)
            source_cases = attrs.get("source_cases") or []
            append_unique_list(edge, "source_cases", source_cases)

    def global_node_id(node_type: str, name: str) -> str:
        return f"{node_type.lower()}::{slugify(name)}"

    for extraction in extractions:
        source_id = extraction["source_id"]
        case = extraction.get("case") or {}
        case_id = add_node(
            f"case::{source_id}",
            "Case",
            case.get("title", source_id),
            summary=case.get("summary", ""),
            flight_phase=case.get("flight_phase", ""),
            source_cases=[source_id],
        )

        for card in extraction.get("problem_cards", []):
            card_key = card.get("card_id", "pc")
            problem_id = add_node(
                f"problem::{source_id}::{card_key}",
                "ProblemCard",
                card.get("problem_statement", card_key),
                system_domain=card.get("system_domain", ""),
                flight_phase=card.get("flight_phase", ""),
                scenario_description=(card.get("scenario") or {}).get("description", ""),
                source_cases=[source_id],
                evidence_quotes=[item.get("quote", "") for item in card.get("evidence", [])[:3]],
            )
            add_edge(case_id, problem_id, "CONTAINS_PROBLEM", source_cases=[source_id])

            scenario = card.get("scenario") or {}
            if any(str(v).strip() for v in scenario.values()):
                scenario_label = scenario.get("description") or scenario.get("flight_phase") or "scenario"
                scenario_id = add_node(
                    f"scenario::{source_id}::{card_key}",
                    "Scenario",
                    scenario_label,
                    flight_phase=scenario.get("flight_phase", ""),
                    description=" | ".join(
                        filter(
                            None,
                            [
                                scenario.get("weather", ""),
                                scenario.get("mission_type", ""),
                                scenario.get("airport_env", ""),
                                scenario.get("description", ""),
                            ],
                        )
                    ),
                    source_cases=[source_id],
                )
                add_edge(problem_id, scenario_id, "HAS_SCENARIO", source_cases=[source_id])

            for asset in card.get("assets", []):
                label = asset.get("name", "").strip()
                if not label:
                    continue
                asset_id = add_node(
                    global_node_id("Asset", label),
                    "Asset",
                    label,
                    system_domain=asset.get("system_domain", ""),
                    description=asset.get("description", ""),
                    source_cases=[source_id],
                )
                add_edge(problem_id, asset_id, "HAS_ASSET", source_cases=[source_id])

            function_ids: list[str] = []
            for function in card.get("functions", []):
                label = function.get("name", "").strip()
                if not label:
                    continue
                function_id = add_node(
                    global_node_id("Function", label),
                    "Function",
                    label,
                    system_domain=function.get("system_domain", ""),
                    description=function.get("description", ""),
                    source_cases=[source_id],
                )
                function_ids.append(function_id)
                add_edge(problem_id, function_id, "HAS_FUNCTION", source_cases=[source_id])

            failure_mode_ids: list[str] = []
            for failure_mode in card.get("failure_modes", []):
                label = failure_mode.get("name", "").strip()
                if not label:
                    continue
                failure_mode_id = add_node(
                    global_node_id("FailureMode", label),
                    "FailureMode",
                    label,
                    system_domain=failure_mode.get("system_domain", ""),
                    mode_class=failure_mode.get("mode_class", ""),
                    description=failure_mode.get("description", ""),
                    source_cases=[source_id],
                    evidence_quotes=[item.get("quote", "") for item in card.get("evidence", [])[:2]],
                )
                failure_mode_ids.append(failure_mode_id)
                add_edge(problem_id, failure_mode_id, "HAS_FAILURE_MODE", source_cases=[source_id])
                for function_id in function_ids:
                    add_edge(
                        failure_mode_id,
                        function_id,
                        "AFFECTS_FUNCTION",
                        source_cases=[source_id],
                    )

            cause_ids: list[str] = []
            for cause in card.get("causes", []):
                label = cause.get("name", "").strip()
                if not label:
                    continue
                cause_id = add_node(
                    global_node_id("Cause", label),
                    "Cause",
                    label,
                    cause_type=cause.get("cause_type", ""),
                    description=cause.get("description", ""),
                    source_cases=[source_id],
                    evidence_quotes=[item.get("quote", "") for item in card.get("evidence", [])[:2]],
                )
                cause_ids.append(cause_id)
                add_edge(problem_id, cause_id, "HAS_CAUSE", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        failure_mode_id,
                        cause_id,
                        "CAUSED_BY",
                        source_cases=[source_id],
                    )

            effect_ids: list[str] = []
            for effect in card.get("effects", []):
                label = effect.get("name", "").strip()
                if not label:
                    continue
                effect_id = add_node(
                    global_node_id("Effect", label),
                    "Effect",
                    label,
                    effect_level=effect.get("effect_level", ""),
                    description=effect.get("description", ""),
                    source_cases=[source_id],
                )
                effect_ids.append(effect_id)
                add_edge(problem_id, effect_id, "HAS_EFFECT", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        failure_mode_id,
                        effect_id,
                        "LEADS_TO_EFFECT",
                        source_cases=[source_id],
                    )

            control_ids: list[str] = []
            for control in card.get("controls", []):
                label = control.get("name", "").strip()
                if not label:
                    continue
                control_id = add_node(
                    global_node_id("Control", label),
                    "Control",
                    label,
                    description=control.get("description", ""),
                    source_cases=[source_id],
                )
                control_ids.append(control_id)
                add_edge(problem_id, control_id, "HAS_CONTROL", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        failure_mode_id,
                        control_id,
                        "MITIGATED_BY",
                        source_cases=[source_id],
                    )

            recommendation_ids: list[str] = []
            for index, recommendation in enumerate(card.get("recommendations", []), start=1):
                label = recommendation.get("text", "").strip()
                if not label:
                    continue
                recommendation_id = add_node(
                    f"recommendation::{source_id}::{card_key}::{index}",
                    "Recommendation",
                    label[:80],
                    target_org=recommendation.get("target_org", ""),
                    description=label,
                    source_cases=[source_id],
                )
                recommendation_ids.append(recommendation_id)
                add_edge(problem_id, recommendation_id, "HAS_RECOMMENDATION", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        failure_mode_id,
                        recommendation_id,
                        "ADDRESSED_BY",
                        source_cases=[source_id],
                    )
                for cause_id in cause_ids:
                    add_edge(
                        cause_id,
                        recommendation_id,
                        "ADDRESSED_BY",
                        source_cases=[source_id],
                    )

            event_ids: list[str] = []
            for index, event in enumerate(card.get("observed_events", []), start=1):
                label = event.get("name", "").strip()
                if not label:
                    continue
                event_id = add_node(
                    f"event::{source_id}::{card_key}::{index}",
                    "ObservedEvent",
                    label,
                    description=event.get("description", ""),
                    source_cases=[source_id],
                )
                event_ids.append(event_id)
                add_edge(problem_id, event_id, "HAS_EVENT", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        event_id,
                        failure_mode_id,
                        "INDICATES",
                        source_cases=[source_id],
                    )

            for left, right in zip(event_ids, event_ids[1:]):
                add_edge(left, right, "TRIGGERS", source_cases=[source_id])

            for index, finding in enumerate(card.get("findings", []), start=1):
                text = finding.get("text", "").strip()
                if not text:
                    continue
                finding_id = add_node(
                    f"finding::{source_id}::{card_key}::{index}",
                    "Finding",
                    text[:80],
                    finding_class=finding.get("finding_class", ""),
                    description=text,
                    source_cases=[source_id],
                )
                add_edge(problem_id, finding_id, "HAS_FINDING", source_cases=[source_id])
                for failure_mode_id in failure_mode_ids:
                    add_edge(
                        finding_id,
                        failure_mode_id,
                        "ABOUT",
                        source_cases=[source_id],
                    )
                for recommendation_id in recommendation_ids:
                    add_edge(
                        finding_id,
                        recommendation_id,
                        "ADDRESSED_BY",
                        source_cases=[source_id],
                    )

    graph = {
        "summary": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "node_type_counts": Counter(node["node_type"] for node in nodes.values()),
        },
        "nodes": list(nodes.values()),
        "edges": list(edges.values()),
    }
    graph["summary"]["node_type_counts"] = dict(graph["summary"]["node_type_counts"])
    return graph


def render_html(graph: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    network = Network(
        height="920px",
        width="100%",
        directed=True,
        bgcolor="#fbfbfd",
        font_color="#222",
        cdn_resources="remote",
    )
    network.set_options(
        """
        const options = {
          "physics": {
            "stabilization": { "iterations": 250 },
            "barnesHut": { "gravitationalConstant": -9000, "springLength": 140, "springConstant": 0.03 }
          },
          "interaction": { "hover": true, "multiselect": true, "navigationButtons": true },
          "edges": {
            "arrows": { "to": { "enabled": true, "scaleFactor": 0.5 } },
            "smooth": { "type": "dynamic" },
            "color": { "inherit": false, "color": "#999999", "highlight": "#222222" }
          },
          "nodes": {
            "font": { "size": 16, "face": "Helvetica" },
            "borderWidth": 1
          }
        }
        """
    )

    for node in graph["nodes"]:
        style = NODE_STYLES.get(node["node_type"], {"color": "#666", "size": 18, "shape": "dot"})
        network.add_node(
            node["id"],
            label=node["label"],
            color=style["color"],
            size=style["size"],
            shape=style["shape"],
            title=tooltip_from_attrs(node["label"], node),
        )

    for edge in graph["edges"]:
        network.add_edge(
            edge["source"],
            edge["target"],
            label=edge["relation"],
            title=escape(edge["relation"]),
            color="#b0b0b0",
        )

    network.write_html(str(output_path), notebook=False)
    html = output_path.read_text(encoding="utf-8")
    html = html.replace('            <script src="lib/bindings/utils.js"></script>\n', "")
    output_path.write_text(html, encoding="utf-8")


def main() -> int:
    args = parse_args()
    extraction_paths = sorted(args.extractions_dir.glob("*.json"))
    if not extraction_paths:
        print(f"No extraction files found in {args.extractions_dir}")
        return 2

    extractions = [json.loads(path.read_text(encoding="utf-8")) for path in extraction_paths]
    graph = build_graph(extractions)

    args.graph_json.parent.mkdir(parents=True, exist_ok=True)
    args.graph_json.write_text(
        json.dumps(graph, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    render_html(graph, args.graph_html)

    summary = graph["summary"]
    print(
        f"Graph built: nodes={summary['node_count']} edges={summary['edge_count']} "
        f"types={summary['node_type_counts']}"
    )
    print(f"JSON: {args.graph_json}")
    print(f"HTML: {args.graph_html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
