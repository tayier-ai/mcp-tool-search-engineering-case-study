# Matière Première & Synthèse — Projet #36 : `snorbik-tool-search-codemode-mcp`

> **Date :** `2026-11-30` — **Version :** `v1`  
> **Topic :** Pourquoi j'ai fabriqué une passerelle MCP Tool Search + 2-Level Skills over MCP + Sandboxed Code Mode, et comment la tester en open source.

---

## 1. Matière Première (Notes & Objectifs Utilisateur)

- Publier une explication claire et courte sur **pourquoi** ce projet (#36) a été créé et **laisser les développeurs le tester** facilement.
- Mettre en avant le **problème réel** : quand on connecte beaucoup de serveurs MCP (10, 20, 40+ serveurs, centaines d'outils), la fenêtre de contexte explose dès l'injection initiale (`tools/list` + micro-prompts dans chaque description d'outil).
- Mettre en avant la **solution open source** :
  - Passerelle MCP Tool Search (`tool_search_discover`, `tool_search_read_skill`, `tool_search_invoke`)
  - **2-Level Skills over MCP** : `skills/list` expose uniquement les skills globaux (`skill://<server>/global`), tandis que les `SKILL.md` par outil (`skill://<server>/tools/<tool>`) sont chargés à la demande.
  - **Sandboxed Code Mode** (`code_mode_execute`) : exécution Python vérifiée par AST pour enchaîner des boucles d'outils sans polluer le contexte.
  - **Builder natif `defer_loading`** (`BuildDeferredToolsPayloadUseCase`) pour les backends serveur Anthropic (`tool_search_tool_bm25_20251119` / `_regex_`) et OpenAI (`{"type": "tool_search"}`).
  - **CLI 1-commande** : `mcp-tool-search init --target . --client all` + Release `v1.2.0` avec `.whl` téléchargeable.

---

## 2. Synthèse Analytique (Audit du Code & du Repo Public)

- **Repo public :** `https://github.com/snorbik-ai/snorbik-tool-search-codemode-mcp`
- **Release vérifiée :** `v1.2.0` (`snorbik_tool_search_codemode_mcp-1.2.0-py3-none-any.whl`)
- **Licence & Stack :** MIT, Python >= 3.11, dépendance unique `pydantic>=2.6.0`.
- **Architecture Clean (7 Use Cases atomiques) :**
  - `DiscoverToolsUseCase`, `InspectWorkflowUseCase`, `InvokeMcpToolUseCase`, `ExecuteCodeModePipelineUseCase`, `ReadSkillResourceUseCase`, `BuildDeferredToolsPayloadUseCase`, `InitWorkspaceConfigUseCase`.
- **Tests vérifiés :** 19/19 tests passés dans le monorepo ; 11 passés / 4 skippés en mode standalone public.
- **Audit anti-fuite :** 0 référence interne (`batihome`, `axesteel`, clés API, chemins locaux) dans le repo public.
