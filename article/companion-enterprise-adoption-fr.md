---
title: "On ne supprime pas les hallucinations d'un LLM — voici comment les contenir sans réécrire votre système d'information"
published: false
description: "Pourquoi les gros packs de prompts/skills et la peur de casser le SI freinent l'adoption de l'IA en entreprise — et comment un Context Engineering MCP bien borné permet même à un modèle 4B ou nano d'opérer de façon fiable."
tags: ia, mcp, architecture, entreprise
---

> Je ne sous-estime ni ne surestime les LLM. On ne fait pas disparaître les hallucinations à la source — mais on peut les réduire et surtout **les empêcher de contaminer votre système métier**.

## 1. Pourquoi les équipes hésitent encore à mettre des agents IA en production

Dans les retours développeurs (`r/mcp`, `r/ClaudeCode`, `r/LocalLLM`, GitHub) comme dans les discussions d'adoption en entreprise, le frein vient rarement d'un manque de puissance des modèles. Il vient de quatre craintes très concrètes :

1. **L'explosion imprévisible des coûts tokens :** charger des dizaines de serveurs MCP ou de gros fichiers statiques dès le démarrage se paie à chaque tour. Dans son retour d'ingénierie (*Advanced tool use*, 24 nov. 2025 : https://www.anthropic.com/research/advanced-tool-use), Anthropic mesure par exemple 58 outils consommant environ **55K tokens** avant même la question (~77K tokens en chargement classique contre ~8,7K avec Tool Search), et le [serveur MCP officiel de GitHub](https://github.com/github/github-mcp-server) a dû découper son catalogue en `toolsets` configurables pour éviter de saturer les sessions.
2. **Le piège des gros packs de prompts et de Skills :** empiler un `CLAUDE.md` de 300–500 lignes et des dizaines de fichiers `SKILL.md` dès le tour 1 provoque l'effet inverse (*Context Rot*) : le bruit statique noie les consignes utiles, casse le *prompt caching* à chaque retouche et **augmente** les risques d'hallucination.
3. **La peur d'une erreur hors contexte :** dès qu'un agent ne fait plus que discuter mais déclenche des actions, les équipes craignent qu'il devine un mauvais paramètre ou agisse sur le mauvais environnement.
4. **La peur de tout réécrire :** beaucoup d'organisations pensent devoir refondre leurs ERP, CRM ou API internes avant de pouvoir brancher l'IA.

## 2. Posture réaliste : réduire et isoler l'hallucination, pas promettre le « zéro absolu »

Promettre « zéro hallucination » avec un modèle probabiliste n'est pas crédible : même à `temperature = 0.0`, un modèle peut se tromper.

Le vrai objectif d'ingénierie est double :
- **Réduire l'hallucination en amont :** ne plus aveugler le modèle avec 50 fichiers et 100 schémas inutiles. Appliquer le **principe du moindre privilège dans le contexte** : n'exposer qu'un index compact et ne charger les règles d'un outil qu'au moment où il est demandé.
- **Contenir l'hallucination à la frontière :** ne jamais laisser le texte libre du LLM toucher directement une base de données ou calculer des règles métier. La validation, les droits et l'exécution restent dans votre code déterministe existant, derrière des contrats MCP typés.

Si le modèle se trompe de nom d'outil ou d'argument, l'erreur s'arrête sur le sas de validation et reçoit une suggestion structurée : elle ne contamine jamais le cœur du système.

## 3. Réutiliser l'existant sans casser votre SI

Pas besoin de jeter les systèmes déjà développés : vous encapsulez vos capacités métier existantes derrière des **outils MCP bornés** :

```text
Utilisateur (1 phrase simple en langage naturel brut)
   │
   ▼
Petit modèle local ou cloud (interprète l'intention ; aucun accès direct BDD/SI)
   │
   ▼  Frontière de Contexte MCP (moindre privilège)
┌────────────────────────────────────────────────────────────────┐
│ 1. Annuaire compact + recherche à la demande (discover)        │
│ 2. Règles métier chargées uniquement si utiles (read_skill)    │
│ 3. Guidage explicite de l'étape suivante (next_action)         │
│ 4. Récupération structurée sur erreur (TOOL_NOT_FOUND_RECOVERY)│
└────────────────────────────────────────────────────────────────┘
   │
   ▼
Systèmes Métiers Déterministes Existants (API, SQL, ERP, Règles)
```

Côté utilisateur final, le bénéfice est direct : plus besoin d'être expert en *prompt engineering* ni de rédiger des consignes structurées de 30 lignes à chaque requête. Une phrase brute suffit ; c'est l'architecture qui injecte le bon cadre au bon tour.

## 4. Ce que 78 exécutions réelles ont montré (du 1.5B local aux petits modèles cloud)

Pour vérifier si cette approche tient sans payer un modèle géant sur chaque tâche simple, j'ai testé ma passerelle open source (**[`tool-search-codemode-mcp` v1.3.1](https://github.com/tayier-ai/tool-search-codemode-mcp)**, campagne de benchmark `v1.3.0`) sur **6 LLM (`78` exécutions enregistrées)** avec un catalogue synthétique de 25 outils et une cible déterministe `BenchProxy` (`INV-2026-042` → `PAID`).

*(Étude technique complète et données brutes : [Dépôt Case Study](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study).)*

| Gamme de modèle testée | Résultat avec contexte MCP borné | Enseignement concret pour l'entreprise |
| :--- | :--- | :--- |
| **`qwen2.5:1.5b`** (local CPU) | Échec en `v1.0` ; **récupère le `1-hop`** après ajout de `next_action` ; **échoue en `2-hop` Skills** | Plancher de capacité réel : à `1.5B`, le modèle hallucine encore une réponse texte sur les chaînes à 2 sauts |
| **`bonsai-2:4b`** (local `100% CPU`) | **9 / 9 (`100 %`)** en direct (`A`), passerelle (`C`) et Skills strict `1→2→3` (`D`) | **Un modèle `4B` local** (données gardées sur site) sait déjà piloter des outils depuis du langage naturel brut |
| **`deepseek/deepseek-chat`** (`T=0.0`) | **3/3** en `A` et `C` ; **1/3** en `D` (`1` appel parallèle intra-tour, `1` arrêt vide API) | Preuve que **`temperature = 0.0` seul ne suffit pas** : il faut des verrous par tour côté code |
| **`openai/gpt-5.4-nano`**, **`anthropic/claude-haiku-5.5`**, **`google/gemini-3.8-flash`** (`45` runs) | **45 / 45 (`100 %`)** dans l'ordre strict `1→2→3` à **`T=0.0` et `T=0.7`**, `0` erreur déclenchée | Les petits modèles cloud économiques pilotent proprement des workflows MCP cadrés, en réservant les gros modèles aux raisonnements complexes |

## 5. Limites à garder en tête

1. **Chaque modèle à sa place :** un modèle `4B` ou `nano`/`haiku`/`flash` brille pour router des outils dans un cadre strict, pas pour remplacer un grand modèle sur de la synthèse ou de l'architecture ouverte.
2. **Latence vs tokens à petite échelle :** sur 25 outils, la passerelle réduit l'Injection 1 de 21 à 60 %, mais l'aller-retour supplémentaire (`discover → invoke`) reste légèrement plus lent que le chargement direct ; le ROI vise des catalogues plus larges (`50–200+` outils) ou la gouvernance par Skills.
3. **L'AST ne remplace pas Docker :** en Code Mode (`code_mode_execute`), la validation AST bloque `import`/`open`/`eval` en processus, mais du code multi-tenant non fiable exige une isolation conteneur (Docker/seccomp/gVisor).
4. **Si vous êtes déjà sur une pile cloud unique :** Antigravity propose le chargement paresseux natif ([docs](https://antigravity.google/docs/mcp)), Anthropic `defer_loading` ([article](https://www.anthropic.com/research/advanced-tool-use)), et OpenAI `tool_search` sur `gpt-5.4+` ([docs](https://developers.openai.com/api/docs/guides/tools-tool-search/)). Utilisez le natif quand il couvre votre besoin ; utilisez une passerelle quand vous mixez modèles locaux, multi-fournisseurs ou Skills à la demande.

## 6. Vérifier le code, les 8 rapports et les données brutes

- **Passerelle Open-Source (`v1.3.1` + `.whl`) :** https://github.com/tayier-ai/tool-search-codemode-mcp · [Release `v1.3.1`](https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.1)
- **Étude Technique Complète (`8` Rapports, Tables A–G, `9` JSON bruts, `5` Diagrammes) :** https://github.com/tayier-ai/mcp-tool-search-engineering-case-study · [Tableaux Comparatifs](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md)
- **Auteur & Portfolio :** **Tayier** — Applied AI & Forward Deployed Engineer · [www.tayier-ia.fr](https://www.tayier-ia.fr) · [GitHub (@tayier-ai)](https://github.com/tayier-ai)
