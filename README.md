# BuildSleuth

BuildSleuth is a small command-line tool for turning noisy CI output into grouped, readable failure reports. It accepts plain-text build logs and JUnit XML reports, classifies common failure types, groups repeated messages with stable fingerprints, and includes nearby context for investigation.

This is an early project under active development. The first version supports common test, dependency, network, lint, and build errors. Its rules are deliberately explainable; it does not claim to diagnose every failure or change a repository automatically.

## Install

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -e .
```

## Use

```powershell
buildsleuth .\artifacts\unit-tests.log .\artifacts\junit.xml
buildsleuth --format json .\artifacts\junit.xml
buildsleuth --format sarif .\artifacts\junit.xml
Get-Content .\artifacts\unit-tests.log | buildsleuth -
```

The Markdown report groups similar failures and links each finding to its source file and line when available. JSON output contains the same groups for scripts and other tools. SARIF 2.1 output is available for code-scanning consumers. A single `-` input reads from standard input. Use `--fail-on-empty` when a pipeline should fail if the analyzer recognizes no failures.

Run local checks with `python -m unittest discover -s tests -v`. CI checks Python 3.11 through 3.13 and builds a wheel.

## Current scope

- Plain-text logs and JUnit XML reports
- Explainable rules for common CI failure categories
- Context snippets, grouping, and repeatable fingerprints
- Markdown, JSON, and SARIF 2.1 output

Try the included examples with `buildsleuth examples/pytest.log` or `buildsleuth examples/junit.xml`.

## Roadmap

- Add parsers for specific runner formats and improve grouping across different wording
- Improve SARIF path mapping and add GitHub Actions annotations
- Add configuration for project-specific rules and severity
- Add a terminal-friendly summary and run-to-run comparison
- Add runner-specific fixture coverage and release packaging

## Project status

BuildSleuth was started with AI coding assistance. The maintainer should review and understand every change, make the project’s design decisions, and document their own contribution accurately before presenting it as their work.

## License

No license has been selected yet. Ask the maintainer before redistributing or reusing this code.

