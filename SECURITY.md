# Security Policy

## Scope

This repository (`tayier-ai/mcp-tool-search-engineering-case-study`) hosts the **editorial case study, technical reports, benchmark datasets, diagrams, and reproduction scripts** accompanying [`tayier-ai/tool-search-codemode-mcp`](https://github.com/tayier-ai/tool-search-codemode-mcp).

## Reporting Issues or Data Concerns

- **Software vulnerabilities** in the gateway runtime should be reported privately on [`tayier-ai/tool-search-codemode-mcp`](https://github.com/tayier-ai/tool-search-codemode-mcp/security/advisories) or via [tayier-ia.fr](https://www.tayier-ia.fr).
- **Dataset or redaction concerns** (accidental internal identifiers, broken attribution, or metric discrepancies) can be reported privately to the maintainer before opening a public thread.

## Benchmark Harness Hygiene

- Scripts in `benchmarks/harness/` expect API credentials (`OPENROUTER_API_KEY`) strictly from environment variables or a local untracked `.env` file. Never commit API keys, local user paths, or proprietary server dumps.
