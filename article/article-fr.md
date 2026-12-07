---
title: "Construire une passerelle MCP Tool Search : ce que trois LLM m'ont appris sur le contexte, la découverte et l'orchestration"
published: false
description: "Pourquoi j'ai construit une passerelle MCP indépendante à côté des fonctions natives d'Anthropic, OpenAI et Antigravity - avec les traces injection par injection, les échecs, les corrections et les limites."
tags: mcp, ia, agents, opensource
cover_image: https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/images/cover_article_25_fr_v2_2026-12-07.jpg
ai_disclosure_level: some_ai
---

> Je n'ai pas créé un énième serveur MCP pour ajouter des outils. J'ai construit une passerelle pour que connecter plus d'outils ne veuille pas dire consommer plus de contexte - puis je l'ai testée sur trois LLM pour savoir où elle casse. Cet article garde les échecs.

**En une minute**

- **Problème :** tous les schémas d'outils MCP atterrissent normalement dans le prompt dès le tour 1.
- **Ce qui existe :** Anthropic, OpenAI et Google Antigravity proposent déjà un chargement différé natif. Si vous êtes sur l'une de ces piles, utilisez-le.
- **Ce que j'ai construit :** `tool-search-codemode-mcp`, une passerelle indépendante (6 méta-outils) qui ajoute des Skills à la demande, des erreurs auto-réparatrices, un garde-fou d'ordre et des adaptateurs fournisseurs - utile là où le chargement différé natif n'existe pas (modèles locaux, API économiques, hôtes sans cette fonction).
- **Ce que j'ai mesuré :** sur 25 outils, l'injection 1 baisse de 21 à 60 % (4B local 9/9, DeepSeek 7/9, petits modèles cloud 45/45 à `T=0.0` et `T=0.7`), avec une latence totale encore plus élevée sur 25 outils ; puis sur une **vraie flotte de `44` serveurs / `411` outils** avec **exécution `stdio` réelle** (zéro stub), la passerelle a réduit le total de tokens d'entrée de **90,2 % sur `gpt-5.4-nano`** (`66 435` → `6 513`) et **91,8 % sur `claude-haiku-5.5`** (`153 250` → `12 588`), tout en contournant une erreur `HTTP 400` qui bloquait le chargement direct sur `gemini-3.8-flash` (`3/3` réussites via la passerelle).
- **Ce que je n'ai pas fait :** tester dans une boucle interactive d'interface IDE (le test à 411 outils a exécuté la vraie passerelle avec OpenRouter + de vrais serveurs `stdio`), ni comparer directement avec le `defer_loading` natif d'Anthropic/OpenAI.
- **Liens directs :** [Code source (`v1.3.2`)](https://github.com/tayier-ai/tool-search-codemode-mcp) · [Release `v1.3.2` (`.whl`)](https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.2) · [Étude de cas & 8 rapports](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study) · [Tableaux comparatifs (A–G)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md) · [9 JSON bruts (`90` runs)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/tree/main/benchmarks/raw-data)

---

## 1. Pourquoi ce projet existe

Je fais tourner plusieurs serveurs MCP dans des IDE et dans mes propres backends d'agents. Chaque serveur apporte ses schémas `tools/list`, et chaque schéma est en général injecté à l'**Injection 1** - le premier prompt - avant même que le modèle ait lu la demande de l'utilisateur. Sur le catalogue de 25 outils de cette étude, l'injection 1 coûte environ 1 600 à 2 600 tokens d'entrée (prompt système et tâche inclus), renvoyés à chaque tour de la boucle.

Anthropic chiffre le même problème à plus grande échelle dans son article d'ingénierie _Advanced tool use_ (24 nov. 2025) : 58 outils ≈ 55K tokens avant le début de la conversation, un chargement classique d'environ 77K tokens contre environ 8,7K avec le tool search (soit -85 %), et une précision de sélection d'outils sur leur évaluation MCP passant de 49 % à 74 % (Opus 4) et de 79,5 % à 88,1 % (Opus 4.5). Source : https://www.anthropic.com/research/advanced-tool-use

Le problème est donc réel et documenté. Mais une seconde raison explique pourquoi beaucoup d'entreprises hésitent encore à intégrer des agents IA en production logicielle : **la fiabilité semble dépendre d'un prompt engineering fragile**. Si un agent ne fonctionne que lorsqu'un spécialiste rédige un prompt structuré de 30 lignes à chaque tour, un utilisateur non spécialiste ne peut pas le piloter en langage naturel brut, et l'agent ne devient pas un composant logiciel fiable.

L'objectif de ce projet est le **Context Engineering à la place du Prompt Engineering côté utilisateur** : déporter les règles hors du prompt humain vers un contexte système structuré et versionné (contrats d'outils MCP compacts, règles `SKILL.md` chargées à la demande, directives `next_action` et récupération structurée sur erreur). Quand chaque injection fournit un contexte clair, une seule phrase ordinaire — _« Check the payment status of invoice INV-2026-042 »_ — suffit pour qu'un petit modèle local `4B` exécute le flux de manière répétable.

La question à laquelle je devais répondre honnêtement restait donc : _pourquoi construire quoi que ce soit, si les éditeurs ont déjà résolu le chargement différé ?_

## 2. Pourquoi ne pas simplement utiliser les solutions natives

| Pile                                                                                       | Mécanisme natif                                                                                                  | Vérifié comment                                                             | Mon conseil                                           |
| :----------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------- | :---------------------------------------------------- |
| API Anthropic                                                                              | `defer_loading: true` + Tool Search Tool (regex / BM25)                                                          | Lecture de l'article Anthropic ci-dessus                                    | **L'utiliser** sur une pile 100 % Anthropic           |
| Google Antigravity                                                                         | Chargement paresseux **par défaut** ; `eager` en option par outil ; schéma lu à la demande, puis `call_mcp_tool` | Lecture de https://antigravity.google/docs/mcp                              | **L'utiliser** dans Antigravity                       |
| OpenAI Responses API                                                                       | `tool_search` + `defer_loading: true` sur fonctions, namespaces et serveurs MCP (`gpt-5.4` et suivants)          | Lecture de https://developers.openai.com/api/docs/guides/tools-tool-search/ | **L'utiliser** sur une pile 100 % OpenAI (`gpt-5.4+`) |
| Modèles locaux (Ollama, vLLM), API de type OpenRouter, hôtes MCP sans chargement paresseux | Rien sur quoi je pouvais compter                                                                                 | Mon propre environnement                                                    | **C'est le manque pour lequel j'ai construit**        |

Des brouillons précédents affirmaient que les IDE « chargent tout dès le départ ». Pour Antigravity c'est **faux** - je l'ai retiré.

Ce que la passerelle ajoute à la découverte, structuré en **trois piliers** (les 90 runs LLM ci-dessous évaluent les Piliers 1 et 2 via `discover -> read_skill -> invoke` ; je n'ai **pas** évalué l'exécuteur AST du Pilier 3 dans ces campagnes LLM) :

1. **Pilier 1 — Découverte Progressive d'Outils** (`tool_search_discover`) : garde 400+ schémas hors de l'Injection 1 et ne renvoie que les meilleurs résultats compacts à la demande.
2. **Pilier 2 — Orchestration du Contexte & Skills** : guides `SKILL.md` à 2 niveaux chargés à la demande (`tool_search_read_skill`), directives `next_action`, récupération d'erreurs `TOOL_NOT_FOUND_RECOVERY`, et **contrôle de prérequis Skill** optionnel (`SKILL_READ_REQUIRED`, vérification au niveau du tour — voir limites en Section 6).
3. **Pilier 3 — Exécution Contrôlée & Adaptateurs Fournisseurs** *(couche complémentaire)* : générateur natif `defer_loading` Anthropic / OpenAI (`BuildDeferredToolsPayloadUseCase`), CLI/SDK, et un **exécuteur Python restreint par AST en mémoire** (`code_mode_execute`, validé par tests unitaires uniquement ; ce n'est pas une sandbox OS et il n'a pas été évalué dans les 90 runs LLM).

## 3. Architecture et cycle des injections

```text
 Serveurs MCP (outils, schémas, ressources, skills)
            |
            v
 +--------------------------------------------+
 |  passerelle tool-search-codemode-mcp       |
 |  6 outils : discover, read_skill, invoke,  |
 |  inspect_workflow, code_mode_execute,      |
 |  get_pipelines                             |
 +--------------------------------------------+
     |                 |                 |
 Clients MCP      modèles locaux     API cloud
 (IDE/desktop)    (Ollama/vLLM)      (payloads defer_loading natifs)
```

Organisation du code (Clean Architecture, un use case par fichier) : `core/domain` (entités, ports), `core/application` (discover, read skill, invoke, inspect workflow, code mode, build deferred payload, init workspace), `core/infrastructure` (scanner de catalogue, proxy stdio, adaptateur sandbox AST), points d'entrée `canal_mcp` (serveur stdio) et `canal_sdk_cli` (SDK + CLI). 25 fichiers source, 2 123 lignes.

**Une « injection » est une requête envoyée au LLM.** L'historique est renvoyé à chaque fois, donc chaque injection est plus grosse que la précédente. Le cycle se termine à la première injection où le modèle répond en texte, sans appel d'outil.

![Trace réelle injection par injection](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_01_real_sequence_bonsai_config_d.png)

Ceci est une **trace réelle** (`bonsai-2:4b`, Config D, run 1 sur 3, issue de `final_validation_3x_2026-12-02.json`) :

| Injection | Tokens d'entrée | Ce que le LLM reçoit                                                  | Ce que le LLM répond                                                                    | Ce que renvoie la passerelle                                                                                                                |
| :-------: | :-------------: | :-------------------------------------------------------------------- | :-------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------ |
|     1     |      1 104      | Prompt système, la tâche, **6 schémas d'outils gateway** (pas les 25) | `tool_search_discover(query="invoice payment status INV-2026-042")`                     | 5 résultats, `total_indexed_tools: 25`, et `next_action : « Call ONLY tool_search_read_skill first. Do NOT call invoke in the same turn. »` |
|     2     |      1 572      | Injection 1 + résultat de discover                                    | `tool_search_read_skill(uri="mcp://skills/billing")`                                    | La règle du skill (« passer invoice_id au format INV-YYYY-NNN ») et `next_action` pour appeler `tool_search_invoke`                         |
|     3     |      1 827      | Injection 2 + texte du skill                                          | `tool_search_invoke(billing, billing_get_invoice_status, {invoice_id: "INV-2026-042"})` | Le garde-fou passe (skill lu) → appel proxy → `{status: PAID, amount_eur: 1240.0}`                                                          |
|     4     |      2 021      | Injection 3 + résultat de l'outil                                     | Texte : « The payment status of INV-2026-042 is **PAID** ... 1,240.00 EUR »             | _Fin du cycle - pas d'appel d'outil_                                                                                                        |

La Config C est identique sans l'étape 2 (3 injections). La Config A n'a pas de passerelle : les 25 schémas sont dans l'injection 1 et le modèle appelle l'outil directement (2 injections).

## 4. Quand ça échoue, et la correction

![qwen avant et après](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_02_qwen_before_after.png)

Baseline (`qwen2.5:1.5b`, Config C) : à l'injection 1, le modèle **a sauté discover et deviné** `invoke(billing, "invoice_status", {invoice_number})`. La passerelle a renvoyé une erreur brute ; à l'injection 2 le modèle a abandonné en texte. Tâche non validée.

Lu injection par injection, les causes étaient dans la passerelle, pas seulement dans le modèle :

1. Une erreur brute est une impasse pour un petit modèle → **`TOOL_NOT_FOUND_RECOVERY`** renvoie le top-3 avec `required_args`, `inputSchema` et `skill_uri`.
2. Les descriptions d'outils n'étaient pas directives → réécrites en texte d'action (« never guess tool names »).
3. Après `discover`, le modèle ne savait pas quoi faire (un essai intermédiaire a redemandé à l'utilisateur un `invoice_id` déjà fourni) → **`next_action`**.
4. L'ordre des skills n'était qu'une suggestion (DeepSeek sautait `read_skill`) → **garde-fou `SKILL_READ_REQUIRED`** optionnel (`enforce_skill_read=True`).

Une cinquième découverte était un bug de mon propre banc d'essai : l'outil de skill prend `uri`, mon script supposait `skill_uri`. Le garde-fou l'a révélé dès le premier run. Après correction, `qwen2.5:1.5b` réussit la Config C (3 injections) mais échoue toujours en Config D - je l'interprète comme un plancher de capacité pour l'orchestration à deux sauts à 1,5B, et j'ai arrêté de le forcer.

## 5. Résultats

**Coût de l'injection 1, 25 outils, mesuré par le tokeniseur du fournisseur** (tokens d'entrée, prompt système et tâche inclus dans toutes les configs) :

![Tokens de l'injection 1](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_03_injection1_tokens_measured.png)

| Modèle                     | A : 25 outils | C : passerelle |          Réduction           |
| :------------------------- | :-----------: | :------------: | :--------------------------: |
| qwen2.5:1.5b (baseline)    |     1 647     |      765       |            -54 %             |
| bonsai-2:4b (baseline)     |     2 327     |      996       |            -57 %             |
| deepseek-chat (baseline)   |     2 563     |     1 015      |            -60 %             |
| bonsai-2:4b (v1.3.0, 3x)   |     1 924     |     1 089      |            -43 %             |
| deepseek-chat (v1.3.0, 3x) |  2 232-2 582  |  1 102-1 352   | -39 % à -57 % (selon le run) |

La passerelle v1.3.0 est plus lourde que celle de la baseline car les descriptions d'outils et le texte `next_action` sont plus longs. C'est un coût réel des corrections.

**Résultats de bout en bout, campagne finale (3 répétitions par cellule, catalogue de 25 outils, une tâche) :**

| Modèle        | Config | Réussite | Ordre strict | Injections | Tokens d'entrée (somme) | Latence |
| :------------ | :----- | :------: | :----------: | :--------: | :---------------------: | :-----: |
| bonsai-2:4b   | A      |   3/3    |     3/3      |    2,0     |          4 005          | 32,8 s  |
| bonsai-2:4b   | C      |   3/3    |     3/3      |    3,0     |          4 412          | 48,0 s  |
| bonsai-2:4b   | D      |   3/3    |     3/3      |    4,0     |          6 518          | 50,5 s  |
| deepseek-chat | A      |   3/3    |     3/3      |    2,0     |          4 666          |  2,6 s  |
| deepseek-chat | C      |   3/3    |     3/3      |    3,0     |          4 604          |  3,4 s  |
| deepseek-chat | D      |   1/3    |     2/3      |    3,7     |          5 442          |  5,2 s  |

Les deux échecs de DeepSeek en D : une fois il a émis `read_skill` et `invoke` **dans le même tour** (ordre 1,2,2) ; une fois il a suivi 1,2,3 correctement mais l'API a renvoyé un message final vide d'un seul token.

**Lecture honnête (et l'effet de la taille du modèle) :**

- **Un contexte structuré permet à un petit modèle d'agir comme un composant logiciel fiable — au-dessus d'un plancher de capacité :** Avec `next_action` et les Skills, `bonsai-2:4b` (un petit modèle 4B en local sur CPU) réussit **9/9 (100 %)** à partir d'une seule phrase en langage naturel brut, en respectant `discover -> read_skill -> invoke` 3 fois sur 3. De son côté, `qwen2.5:1.5b` récupère le flux à 1 saut (`discover -> invoke`) dès que `next_action` est ajouté — ce qui confirme que déporter la structure dans le contexte MCP réduit le besoin de prompts experts, tout en montrant un plancher de capacité sous `4B` pour les Skills à 2 sauts et des appels parallèles sur `deepseek-chat`.
- **L'injection 1 est bien moins chère, mais le _total_ ne l'est pas :** La passerelle ajoute un aller-retour, et les 6 schémas de méta-outils sont renvoyés à chaque tour. À 25 outils, C a utilisé 4 604 contre 4 666 tokens d'entrée sur DeepSeek et a été plus lent (3,4 s contre 2,6 s). Sur Bonsai, le premier run A (74 s) inclut le chargement à froid du modèle, ce qui gonfle la moyenne de A ; C et D restaient plus lents que A.

### Test croisé sur les derniers petits modèles cloud + température (`T=0.0` vs `T=0.7`)

Pour vérifier si cette architecture fonctionne de façon homogène sur les **plus petits modèles récents** des trois grands fournisseurs — et si une température à `0.7` casse l'orchestration — j'ai lancé **45 exécutions** via OpenRouter (`3` répétitions par cellule, même catalogue de 25 outils, cible `BenchProxy`, garde-fou `SKILL_READ_REQUIRED` actif en D) :

![Comparatif multi-fournisseurs des petits modèles cloud](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_04_cross_provider_small_models.png)

| Modèle                       |          Inj-1 A → C          | Réussite A (`T=0.0`) | Réussite C (`T=0.0` / `T=0.7`) | Réussite D (`T=0.0` / `T=0.7`, ordre strict `1→2→3`) | Latence moy. A / C / D (`T=0.0`) |
| :--------------------------- | :---------------------------: | :------------------: | :----------------------------: | :--------------------------------------------------: | :------------------------------: |
| `openai/gpt-5.4-nano`        |   `798` → `631` (`-20,9 %`)   |       **3/3**        |       **3/3** / **3/3**        |                  **3/3** / **3/3**                   |   `1,6 s` / `2,4 s` / `2,8 s`    |
| `anthropic/claude-haiku-5.5` | `2 742` → `1 667` (`-39,2 %`) |       **3/3**        |       **3/3** / **3/3**        |                  **3/3** / **3/3**                   |   `1,3 s` / `2,3 s` / `3,3 s`    |
| `google/gemini-3.8-flash`    |   `986` → `715` (`-27,5 %`)   |       **3/3**        |       **3/3** / **3/3**        |                  **3/3** / **3/3**                   |   `3,7 s` / `9,9 s` / `8,2 s`    |

Ce que cette campagne de 45 runs a concrètement prouvé :

1. **45 / 45 (`100 %`) de respect strict `discover -> read_skill -> invoke` :** `recovery_triggers=0` et `skill_gate_blocks=0` sur les trois fournisseurs (`T=0.0` et `T=0.7`). Un contexte MCP bien structuré permet même aux modèles d'entrée de gamme (`nano`/`haiku`/`flash`) d'agir de manière prévisible depuis une simple phrase en langage naturel.
2. **Passer de `T=0.0` à `T=0.7` n'a causé aucun échec ici :** `18/18` réussites à `T=0.7` avec les bons noms d'outils et paramètres ; `gemini-3.8-flash` génère seulement un peu plus de tokens de sortie à `0.7` (`380` vs `309` en C ; `504` vs `469` en D). En production, `T=0.0–0.2` reste la bonne règle d'hygiène.
3. **Les tokeniseurs varient fortement (point clé FinOps) :** sur le même JSON de 25 outils, l'Injection 1 pèse `798` tokens chez OpenAI, `986` chez Google et `2 742` chez Anthropic. À `25` outils seulement, le cumul sur `3` tours reste supérieur au mode direct A (`2 827` vs `1 665` sur OpenAI ; `6 362` vs `5 591` sur Anthropic ; `3 083` vs `2 120` sur Google), confirmant que le gain net vise des catalogues plus larges (`50–200+` outils) ou la gouvernance par Skills.

### Preuve à l'échelle réelle : `44` vrais serveurs, `411` vrais outils et exécution `stdio` directe

Pour vérifier si ce gain tient hors d'un stub synthétique de 25 outils, j'ai branché `#36` sur ma **vraie flotte MCP du monorepo (`44` serveurs, `411` outils)** en faisant exécuter un vrai contrôle de santé `stdio` en lecture seule (`target-server-alpha.service_health_ping`, retour réel `{"status": "HEALTHY", "architecture": "CLEAN_MODULAR_ARCHITECTURE"}`) — **zéro simulation** (`T=0.0`, **`1` exécution directe `A` contre `3` répétitions `C` sur `1` tâche**). Trois métriques distinctes sont suivies ici : le **poids brut JSON des schémas** (`174 981` octets en chargement direct contre `3 092` octets pour les 6 méta-outils, `-98,2 %`), les **tokens de l'Injection 1**, et les **tokens cumulés** sur l'ensemble des tours :

![Flotte réelle 411 outils vs Passerelle #36](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_05_real_411_tools_vs_gateway.png)

| Modèle (`OpenRouter`, `T=0.0`) | Config A (`411` schémas directs, 1 run)                                                           | Config C (Passerelle `#36` + vrai `stdio`, 3 runs)                          | Gain mesuré (`A → C`)                        |
| :----------------------------- | :------------------------------------------------------------------------------------------------ | :-------------------------------------------------------------------------- | :------------------------------------------- |
| `openai/gpt-5.4-nano`          | **PASS** (`2` inj) · Inj-1: `33 181` · Somme : **`66 435`** tok · `2,7 s`                         | **3/3 PASS** (`4` inj) · Inj-1: `1 072` · Moy.: **`6 513`** tok · `3,1 s`   | **-96,8 % Inj-1** · **-90,2 % total tokens** |
| `anthropic/claude-haiku-5.5`   | **PASS** (`2` inj) · Inj-1: `76 575` · Somme : **`153 250`** tok · `3,2 s`                        | **3/3 PASS** (`4` inj) · Inj-1: `2 386` · Moy.: **`12 588`** tok · `4,4 s`  | **-96,9 % Inj-1** · **-91,8 % total tokens** |
| `google/gemini-3.8-flash`      | **ÉCHEC `HTTP 400 INVALID_ARGUMENT`** (noms préfixés par un chiffre rejetés par Google AI Studio) | **3/3 PASS** (`5` inj) · Inj-1: `1 271` · Moy.: **`10 017`** tok · `15,7 s` | **Protège Gemini (`0/1 → 3/3`)**             |

Ce que ce test réel à 411 outils prouve :

1. **À 411 vrais outils, le total des tokens chute de >90 % :** envoyer 411 schémas sur 2 tours a brûlé `66 435` tokens sur `gpt-5.4-nano` et `153 250` tokens sur `claude-haiku-5.5` pour un simple ping — alors que `#36` réussit **`9/9` (`100 %`)** en **`6 513`–`12 588` tokens totaux** (pour `~0,4–1,3 s` de latence supplémentaire sur OpenAI/Anthropic).
2. **Normalisation des noms sur flottes hétérogènes :** Google AI Studio rejette le catalogue brut de 411 outils (`HTTP 400`) à cause de noms commençant par un chiffre (`01_...`), tandis que `#36` n'expose que 6 méta-outils conformes et route ensuite proprement vers `target-server-alpha`.

## 6. Questions dures

**Le code est-il réel, ou codé en dur ?** La passerelle est du vrai code (`v1.3.2` Open-Core pour le packaging runtime sur la base `v1.3.0` benchmarkée) : architecture Clean Architecture avec **`20` tests autonomes (`20 passed` en autonome ; `35 passed` avec la suite privée du monorepo)**. Les 78 premiers runs principaux (`25` outils, plus 1 pré-test isolé `qwen2.5:1.5b` Config C) utilisaient une cible simulée déterministe (`BenchProxy`) pour isoler l'orchestration ; les **12 runs suivants sur `44` vrais serveurs / `411` vrais outils** (`real_411_fleet_benchmark_2026-12-04.json` : `11` complétés + `1` échec `HTTP 400` sur Gemini direct) ont exécuté un **vrai serveur MCP enfant en `stdio` JSON-RPC 2.0** (`target-server-alpha.service_health_ping`, identifiant de serveur anonymisé pour publication) sans aucun stub.

**Ça marche dans Antigravity / Cursor / Claude Desktop ?** Partiellement vérifié : j'ai testé localement de bout en bout la commande `stdio` exacte de `mcp_config.json` d'Antigravity (`initialize`, `tools/list`, `skills/list`, `discover`, `read_skill`, `invoke`, `code_mode_execute` sur les 411 outils) et mesuré le cache Antigravity (`54/55` serveurs configurés = `513 189` octets / `498` outils). Le test dans une boucle interactive d'interface Cursor/Claude Desktop reste non vérifié.

**N=3 sur une tâche, est-ce un benchmark ?** Non. Sur `90` runs LLM enregistrés (`78` sur `25` outils + `12` sur `411` vrais outils), c'est une preuve d'ingénierie reproductible, pas un benchmark statistique multi-tâches.

**Ça économise de l'argent à grande échelle ?** **Vérifié à 411 outils :** oui — le cumul de tokens d'entrée chute de **-90,2 %** (`gpt-5.4-nano`) et **-91,8 %** (`claude-haiku-5.5`), alors qu'à 25 outils le cumul et la latence restent plus élevés avec la passerelle.

**Le Code Mode est-il une sandbox ? A-t-il été testé dans les 90 runs LLM ?** Non sur les deux points. C'est une **exécution restreinte par AST dans le même processus** (pas d'`import`, pas d'`eval`/`exec`/`open`/`getattr`, accès dunder et `try/except*` bloqués, seulement `json`/`math`/`re`/`mcp`), **pas** une isolation OS/conteneur. La relecture du code a aussi révélé que `with ThreadPoolExecutor` bloquait sur `__exit__` après expiration du `timeout_sec` — corrigé par `pool.shutdown(wait=False, cancel_futures=True)` (avec test unitaire dédié), tout en rappelant qu'un thread Python bloqué en CPU pur demande Docker, seccomp ou Firecracker MicroVM en multi-tenant non fiable. Enfin, `code_mode_execute` n'a été **testé qu'unitairement**, pas dans les 90 exécutions LLM.

**A-t-il été construit avec des agents de code IA ?** Oui — j'ai défini les frontières Clean Architecture, les contrats protocolaires et les critères d'évaluation, utilisé des agents de code IA pour accélérer l'implémentation et les itérations, et vérifié chaque affirmation par pytest et 90 exécutions LLM enregistrées en JSON brut. La raison de faire confiance ne repose pas sur ma parole : les tests, les JSON bruts et les scripts de banc d'essai sont publiés pour que chacun puisse les inspecter et les rejouer.

**Le contrôle de prérequis Skill bloque-t-il les appels parallèles ?** Non — il s'agit d'un **contrôle au niveau du tour, pas d'une barrière stricte intra-tour**. Si un modèle émet `read_skill` et `invoke` dans le même tour, `read_skill` s'exécute d'abord et débloque `invoke`. Un verrouillage intra-tour strict exigerait un accusé de réception par tour (non implémenté).

**Quid de la `temperature` ?** Dans la série `3x` locale/DeepSeek, `deepseek/deepseek-chat` tournait à `temperature=0.0` (tout en présentant 1 tour parallèle et 1 arrêt vide sur 3 runs) et `bonsai-2:4b` utilisait la température par défaut d'Ollama. Dans la campagne complémentaire de 45 runs sur OpenRouter comparant directement `T=0.0` et `T=0.7` sur `gpt-5.4-nano`, `claude-haiku-5.5` et `gemini-3.8-flash`, **45/45** runs ont réussi dans l'ordre strict — confirmant qu'un contexte MCP structuré absorbe `T=0.7` sur les petits modèles récents, mais que `T=0.0` seul ne garantit pas le déterminisme côté cloud.

## 7. Pour qui, et comment l'essayer

| Vous êtes                                                                           | À utiliser pour                                                                                       |
| :---------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------- |
| Développeur sur un IDE ou agent de code dont l'hôte n'a pas de chargement paresseux | Garder les serveurs quotidiens chargés, découvrir le reste à la demande (non vérifié en boucle d'IDE) |
| Ingénieur qui construit des agents sur modèles locaux ou API économiques            | Découverte progressive + skills + récupération d'erreur dans la boucle d'agent                        |
| Backend ciblant Anthropic ou OpenAI en natif                                        | L'adaptateur SDK qui émet leurs payloads `defer_loading` depuis votre catalogue MCP                   |

```bash
git clone https://github.com/tayier-ai/tool-search-codemode-mcp
cd tool-search-codemode-mcp
pip install -e .
pytest tests -q
mcp-tool-search init --target . --client all --command python
mcp-tool-search ping
```

```python
from canal_sdk_cli.sdk import ToolSearchCodeModeSdk

sdk = ToolSearchCodeModeSdk(enforce_skill_read=True)
hits = sdk.search_tools("invoice payment status", limit=3)
payload = sdk.build_native_tool_search_payload(mcp_tools, provider="anthropic")
```

Pour rejouer l'expérience (Ollama avec `bonsai-2:4b` et une clé OpenRouter requis) : `python benchmarks/harness/run_final_validation_3x.py`.

## 8. Où tout vérifier (Index Complet des Dépôts et Rapports)

### Dépôts & Release

- **Dépôt Logiciel (Code, `20 passed` autonome / `35 passed` monorepo `v1.3.2`, SDK, CLI) :** https://github.com/tayier-ai/tool-search-codemode-mcp
- **GitHub Release `v1.3.2` (paquet `.whl`) :** https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.2
- **Dépôt Étude de Cas (Rapports, Tableaux, Diagrammes, JSON bruts) :** https://github.com/tayier-ai/mcp-tool-search-engineering-case-study

### Tableaux Consolidés, Données JSON Brutes & Scripts (`90` Exécutions LLM)

- **Tableaux Comparatifs Consolidés (`Table A` à `Table G`) :** [`benchmarks/comparison-tables.md`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md)
- **Les 9 Fichiers JSON Bruts Non Modifiés :** [`benchmarks/raw-data/`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/tree/main/benchmarks/raw-data) (`78` runs principaux sur 25 outils incluant la campagne température de `45` runs, `+ 1` pré-test isolé `qwen2.5:1.5b` Config C, `+ 12` tentatives sur 411 vrais outils = `91` entrées enregistrées)
- **Scripts de Banc d'Essai & Diagrammes :**
  - Campagne `3x` Bonsai 4B / DeepSeek : [`run_final_validation_3x.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_final_validation_3x.py)
  - Campagne `45` runs OpenAI / Anthropic / Google + Température : [`run_openrouter_small_models_temp.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_openrouter_small_models_temp.py)
  - Banc d'essai flotte réelle `411` outils + vrai `stdio` : [`run_real_411_fleet_benchmark.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_real_411_fleet_benchmark.py)

### Les 8 Rapports Techniques Chronologiques

_(Note : le document interne `07` était un audit éditorial des versions précédentes et ne fait pas partie des rapports techniques.)_

1. [Rapport 01 — Genèse & Contexte Brut (2026-11-30)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-01.md)
2. [Rapport 02 — Sources Externes Vérifiées (2026-11-30)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-02.md)
3. [Rapport 03 — Baseline V1 sur Qwen 1.5B (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-03.md)
4. [Rapport 04 — Comparaison Multi-Modèles V1 : Qwen 1.5B vs Bonsai 4B vs DeepSeek (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-04.md)
5. [Rapport 05 — Observation Injection par Injection, Causes des Échecs & Corrections v1.3.0 (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-05.md)
6. [Rapport 06 — Validation Finale `3x` sur Bonsai 4B & DeepSeek Chat avec Skill Gate (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-06.md)
7. [Rapport 08 — Petits Modèles Cloud (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`) & Température `0.0` vs `0.7` (2026-12-03)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-08.md)
8. [Rapport 09 — Flotte Réelle `44` Serveurs / `411` Outils & Exécution `stdio` Directe (2026-12-04)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-09.md)

### Portfolio

- **Portfolio & Réalisations IA (MCP Tool Search Gateway, LLM Security Gateway, Déploiements IA Appliqués) :** https://www.tayier-ia.fr

---

**À propos de l'auteur :** Je suis **Tayier**, ingénieur IA appliquée / Forward Deployed AI Engineer spécialisé en systèmes LLM de production, orchestration MCP, évaluations et sécurité IA (Python/FastAPI, React/TypeScript, Docker, Ollama local et API multi-fournisseurs). Ouvert aux échanges techniques et aux opportunités Applied AI / Forward Deployed Engineer : [tayier-ia.fr](https://www.tayier-ia.fr) · [GitHub (@tayier-ai)](https://github.com/tayier-ai).

**Conclusion clé :** Des petits modèles locaux `4B` aux petits modèles cloud (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`), **la qualité de l'orchestration et du contexte fourni au modèle peut compter autant que la taille du modèle** — à condition de l'appuyer sur des contrôles déterministes et des benchmarks reproductibles.

*Transparence IA (`some_ai`) : des outils d'IA ont contribué à la rédaction, à la révision linguistique et à la traduction bilingue (EN/FR) de cet article ; la conception système, l'exécution technique, les tests et la validation de chaque métrique publiée sur les journaux JSON bruts restent entièrement sous ma responsabilité.*

Si vous l'essayez sur un autre hôte ou un autre modèle, ouvrez une issue et dites-moi où ça casse.
