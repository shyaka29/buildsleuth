# Contributing

BuildSleuth is early-stage software. Contributions should keep the report traceable to the original input and make uncertain classifications obvious.

## Development setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -e .
```

## Change guidelines

- Keep parsers independent from output formatting.
- Preserve source locations and enough context to investigate a finding.
- Prefer a focused parser or rule over a broad pattern that labels unrelated output.
- Update the README and design notes when input formats or behavior change.
- Include a small, sanitized example when adding support for a new log format.

## Roadmap contributions

The first planned areas are runner-specific parsing, project-configurable rules, SARIF output, and comparison between runs. Open an issue with a sample (remove secrets and private URLs) before making a parser depend on a new external service.

