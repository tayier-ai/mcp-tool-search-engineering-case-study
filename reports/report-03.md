# Rapport de Référence V1 — Baseline Reproductible (`tool-search-codemode-mcp`)

> **Date :** `2026-12-02` — **Version :** `V1`  
> **Données brutes JSON :** `baseline_v1_raw_results_2026-12-02.json`  
> **Note :** Aucune modification n'a été apportée au code de la passerelle avant/pendant cette baseline.

---

## 1. Configuration Matérielle, Logicielle & Audits Statiques

- **OS :** `Windows-11-10.0.26300-SP0`
- **CPU :** `AMD64 Family 25 Model 116 Stepping 1, AuthenticAMD` (`16` cœurs logiques)
- **RAM totale :** `16 347 848 704` octets (`~15,2 GiB`)
- **Runtime local :** Ollama `0.40.13` (`127.0.0.1:11434`, exécution séquentielle sans processus concurrent)
- **Modèle testé :** `qwen2.5:1.5b` (`986 MB`, `temperature: 0`, `num_ctx: 4096`)
- **Audit Poids de Code (`10-code-splitter-auditor`, `audit_code_weight`) :**
  - `30` fichiers scannés (`82,09 ms`) : **`29` conformes**, **`1` alerte** (`core/infrastructure/fleet_catalog_ast_scanner.py` à `311` lignes, seuil alerte `250`, critique `350`), **`0` critique**.
- **Audit `codefocus_scan` :** timeout après `3m0s` (non exploitable sur cet appel).

---

## 2. Protocole Expérimental

- **Tâche unique identique pour A et C :**  
  `Check the payment status of invoice INV-2026-042 using the billing tool.`
- **Catalogue identique :** `25` outils (`24` distracteurs `service_1..25_execute_action` + `1` outil cible `billing_get_invoice_status(invoice_id)`).
- **Critère de réussite :** appel exact de `billing_get_invoice_status` avec `invoice_id="INV-2026-042"` et réponse finale contenant `"PAID"`.
- **Condition d'exécution de D :** Test D (`Gateway + Skills`) n'est lancé que si A et C valident tous les deux la tâche.

---

## 3. Résultats Bruts (A / C / D)

### Test A — MCP Classique (`25` schémas préchargés) — **VALIDÉ ✅**
| Tour | Prompt Tokens | Eval Tokens | Latence | Appels d'outils | Sortie / Résultat |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Tour 1 | `1 647` | `32` | `12 534 ms` | `billing_get_invoice_status({"invoice_id": "INV-2026-042"})` | Appel exact |
| Tour 2 | `1 718` | `20` | `3 046 ms` | `[]` | `"The payment status of invoice INV-2026-042 is PAID."` |
| **Cumul A** | **`3 365`** | **`52`** | **`15 580 ms`** | `1` appel cible réussi | **`task_validated: true`** |

### Test C — Passerelle `#36` (`6` outils `TOOLS_METADATA`) — **ÉCHEC ❌**
| Tour | Prompt Tokens | Eval Tokens | Latence | Appels d'outils | Sortie / Résultat |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Tour 1 | `765` | `57` | `6 298 ms` | `tool_search_invoke({"server_id": "billing", "tool_name": "invoice_status", "arguments": {"invoice_number": "INV-2026-042"}, "timeout_sec": 30})` | Court-circuite `discover` + hallucine nom & argument |
| Tour 2 | `886` | `47` | `3 892 ms` | `[]` | Abandonne après erreur (`invoked_target_tool: false`) |
| **Cumul C** | **`1 651`** | **`104`** | **`10 190 ms`** | `0` appel cible réussi | **`task_validated: false`** |

### Test D — Passerelle + Skills — **NON LANCÉ (`skipped: true`)**
- Raison : `A_valid=True, C_valid=False` (non-validation préalable de C selon le protocole).

---

## 4. Échecs et Causes Observées

1. **Court-circuit de `tool_search_discover` au Tour 1 :** même avec la consigne système *"First call tool_search_discover, then call tool_search_invoke"*, `qwen2.5:1.5b` a appelé directement `tool_search_invoke` car l'outil était déjà visible dans `tools/list`.
2. **Hallucination de contrat :** n'ayant pas appelé `discover`, le modèle a deviné `"tool_name": "invoice_status"` (au lieu de `"billing_get_invoice_status"`) et `"invoice_number"` (au lieu de `"invoice_id"`).
3. **Absence de récupération au Tour 2 :** après le retour d'erreur JSON, le modèle `1.5B` a répondu en texte libre au lieu de se rabattre sur `tool_search_discover`.

*(Ces causes pointent directement vers les pistes d'amélioration à analyser avant toute modification : ex. masquer/contraindre `invoke` au Tour 1, ou faire hydrater le schéma par le runtime serveur entre un Planificateur et un Exécuteur.)*

---

## 5. Limites du Test

- **Taille du catalogue (`25` outils) :** suffisamment petite pour tenir dans `1 647` tokens en Test A ; ne mesure pas l'effet d'un parc de 100–400+ outils où Test A sature le contexte.
- **Un seul modèle local testé (`qwen2.5:1.5b`) :** un modèle `1.5B` a une capacité de raisonnement multi-sauts limitée par rapport à des modèles plus grands ou cloud.
- **Outil simulé in-process :** la réponse de `billing_get_invoice_status` est simulée en JSON pour isoler le comportement du modèle sans latence réseau/disque du sous-processus.
- **Test B (`defer_loading` natif) non exécuté ici :** non supporté nativement par Ollama local.
