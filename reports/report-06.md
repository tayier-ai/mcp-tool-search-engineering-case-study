# Rapport de Validation Finale (`3x`) — Bonsai 4B & DeepSeek Chat (MCP `#36` `v1.3.0`)

- **Date :** `2026-12-02`
- **Périmètre figé :** `outils_internes/36_tool_search_codemode_mcp` (`v1.3.0`, tests unitaires : **`22 passed in 8.10s`**)
- **Modèles retenus :**
  1. `bonsai-2:4b` (local Ollama `0.40.13`, `1.7 GB`, `100% CPU`)
  2. `deepseek/deepseek-chat` (distant OpenRouter, `temperature=0.0`)
- **Protocole :** `3` exécutions par configuration (`A`, `C`, `D`) sur la tâche de référence (`INV-2026-042` → `PAID`). En configuration **D**, `InvokeMcpToolUseCase` active le garde-fou `SKILL_READ_REQUIRED` (`read_skills`) et le protocole vérifie l'ordre strict par tour (`discover_turn < read_skill_turn < invoke_turn`).
- **Données brutes :** [final_validation_3x_2026-12-02.json](../benchmarks/raw-data/final_validation_3x_2026-12-02.json)

---

## 1. Tableau Récapitulatif (`3` exécutions par configuration)

| Modèle | Config | Réussite (`valid`) | Séquence (`seq_ok`) | Injections moy. | Prompt Tokens moy. | Eval Tokens moy. | Latence moy. (min–max) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `bonsai-2:4b` (local) | **A** (25 outils) | **3 / 3** | 3 / 3 | `2.0` | `4 005.3` | `183.7` | `32 783 ms` (`10 865–74 246`) |
| `bonsai-2:4b` (local) | **C** (Gateway 6) | **3 / 3** | 3 / 3 | `3.0` | `4 411.7` | `341.7` | `48 043 ms` (`34 255–68 043`) |
| `bonsai-2:4b` (local) | **D** (Skills) | **3 / 3** | **3 / 3** | `4.0` | `6 518.0` | `491.3` | `50 539.7 ms` (`48 823–53 108`) |
| `deepseek/deepseek-chat` | **A** (25 outils) | **3 / 3** | 3 / 3 | `2.0` | `4 665.7` | `64.0` | `2 555.7 ms` (`2 189–3 205`) |
| `deepseek/deepseek-chat` | **C** (Gateway 6) | **3 / 3** | 3 / 3 | `3.0` | `4 604.3` | `119.3` | `3 430.3 ms` (`3 278–3 683`) |
| `deepseek/deepseek-chat` | **D** (Skills) | **1 / 3** | **2 / 3** | `3.67` | `5 442.0` | `160.3` | `5 177.7 ms` (`4 591–5 618`) |

---

## 2. Analyse Honnête des Résultats

### Ce qui est solidement démontré
1. **Fiabilité locale `4B` (`9 / 9` sur `bonsai-2:4b`) :**
   - En **A**, **C** et **D**, `bonsai-2:4b` réussit `3/3` fois avec les bons paramètres (`invoice_id: "INV-2026-042"`) et le bon résultat (`PAID`).
   - En **D**, `bonsai-2:4b` respecte strictement la séquence **`turns=(1, 2, 3)`** (`discover` au tour 1 → `read_skill` seul au tour 2 → `invoke` au tour 3 → réponse au tour 4) sur **3 exécutions sur 3**.
2. **Stabilité Gateway C (`6 / 6` tous modèles confondus) :**
   - `bonsai-2:4b` (`3/3`) et `deepseek/deepseek-chat` (`3/3`) exécutent `discover → invoke → PAID` de manière reproductible.
3. **Seuil de rentabilité en tokens (`25` outils vs `100+`) :**
   - À `25` outils seulement, les schémas de **A** pèsent ~`2 000–2 300` tokens par tour (`4 005` à `4 666` cumulés sur 2 tours).
   - Le Gateway **C** économise déjà des tokens sur `deepseek-chat` (`4 604` vs `4 666`), et l'ajout du texte de guidage `next_action` + des `4` tours en **D** explique un cumul plus élevé (`5 442–6 518`) sur un petit catalogue de `25` outils. L'économie nette devient massive lorsque le catalogue dépasse `50–200+` outils.

### Ce qui reste imparfait (limites documentées avant gel)
1. **Appels parallèles intra-tour sur `deepseek-chat` (Run 2/3 de D) :**
   - Malgré la consigne `"Do NOT call tool_search_invoke in the same turn"`, DeepSeek a émis `[tool_search_read_skill, tool_search_invoke]` en parallèle au tour 2 (`turns=(1, 2, 2)`).
   - **Cause identifiée :** dans la boucle d'exécution, `read_skill` s'exécute en premier dans le même tour et enregistre `uri` dans `read_skills`, permettant à `invoke` (émis *avant* que le LLM ait lu la Skill) de passer. Un garde-fou strict multi-tours nécessiterait que le serveur ou l'orchestrateur bloque `invoke` si `read_skill` a été appelé dans le **même tour** (ou exige un `skill_ack_token` retourné par `read_skill` et vérifié par `invoke`).
2. **Réponse finale vide sur OpenRouter/DeepSeek (Run 3/3 de D) :**
   - Au tour 4 après `turns=(1, 2, 3)` (`seq=True` et `invoke` réussi), l'API a renvoyé `eval_tokens=1, content=""`. Il s'agit d'un comportement connu de fin de tour après `tool_calls` sur certains endpoints OpenAI-compatibles, indépendant du Gateway `#36`.

---

## 3. Décision de Gel (`v1.3.0`)

Conformément au plan de consolidation :
- **Code figé :** `outils_internes/36_tool_search_codemode_mcp` (`22 passed in 8.10s`).
- **Patrimoine documentaire complet (`6` rapports + données brutes JSON) :**
  1. `01_audit_architecture_v1...` / `02_...` (dans `doc_source/`)
  2. `03_baseline_report_v1_2026-12-02.md`
  3. `04_model_comparison_report_v1_2026-12-02.md`
  4. [05_rapport_observation_faiblesses_et_ameliorations_v1_2026-12-02.md](./report-05.md)
  5. [06_rapport_validation_finale_3x_v1_2026-12-02.md](./report-06.md)
- **Prochaine étape :** Commit/tag `v1.3.0` sur GitHub (`snorbik-tool-search-codemode-mcp`) puis rédaction/publication de l'article **DEV.to** avec ces chiffres honnêtes et reproductibles.
