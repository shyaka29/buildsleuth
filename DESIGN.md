# Design notes

## Goals

- Make common CI failures easier to scan without hiding the original log context.
- Produce stable group identifiers so later versions can compare separate runs.
- Keep classification rules deterministic and explainable.
- Accept standard JUnit XML alongside plain text so teams can start without changing their CI setup.

## Current flow

1. The CLI reads each input as a text log or JUnit XML based on its extension.
2. Parsers convert likely failures into a small `Failure` record.
3. The analyzer classifies each summary with ordered, readable rules.
4. Fingerprints normalize numbers and whitespace, then group similar messages across input files.
5. The renderer emits Markdown for people or JSON for scripts.

## Trade-offs

- Heuristics keep the initial install dependency-free, but can miss unusual runner output or match incidental error text. Future parser modules should use explicit runner formats and preserve a generic fallback.
- Fingerprints use the category and normalized summary, not file paths, so the same failure can group across runs. This can group distinct failures with identical wording; configuration and richer test identifiers are planned.
- The tool reports evidence and likely causes. It does not edit source code, retry jobs, or claim a root cause from incomplete logs.

