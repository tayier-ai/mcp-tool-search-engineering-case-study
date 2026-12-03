# Rapport Comparatif Multi-Modèles V1 (`qwen2.5:1.5b` vs `bonsai-2:4b` vs `deepseek/deepseek-chat`)

> **Date :** `2026-12-02` — **Version :** `V1`  
> **Données brutes :** `baseline_v1_raw_results_2026-12-02.json`, `baseline_v1_bonsai4b_2026-12-02.json`, `baseline_v1_bonsai4b_testD_2026-12-02.json`, `baseline_v1_deepseek_2026-12-02.json`

---

## 1. Tableau Comparatif Global (Même catalogue 25 outils, même tâche `INV-2026-042`)

| Modèle | Mode | Tours | Prompt Tokens Cumulés | Eval Tokens | Latence Totale | Statut |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `qwen2.5:1.5b` (Local) | **A** (25 outils) | `2` | `3 365` | `52` | `15 580 ms` | **VALIDÉ ✅** |
| `qwen2.5:1.5b` (Local) | **C** (Gateway `6`) | `2` | `1 651` | `104` | `10 190 ms` | **ÉCHEC ❌** (court-circuite `discover` + hallucine `invoice_status`) |
| `bonsai-2:4b` (Local) | **A** (25 outils) | `2` | `4 854` | `230` | `96 221 ms` | **VALIDÉ ✅** |
| `bonsai-2:4b` (Local) | **C** (Gateway `6`) | `3` | **`3 433` (`-29,3 %`)** | `288` | **`63 108 ms` (`-34,4 %`)** | **VALIDÉ ✅** |
| `bonsai-2:4b` (Local) | **D** (Gateway + Skill) | `4` | `4 908` (`+1,1 %`) | `355` | **`54 055 ms` (`-43,8 %`)** | **VALIDÉ ✅** (`discover` ➔ `read_skill` ➔ `invoke`) |
| `deepseek-chat` (OpenRouter) | **A** (25 outils) | `2` | `5 206` | `54` | `3 777 ms` | **VALIDÉ ✅** |
| `deepseek-chat` (OpenRouter) | **C** (Gateway `6`) | `3` | **`3 345` (`-35,7 %`)** | `126` | `4 601 ms` | **VALIDÉ ✅** |
| `deepseek-chat` (OpenRouter) | **D** (Gateway + Skill) | `3` | `3 392` | `76` | `4 800 ms` | **Partiel ⚠️** (a sauté `read_skill`, a appelé `invoke` directement) |

---

## 2. Diagnostic Exact des Échecs Observés

1. **Pourquoi `qwen2.5:1.5b` a échoué au Test C (et pas `bonsai-2:4b` ni `deepseek-chat`) :**
   - C'est **à la fois** une limite de capacité du modèle `1.5B` **ET** un point d'amélioration concret dans la passerelle : `tool_search_invoke` accepte un `tool_name` libre dès le Tour 1, donc un tout petit modèle (`1.5B`) tente de deviner `"invoice_status"` sans appeler `tool_search_discover`, et reçoit un simple message d'erreur sans suggestions.
2. **Pourquoi `bonsai-2:4b` est plus rapide en C (`63,1 s`) et D (`54,1 s`) qu'en A (`96,2 s`) :**
   - Sur CPU local (`4B` paramètres), le coût principal est le **prefill du prompt initial (`2 327` tokens en A = `88,5 s` rien que pour le Tour 1 !)**. En réduisant le Tour 1 à `996`–`1 007` tokens, la passerelle fait gagner **33 à 42 secondes** même avec 3 ou 4 tours !
3. **Pourquoi `deepseek-chat` a sauté `tool_search_read_skill` au Test D :**
   - `discover` lui a déjà fourni `required_args: ["invoice_id"]` : comme le modèle a estimé avoir assez d'informations pour appeler `tool_search_invoke`, il a ignoré `read_skill` (retour `read_skill: false`).

---

## 3. Améliorations Proposées pour `v1.3.0` (Avant implémentation)

1. **Self-Healing Discovery dans `InvokeMcpToolUseCase` :** si un modèle appelle `tool_search_invoke` avec un `tool_name` inconnu ou des arguments invalides, au lieu d'échouer sèchement, la passerelle interroge `DiscoverToolsUseCase` et renvoie dans l'erreur les **top-3 outils correspondants + leurs `required_args` et `skill_uri`** (permettant au modèle `1.5B` de se corriger au Tour 2).
2. **Enrichissement des hits `discover` (`requires_skill_read` / résumé 1 ligne) :** indiquer explicitement quand une Skill doit être lue avant exécution, tout en intégrant la structure `benchmarks/` et `docs/` dans `tayier-ai/tool-search-codemode-mcp`.
