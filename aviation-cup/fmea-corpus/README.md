# Aviation FMEA Corpus

This corpus stores official public aviation investigation materials used to bootstrap the `aviation-fmea-graph` skill.

## Layout

- `raw/`: Downloaded original HTML and PDF source files
- `cleaned/`: Normalized Markdown converted from the official sources
- `metadata/sources.json`: Source manifest
- `metadata/report-index.md`: Human-readable corpus index
- `tools/fetch_and_clean_reports.py`: Reproducible fetch-and-clean pipeline

## Current Coverage

- `11` Chinese official public reports/pages from `CAAC` and `TTSB`
- `11` English official public reports/pages from `NTSB` and `BEA`

## Intended Use

This corpus is the starting dataset for:

- failure mode extraction
- causal chain extraction
- FMEA table synthesis
- graph-based aviation fault diagnosis and explanation
