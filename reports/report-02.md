# Sources Externes & Validation Technique — Article 25 (`#36`)

> **Date :** `2026-11-30` — **Version :** `v1`

## 1. Context Bloat & `defer_loading` (Anthropic & Écosystème MCP)

- **Problème documenté :** Connecter de nombreux serveurs MCP (100–200+ outils) précharge tous les schémas JSON et descriptions dès le premier tour, consommant facilement **20 000 à 60 000+ tokens** (jusqu'à 77k–134k tokens sur de gros parcs), augmentant la latence, le coût et dégradant la précision de sélection d'outils.
- **Mécanisme `defer_loading` / Tool Search :**
  - Anthropic a introduit le Tool Search Tool (`tool_search_tool_bm25_20251119` et `tool_search_tool_regex_20251119`) avec `defer_loading: true` (et `ENABLE_TOOL_SEARCH` dans Claude Code).
  - OpenAI Responses API propose également `{"type": "tool_search"}` avec chargement différé.
  - **Impact mesuré (benchmarks Anthropic) :** réduction de **85 % à 96 %** des tokens d'outils initiaux (retour à ~5k–8k tokens) et hausse significative de la précision de sélection d'outils (ex. *Claude Opus 4* : 49 % -> 74 %, *Opus 4.5* : 79,5 % -> 88,1 %).

## 2. Points de Vigilance Factuels

- Ne citer dans les publications que les chiffres vérifiés :
  - Benchmarks publics Anthropic (85 %–96 % de réduction d'overhead, 49 % -> 74 % / 79,5 % -> 88,1 % de précision).
  - Caractéristiques exactes du repo `snorbik-ai/snorbik-tool-search-codemode-mcp` v1.2.0 (`MIT`, Python `>=3.11`, `pydantic>=2.6.0`, 7 Use Cases, 19 tests passés en local / 11 standalone).
  - Ne pas exposer de noms de serveurs internes privés.
