# Rapport 09 — Flotte Réelle (`44` Serveurs, `411` Outils, `stdio` JSON-RPC 2.0 Direct)

- **Date :** `2026-12-04`
- **Cible :** Passerelle MCP `#36` (`v1.3.0`) indexant l'ensemble réel du workspace (`44` serveurs, `411` outils) et invoquant réellement `10-code-splitter-auditor.code_splitter_ping` en `stdio` JSON-RPC 2.0 (**zéro stub, zéro mock**).
- **Données brutes :** [real_411_fleet_benchmark_2026-12-04.json](../benchmarks/raw-data/real_411_fleet_benchmark_2026-12-04.json)
- **Tâche :** `"Check the health status of the code splitter auditor MCP server and tell me its exact status and architecture."` → réponse réelle du serveur : `{"status": "HEALTHY", "version": "1.0.0", "server": "10-code-splitter-auditor", "architecture": "TRI_CANAL_CLEAN_SOA"}`.

---

## 1. Poids Réel du Catalogue & Mesures Comparatives (`A_classic_411` vs `C_gateway_6`)

- **Poids JSON brut des schémas :** `A_classic_411 = 174 981` octets vs `C_gateway_6 = 3 092` octets (**`-98,2 %`** d'octets de schémas).

| Modèle (`OpenRouter`, `T=0.0`) | Config A (`411` schémas directs, 1 run) | Config C (Gateway `#36` + vrai `stdio`, 3 runs) | Gain Réel (`A → C`) |
| :--- | :--- | :--- | :--- |
| **`openai/gpt-5.4-nano`** | **PASS** (`2` inj) · Inj-1: `33 181` · Total: **`66 435`** tok · `2 702 ms` | **3/3 PASS** (`4` inj) · Inj-1: `1 072` · Total moy.: **`6 513,0`** tok · `3 070,3 ms` | **-96,8 % Inj-1** · **-90,2 % total tokens** |
| **`anthropic/claude-haiku-5.5`** | **PASS** (`2` inj) · Inj-1: `76 575` · Total: **`153 250`** tok · `3 174 ms` | **3/3 PASS** (`4` inj) · Inj-1: `2 386` · Total moy.: **`12 587,7`** tok · `4 443,0 ms` | **-96,9 % Inj-1** · **-91,8 % total tokens** |
| **`google/gemini-3.8-flash`** | **ÉCHEC `HTTP 400 INVALID_ARGUMENT`** (noms d'outils commençant par un chiffre rejetés par Google AI Studio) | **3/3 PASS** (`5` inj) · Inj-1: `1 271` · Total moy.: **`10 017,3`** tok · `15 688,3 ms` | **Gateway contourne le blocage API Gemini (`0/1 → 3/3`)** |

---

## 2. Ce que ce test réel à 411 outils démontre

1. **Passage de l'hypothèse à la preuve mesurée :** à `25` outils, le Gateway `#36` consommait plus de tokens cumulés que `A` sur OpenAI/Anthropic/Google. À **`411` outils réels**, le Gateway réduit les **tokens cumulés totaux de `-90,2 %` sur OpenAI et `-91,8 %` sur Anthropic** (`153 250` → `12 588` tokens pour un seul ping !), tout en restant à `~3,1 s` – `4,4 s` sur GPT-5.4-nano / Haiku 5.5.
2. **Résilience de schéma sur Google Gemini (`HTTP 400` → `3/3 PASS`) :** sur une flotte réelle hétérogène, des noms d'outils préfixés par des chiffres font rejeter toute la requête en `HTTP 400` par Google AI Studio (`Invalid function name`). En n'exposant que `6` méta-outils normalisés (`tool_search_*`), la passerelle isole le LLM des irrégularités du parc sous-jacent et exécute quand même le serveur `10-code-splitter-auditor` en `stdio`.
3. **Vérification de `read_skill` sur le terrain :** lors du tout premier essai avant correction du script de banc d'essai, `discover` sur le vrai parc a renvoyé `skill://10_code_splitter_auditor/tools/code_splitter_ping` ; les trois modèles ont spontanément appelé `tool_search_read_skill` avant `tool_search_invoke`, confirmant que le mécanisme s'active naturellement sur la vraie flotte.
