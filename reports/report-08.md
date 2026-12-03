# Rapport 08 — Petits Modèles Cloud Récents (`OpenAI`, `Anthropic`, `Google`) & Température (`0.0` vs `0.7`)

- **Date :** `2026-12-03`
- **Cible :** Passerelle MCP `#36` (`v1.3.0`)
- **Données brutes :** [openrouter_small_models_temp_2026-12-03.json](../benchmarks/raw-data/openrouter_small_models_temp_2026-12-03.json)
- **Périmètre :** `45` exécutions sur OpenRouter (`3` modèles × `5` cellules × `3` répétitions), catalogue synthétique de `25` outils, cible déterministe (`BenchProxy`, tâche `INV-2026-042` → `PAID`), garde-fou `SKILL_READ_REQUIRED` actif en Config D.

---

## 1. Modèles Testés (Catalogue OpenRouter au `2026-12-03`)

| Fournisseur | Modèle | Prix OpenRouter (Entrée / Sortie par 1M) | Rôle |
| :--- | :--- | :---: | :--- |
| **OpenAI** | `openai/gpt-5.4-nano` | `$0.20` / `$1.25` | Dernier nano OpenAI compatible outils |
| **Anthropic** | `anthropic/claude-haiku-5.5` | `$0.10` / `$0.50` | Dernier Haiku Anthropic compatible outils |
| **Google** | `google/gemini-3.8-flash` | `$0.825` / `$4.125` | Dernier Flash Google compatible outils |

---

## 2. Résultats Complets (`45 / 45` = `100 %` Réussite & Séquence Stricte)

| Modèle | Cellule (`Mode_Temp`) | Réussite (`valid`) | Ordre strict (`seq`) | Injection 1 (tokens) | Prompt Cumul moy. | Eval Cumul moy. | Latence moy. |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `openai/gpt-5.4-nano` | `A_classic_25_T0_0` | **3/3** | 3/3 | `798` | `1 665.0` | `49.7` | `1 582.0 ms` |
| `openai/gpt-5.4-nano` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `631` (`-20.9%`) | `2 827.0` | `102.3` | `2 422.3 ms` |
| `openai/gpt-5.4-nano` | `D_gateway_skills_T0_0` | **3/3** | 3/3 (`1→2→3`) | `646` | `4 206.0` | `128.3` | `2 820.7 ms` |
| `openai/gpt-5.4-nano` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `631` | `2 824.3` | `103.7` | `3 100.0 ms` |
| `openai/gpt-5.4-nano` | `D_gateway_skills_T0_7` | **3/3** | 3/3 (`1→2→3`) | `646` | `3 996.0` | `127.3` | `2 935.0 ms` |
| `anthropic/claude-haiku-5.5` | `A_classic_25_T0_0` | **3/3** | 3/3 | `2 742` | `5 591.0` | `103.0` | `1 330.3 ms` |
| `anthropic/claude-haiku-5.5` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `1 667` (`-39.2%`) | `6 362.0` | `227.7` | `2 312.3 ms` |
| `anthropic/claude-haiku-5.5` | `D_gateway_skills_T0_0` | **3/3** | 3/3 (`1→2→3`) | `1 700` | `9 299.3` | `312.0` | `3 272.7 ms` |
| `anthropic/claude-haiku-5.5` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `1 667` | `6 362.0` | `227.7` | `2 389.3 ms` |
| `anthropic/claude-haiku-5.5` | `D_gateway_skills_T0_7` | **3/3** | 3/3 (`1→2→3`) | `1 700` | `9 308.7` | `323.3` | `3 250.0 ms` |
| `google/gemini-3.8-flash` | `A_classic_25_T0_0` | **3/3** | 3/3 | `986` | `2 120.0` | `183.0` | `3 724.3 ms` |
| `google/gemini-3.8-flash` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `894 / 715 / 715` | `3 082.7` | `309.0` | `9 891.7 ms` |
| `google/gemini-3.8-flash` | `D_gateway_skills_T0_0` | **3/3** | 3/3 (`1→2→3`) | `736` | `4 523.7` | `469.0` | `8 187.7 ms` |
| `google/gemini-3.8-flash` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `715` | `2 862.0` | `380.0` | `5 847.3 ms` |
| `google/gemini-3.8-flash` | `D_gateway_skills_T0_7` | **3/3** | 3/3 (`1→2→3`) | `736` | `4 627.7` | `504.3` | `8 136.3 ms` |

---

## 3. Enseignements Clés pour l'Ingénierie & le FinOps

1. **100 % de réussite (`45/45`) sans déclencher une seule erreur :** `recovery_triggers=0` et `skill_gate_blocks=0` sur les `3` fournisseurs. Grâce aux descriptions `TOOLS_METADATA` et à `next_action`, même les modèles d'entrée de gamme (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`) suivent strictement `discover → read_skill → invoke` tour par tour.
2. **Effet mesuré de la température (`0.0` vs `0.7`) :** sur ces trois petits modèles récents encadrés par un contexte MCP strict, passer de `T=0.0` à `T=0.7` n'a causé **aucun échec** (`18/18` à `T=0.7` vs `18/18` à `T=0.0`). On observe seulement de légères variations de tokens de sortie (`gemini-3.8-flash` génère `380` vs `309` tokens en C ; `504` vs `469` en D). Cela confirme que le **Context Engineering** absorbe la variabilité sur des tâches cadrées, même si `T=0.0` reste préférable par hygiène en production.
3. **Écarts massifs entre tokeniseurs d'outils (le vrai coût caché à 25 outils) :** sur exactement le même JSON de 25 outils, l'Injection 1 pèse **`798` tokens** chez OpenAI, **`986`** chez Google et **`2 742`** chez Anthropic. Et à `25` outils seulement, **Config A reste moins coûteuse en tokens cumulés** que Config C (`1 665` vs `2 827` sur OpenAI ; `5 591` vs `6 362` sur Anthropic ; `2 120` vs `3 083` sur Google) parce que le Gateway répète ses `6` schémas sur `3` tours au lieu de `2`. Le seuil de rentabilité de la passerelle concerne donc des parcs plus larges (`50–200+` outils) ou le chargement différé des Skills.
