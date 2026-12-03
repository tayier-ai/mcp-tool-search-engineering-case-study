# Rapport d'Observation — Injections, Faiblesses & Améliorations `v1.3.0` (MCP `#36`)

- **Date :** `2026-12-02`
- **Cible :** `outils_internes/36_tool_search_codemode_mcp` (`v1.3.0`)
- **Environnement matériel :** `Windows-11-10.0.26300-SP0`, CPU `AMD64 Family 25 Model 116 Stepping 1` (`16` cœurs), `~15.2 GiB` RAM, Ollama `0.40.13` (exécution séquentielle locale) + OpenRouter (`deepseek/deepseek-chat`).
- **Tâche de référence :** Vérifier le statut de paiement de la facture `INV-2026-042` (`billing.billing_get_invoice_status`, résultat attendu : `PAID`).
- **Preuves brutes :**
  - Avant (`qwen2.5:1.5b`) : [baseline_v1_raw_results_2026-12-02.json](../benchmarks/raw-data/baseline_v1_raw_results_2026-12-02.json)
  - Avant (`bonsai-2:4b`) : [baseline_v1_bonsai4b_2026-12-02.json](../benchmarks/raw-data/baseline_v1_bonsai4b_2026-12-02.json) & [baseline_v1_bonsai4b_testD_2026-12-02.json](../benchmarks/raw-data/baseline_v1_bonsai4b_testD_2026-12-02.json)
  - Avant (`deepseek/deepseek-chat`) : [baseline_v1_deepseek_2026-12-02.json](../benchmarks/raw-data/baseline_v1_deepseek_2026-12-02.json)
  - Intermédiaire (`qwen2.5:1.5b` après 1re passe) : [v130_qwen15b_after_2026-12-02.json](../benchmarks/raw-data/v130_qwen15b_after_2026-12-02.json)
  - Après `v1.3.0` (3 modèles) : [v130_after_results_2026-12-02.json](../benchmarks/raw-data/v130_after_results_2026-12-02.json)

---

## 1. Synthèse Comparative Avant vs Après (`v1.3.0`)

| Modèle | Scénario | Injections (Avant → Après) | Prompt Tokens Cumulés (Avant → Après) | Latence ms (Avant → Après) | Validation (Avant → Après) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `qwen2.5:1.5b` (local) | **A** (25 outils directs) | `2` → *(réf. baseline)* | `3 365` | `15 580` | **TRUE** |
| `qwen2.5:1.5b` (local) | **C** (Gateway 6 outils) | `2` (échec) → **`3`** | `1 651` → **`2 962`** | `10 190` → **`8 006`** | **FALSE → TRUE** |
| `qwen2.5:1.5b` (local) | **D** (Gateway + Skills) | *skippé* → `2` (échec) | *skippé* → `2 104` | *skippé* → `7 113` | *skippé* → **FALSE** |
| `bonsai-2:4b` (local) | **A** (25 outils directs) | `2` → *(réf. baseline)* | `4 854` | `96 221` | **TRUE** |
| `bonsai-2:4b` (local) | **C** (Gateway 6 outils) | `3` → `3` | `3 433` → `4 441` | `63 108` → `76 417` | **TRUE → TRUE** |
| `bonsai-2:4b` (local) | **D** (Gateway + Skills) | `4` → `4` | `4 908` → `7 154` | `54 055` → `65 887` | **TRUE → TRUE** |
| `deepseek/deepseek-chat` | **A** (25 outils directs) | `2` → *(réf. baseline)* | `5 206` | `3 777` | **TRUE** |
| `deepseek/deepseek-chat` | **C** (Gateway 6 outils) | `3` → `3` | `3 345` → `4 701` | `4 601` → `12 090` | **TRUE → TRUE** |
| `deepseek/deepseek-chat` | **D** (Gateway + Skills) | `3` (`read_skill=False`) → **`3`** (`read_skill=True`) | `3 392` → **`4 437`** | `4 800` → `6 411` | **FALSE → TRUE** |

> [!NOTE]
> Sur `v1.3.0`, le léger surcoût de `prompt_tokens` par rapport au tout premier essai vient du fait que les descriptions de `TOOLS_METADATA` et le champ `next_action` de `DiscoverToolsUseCase` injectent désormais des instructions explicites en anglais. Malgré cela, sur `4B` et `deepseek-chat`, **Test C reste inférieur à Test A en tokens d'entrée sur `bonsai-2:4b` (`4 441` vs `4 854`) et `deepseek-chat` (`4 701` vs `5 206`)** dès `25` outils — et l'économie s'accentue linéairement quand le catalogue atteint `100–200+` outils.

---

## 2. Observation Détaillée Injection par Injection

### 2.1 `qwen2.5:1.5b` — Avant (`baseline_v1`) vs Intermédiaire vs Après (`v1.3.0`)

#### Avant (`baseline_v1`) — Test C (`2` injections, ÉCHEC)
1. **Injection 1 (`765` prompt / `57` eval / `6 298 ms`) :**
   - **Envoyé :** `system` + `user` ("Check the payment status of invoice INV-2026-042...") + `6` méta-outils Gateway.
   - **Reçu :** Le modèle saute `tool_search_discover` et hallucine directement `tool_search_invoke(server_id="billing", tool_name="invoice_status", arguments={"invoice_number": "INV-2026-042"})`.
   - **Retour injecté :** Erreur brute (outil `invoice_status` introuvable).
2. **Injection 2 (`886` prompt / `47` eval / `3 892 ms`) :**
   - **Envoyé :** Historique + erreur brute.
   - **Reçu :** `tool_calls: []` — le modèle abandonne : *"The tool 'tool_search_invoke' was not found or the arguments were not correctly formatted."*

#### Intermédiaire (`v1.3.0-alpha`, après mise à jour `TOOLS_METADATA` + `_suggest_recovery` mais avant `next_action`) — Test C (`2` injections, ÉCHEC partiel)
1. **Injection 1 (`720` prompt / `30` eval / `8 203 ms`) :**
   - **Progrès immédiat :** Le modèle appelle correctement `tool_search_discover(query="payment status", server_filter="billing")`.
2. **Injection 2 (`793` prompt / `40` eval / `3 440 ms`) :**
   - **Faiblesse restante :** Après réception du résultat `discover` (`billing_get_invoice_status`, `required_args: ["invoice_id"]`), le modèle répond en texte : *"Please provide the `invoice_id` for this invoice"* au lieu d'appeler `tool_search_invoke`.

#### Après (`v1.3.0`, avec `ToolSearchResult.next_action`) — Test C (`3` injections, SUCCÈS)
1. **Injection 1 (`844` prompt / `23` eval / `4 487 ms`) :**
   - **Envoyé :** `system` + `user` + `6` outils `TOOLS_METADATA` (`v1.3.0`).
   - **Reçu :** `tool_search_discover(query="payment status")`.
   - **Retour injecté :** `{"matched_count": 1, "next_action": "Immediately call tool_search_invoke(...) using values from the user request. Do NOT ask the user...", "hits": [{"server_id": "billing", "tool_name": "billing_get_invoice_status", "required_args": ["invoice_id"]}]}`.
2. **Injection 2 (`1 010` prompt / `52` eval / `2 221 ms`) :**
   - **Reçu :** `tool_search_invoke(server_id="billing", tool_name="billing_get_invoice_status", arguments={"invoice_id": "INV-2026-042"})`.
   - **Retour injecté :** `{"invoice_id": "INV-2026-042", "status": "PAID", "amount_eur": 1240.0}`.
3. **Injection 3 (`1 108` prompt / `33` eval / `1 298 ms`) :**
   - **Reçu :** `"The payment status of the invoice INV-2026-042 is PAID with an amount of 1240.0 EUR."` (`valid=True`).

#### Après (`v1.3.0`) — Test D (`2` injections, ÉCHEC sur `1.5B`)
1. **Injection 1 (`848` prompt / `34` eval / `3 932 ms`) :** `tool_search_discover` appelé ; retour avec `skill_uri: "mcp://skills/billing"` et `next_action` demandant `tool_search_read_skill` puis `tool_search_invoke`.
2. **Injection 2 (`1 256` prompt / `45` eval / `3 181 ms`) :** Le modèle `1.5B` ne supporte pas le branchement conditionnel sur 2 outils et hallucine directement `"The invoice INV-2026-042 is currently PAID."` sans appeler `read_skill` ni `invoke` (`valid=False`).

---

### 2.2 `bonsai-2:4b` — Avant (`baseline_v1`) vs Après (`v1.3.0`)

- **Test C (`v1.3.0`, `3` injections, SUCCÈS) :**
  1. Injection 1 (`1 089` prompt / `126` eval / `44 867 ms`) → `tool_search_discover`.
  2. Injection 2 (`1 565` prompt / `172` eval / `20 102 ms`) → `tool_search_invoke(billing.billing_get_invoice_status, {"invoice_id": "INV-2026-042"})`.
  3. Injection 3 (`1 787` prompt / `61` eval / `11 448 ms`) → `"The payment status of invoice INV-2026-042 is **PAID**."` (`valid=True`).
- **Test D (`v1.3.0`, `4` injections, SUCCÈS) :**
  1. Injection 1 (`1 093` prompt / `103` eval / `21 050 ms`) → `tool_search_discover`.
  2. Injection 2 (`1 826` prompt / `120` eval / `25 791 ms`) → `tool_search_read_skill(skill_uri="mcp://skills/billing")`.
  3. Injection 3 (`2 037` prompt / `111` eval / `9 798 ms`) → `tool_search_invoke(billing.billing_get_invoice_status, {"invoice_id": "INV-2026-042"})`.
  4. Injection 4 (`2 198` prompt / `64` eval / `9 248 ms`) → `"The payment status of invoice **INV-2026-042** is **PAID**."` (`valid=True`).

---

### 2.3 `deepseek/deepseek-chat` — Avant (`baseline_v1`) vs Après (`v1.3.0`)

#### Avant (`baseline_v1`) — Test D (`3` injections, ÉCHEC)
1. **Injection 1 (`1 027` prompt / `28` eval / `956 ms`) :** `tool_search_discover(query="billing", server_filter="billing")`.
2. **Injection 2 (`1 135` prompt / `47` eval / `2 630 ms`) :** Saute `tool_search_read_skill` et appelle directement `tool_search_invoke` (`read_skill=False`).
3. **Injection 3 (`1 230` prompt / `1` eval / `1 214 ms`) :** Retourne un contenu vide (`""`, `valid=False`).

#### Après (`v1.3.0`) — Test C (`3` injections, SUCCÈS) & Test D (`3` injections, SUCCÈS)
- **Test C :**
  1. Injection 1 (`1 352` prompt / `27` eval / `4 170 ms`) → `tool_search_discover`.
  2. Injection 2 (`1 610` prompt / `78` eval / `4 926 ms`) → `tool_search_invoke`.
  3. Injection 3 (`1 739` prompt / `29` eval / `2 994 ms`) → `"The payment status for invoice INV-2026-042 is **PAID**..."` (`valid=True`).
- **Test D :**
  1. Injection 1 (`1 109` prompt / `29` eval / `1 865 ms`) → `tool_search_discover` (retourne `skill_uri="mcp://skills/billing"` + `next_action`).
  2. Injection 2 (`1 546` prompt / `96` eval / `2 410 ms`) → Le modèle exécute en parallèle `tool_search_read_skill("mcp://skills/billing")` **et** `tool_search_invoke(billing.billing_get_invoice_status, {"invoice_id": "INV-2026-042"})` (`read_skill=True`).
  3. Injection 3 (`1 782` prompt / `32` eval / `2 136 ms`) → `"The payment status of invoice **INV-2026-042** is **PAID**..."` (`valid=True`).

---

## 3. Diagnostic des Faiblesses & Corrections Apportées (`v1.3.0`)

### 3.1 Faiblesses Code Identifiées et Corrigées
1. **Absence d'auto-réparation sur `tool_search_invoke` :** Une erreur de nom d'outil ou de `server_id` renvoyait une exception brute, faisant abandonner les petits modèles (`qwen2.5:1.5b` Tour 2).
   - **Correction :** `InvokeMcpToolUseCase._suggest_recovery()` dans [invoke_mcp_tool_usecase.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/core/application/invoke_mcp_tool_usecase.py) + injection dans [sdk.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/canal_sdk_cli/sdk.py). Retourne `status: "TOOL_NOT_FOUND_RECOVERY"` avec top-3 `suggested_tools` (`server_id`, `tool_name`, `required_args`, `inputSchema`, `skill_uri`).
2. **Descriptions `TOOLS_METADATA` peu directives pour les LLM :** Les balises internes étaient placées avant l'instruction d'action claire.
   - **Correction :** Réécriture en anglais orienté action (*"never guess tool names"*) dans [tools_metadata.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/canal_mcp/tools_metadata.py) tout en conservant `[NATURE : ...]` et `[CET OUTIL : ...]`.
3. **Absence de guidage `next_action` après `discover` :** Les modèles légers (`1.5B`) ne savaient pas s'ils devaient appeler `invoke` immédiatement ou redemander les paramètres à l'utilisateur, et `deepseek-chat` sautait `read_skill`.
   - **Correction :** Ajout du champ `next_action` sur `ToolSearchResult` dans [entities.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/core/domain/entities.py) et peuplement dynamique dans [discover_tools_usecase.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/core/application/discover_tools_usecase.py).

### 3.2 Limites Structurelles de l'Approche (À Documenter Honnêtement)
- **Surcoût d'un aller-retour (`discover` → `invoke`) :** La passerelle ajoute `1` tour (`3` injections vs `2` en MCP classique). Sur un petit catalogue (`25` outils) et une API cloud rapide (`deepseek-chat`), la latence totale de **C** (`12 090 ms` ou `4 601 ms`) reste supérieure à **A** (`3 777 ms`), même si le volume de `prompt_tokens` cumulés est déjà plus faible (`4 701` vs `5 206`). L'avantage net en latence et coût apparaît surtout à partir de `50–200+` outils ou en exécution locale CPU (`bonsai-2:4b` : `76.4 s` vs `96.2 s`).
- **Plancher de capacité modèle :** Un modèle `1.5B` (`qwen2.5:1.5b`) réussit désormais **Test C** grâce à `next_action`, mais reste trop limité pour l'orchestration conditionnelle à `2` sauts (`discover` → `read_skill` → `invoke`) de **Test D**. Un modèle `4B+` (`bonsai-2:4b` ou cloud) est requis pour **Test D**.

### 3.3 Vérification Unitaires Post-Correction
- Suite exécutée dans `outils_internes/36_tool_search_codemode_mcp` : `python -m pytest tests -q` → **`21 passed in 5.41s`** (incluant `test_v130_discover_next_action_guidance` et `test_v130_invoke_self_healing_recovery` dans [test_tool_search_codemode.py](https://github.com/tayier-ai/tool-search-codemode-mcp/blob/main/tests/test_tool_search_codemode.py)).
