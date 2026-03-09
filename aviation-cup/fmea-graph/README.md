# Aviation FMEA Graph

This directory contains the first lightweight implementation of the
`aviation-fmea-graph` pipeline:

- extract structured fault-graph cards from cleaned public reports via `gpt-5.2`
- store the result as JSON files
- build a lightweight in-memory graph
- render an interactive HTML visualization

## Layout

- `tools/extract_graph_from_reports.py`: LLM-based extraction script
- `tools/render_graph.py`: merge extracted cards and render the graph
- `data/extractions/`: one JSON extraction per report
- `data/graph/graph.json`: merged graph data
- `data/graph/graph.html`: interactive visualization

## Design choices

- No heavy graph database is used.
- Storage format is plain JSON so NanoBot skills can later load it directly.
- Visualization uses `pyvis`.
- The LLM route follows the Cloudflare AI Gateway + OpenRouter pattern from
  `/Users/gyzou/WorkSpace/jiaojie-doc/cf_gateway_model_check.py`.
- Extraction is pinned to `openai/gpt-5.2`.

## Typical commands

Extract a first batch of reports:

```bash
uv run python aviation-cup/fmea-graph/tools/extract_graph_from_reports.py \
  --limit 8
```

Render the merged graph:

```bash
uv run python aviation-cup/fmea-graph/tools/render_graph.py
```

Rebuild everything from a selected subset:

```bash
uv run python aviation-cup/fmea-graph/tools/extract_graph_from_reports.py \
  --ids caac_hainan_apac_b10lz_2026,caac_yaxin_helicopter_2025,ttsb_b86002_2026,ntsb_dhc3_trim_lock_ring_2022,ntsb_as350_hydraulic_check_2015,ntsb_usair1549_2009,ntsb_southwest1380_2018,bea_af447_final_2012 \
  --force

uv run python aviation-cup/fmea-graph/tools/render_graph.py
```
