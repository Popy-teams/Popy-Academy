# Suivi IA & Données — Popy Academy (AI & Data Tracker)

> **Document de suivi opérationnel** — Aligné sur `PLAN_IA_SONIA_PIERRE_ALEXIS.md` et `RoadmapDatesAnonymePopy.pdf`.  
> **Légende :** `[ ]` À faire · `[-]` En cours · `[x]` Livré & Validé · `[!]` Bloqué

---

## Synthèse Roadmap Accélérée

| Phase | Dates | Thème | Statut |
|---|---|---|---|
| **Phase 1** | Ven 6 nov. – Ven 13 nov. | **Fondations et Contrats** | **[x] Livré** |
| **Phase 2** | Ven 13 nov. – Ven 20 nov. | Matière première & Infra | **[x] Livré** |
| **Phase 3** | Ven 20 nov. – Ven 27 nov. | Moteur de recherche « à vide » (Stub) | **[x] Livré** |
| **Phase 4** | Ven 27 nov. – Ven 4 déc. | Injection de l'Intelligence (LLM) | **[x] Livré** |
| **Phase 5** | Ven 4 déc. – Ven 11 déc. | Intégration Finale (Chat & Events) | **[x] Livré** |

---

## Phase 1 : Fondations et Contrats (Semaine 1 : 6 nov. – 13 nov.)

### Livrables communs & NLP / RAG / Données (Sonia)
- [x] **Arborescence `ai/`** conforme au §8 du plan (`schemas/`, `prompts/`, `eval/`, `src/`, `datasets/`, `models/`, `etl/`).
- [x] **Figer les schémas JSON** dans `ai/schemas/` :
  - [x] `behavior_event.json` (v1.2 — événement comportemental et télémétrie RAG).
  - [x] `official_chunk.json` (contrat extrait BO / Éduscol).
  - [x] `popy_content.json` (contrat contenu & exercices ancrés).
  - [x] `child_learning_context.json` (contexte enfant minimisé, zéro PII).
  - [x] `pedagogy_query.json` (payload requête `POST /pedagogy/ask`).
  - [x] `grounded_answer.json` (réponse moteur sourcée `grounded: true/false`).
- [x] **Refus standards anti-hallucination** :
  - [x] `ai/prompts/refuse_fr.txt` (modèles de refus pour hors programme, absence de source, aide sans triche, sécurité, jailbreak).
  - [x] `ai/docs/intents.md` (table de décision des intentions et règles de routage).
- [x] **Jeu de test Gold Dataset** :
  - [x] `ai/eval/gold_v0.jsonl` (40 questions annotées couvrant le programme CM1 maths / fractions, CE2 français, aide aux devoirs et pièges hors-programme).

---

## Phase 2 : Matière Première et Infra (Semaine 2 : 13 nov. – 20 nov.)
- [x] **Sources v1 cadrées** : [ai/docs/sources_v1.md](ai/docs/sources_v1.md) (Éduscol BO n°31, URLs vérifiées, licence Etalab, stratégie versioning et procédure de veille).
- [x] **Pipeline ETL d'extraction & découpage** : [ai/etl/official_to_chunks.py](ai/etl/official_to_chunks.py) (script avec validation automatique de schéma).
- [x] **Dataset officiel v0 produit** : [ai/datasets/ds-rag-official/chunks_v0.jsonl](ai/datasets/ds-rag-official/chunks_v0.jsonl) (20 chunks structurés CM1 fractions/décimaux + CE2) et sa [CARD.md](ai/datasets/ds-rag-official/CARD.md).
- [x] **Moteur de recherche textuelle v1** : [ai/src/retrieve/search_official.py](ai/src/retrieve/search_official.py) (scoring pondéré, stemmer français, filtrage strict par niveau et discipline).
- [x] **Tests unitaires de retrieval (10/10 assertions passées)** : [ai/tests/test_retrieve_official.py](ai/tests/test_retrieve_official.py) (validation des hits CM1/CE2, filtrage par niveau et blocage anti-hallucination à 0 hit).
- [x] **Création des modèles Prisma & tables PostgreSQL** : `official_chunks` et `behavior_events` dans [backend/prisma/schema.prisma](backend/prisma/schema.prisma).
- [x] **Migration SQL avec index plein-texte `tsvector`** : [backend/prisma/migrations/20261113123000_ai_official_chunks_and_behavior_events/migration.sql](backend/prisma/migrations/20261113123000_ai_official_chunks_and_behavior_events/migration.sql) (indexation GIN en français).
- [x] **Génération du seed SQL d'insertion** : [ai/etl/generate_sql_seed.py](ai/etl/generate_sql_seed.py) -> [backend/prisma/seed_official_chunks.sql](backend/prisma/seed_official_chunks.sql) (20 chunks prêts à être injectés dans PostgreSQL).

---

## Phase 3 : Moteur de recherche « à vide » (Semaine 3 : 20 nov. – 27 nov.)
- [x] **Banque d'exercices POPY ancrés (Base B)** : [ai/datasets/ds-popy-contents/contents_v0.jsonl](ai/datasets/ds-popy-contents/contents_v0.jsonl) (15 exercices réels CM1/CE2 conformes à `popy_content.json`) et sa [CARD.md](ai/datasets/ds-popy-contents/CARD.md).
- [x] **Sélecteur d'activités adaptatif** : [ai/src/retrieve/retrieve_contents.py](ai/src/retrieve/retrieve_contents.py) (sélection par compétence et priorisation des adaptations visuelles).
- [x] **Orchestrateur RAG Bouchon (Stub sans LLM)** : [ai/src/orchestrator/ask_stub.py](ai/src/orchestrator/ask_stub.py) (assemblage de `GroundedAnswer` sourcé et déclenchement des refus standards).
- [x] **Banc d'évaluation automatique Gold Dataset** : [ai/eval/run_stub.py](ai/eval/run_stub.py) et rapport [ai/eval/reports/2026-11-stub.md](ai/eval/reports/2026-11-stub.md) (**100 % de précision sur les 40 questions** : 27/27 réponses sourcées et 13/13 refus conformes).

---

## Phase 4 : Injection de l'Intelligence (Semaine 4 : 27 nov. – 4 déc.)
- [x] **System Prompt anti-hallucination & conversationnel** : [ai/prompts/pedagogy_v1.md](ai/prompts/pedagogy_v1.md) (ton CE2/CM1, vulgarisation curiosité, méthode socratique, gestion d'erreur).
- [x] **Flux de session formalisé** : [ai/docs/conversation_flow.md](ai/docs/conversation_flow.md) (multi-devoirs + escalade en 4 paliers en cas de blocage).
- [x] **Client LLM local + Mock** : [ai/src/llm/client.py](ai/src/llm/client.py) (Ollama local `qwen2.5:14b` / `7b`, streaming, `keep_alive`, `warmup_async`, bascule `mock`).
- [x] **Orchestrateur RAG + LLM** : [ai/src/orchestrator/ask_llm.py](ai/src/orchestrator/ask_llm.py) (garde-fous, anti-fuite devoirs, mode `--chat` et `--stdin --json`).
- [x] **Évaluation Gold Dataset LLM (100 % obtenu)** : [ai/eval/run_llm.py](ai/eval/run_llm.py) et rapport [ai/eval/reports/2026-12-llm.md](ai/eval/reports/2026-12-llm.md) (**40/40** : 27/27 sourcées, 13/13 garde-fous & hors-programme).
- [x] **Route API Fastify `POST /pedagogy/ask`** : [backend/src/routes/pedagogy.ts](backend/src/routes/pedagogy.ts) enregistrée dans [backend/src/app.ts](backend/src/app.ts).

---

## Phase 5 : Intégration Finale (Semaine 5 : 4 déc. – 11 déc.)
- [x] **Chat React branché sur `POST /pedagogy/ask`** : [src/lib/api-client.ts](src/lib/api-client.ts) + [src/interfaces/ChildInterface.tsx](src/interfaces/ChildInterface.tsx) (historique, auto-scroll, export `.txt`).
- [x] **Citations officielles UI** : [src/components/chat/SourceCitations.tsx](src/components/chat/SourceCitations.tsx) (pastille « Source officielle » cliquable avec `source_ref` et `chunk_id`).
- [x] **Télémétrie `BehaviorEvents` réels** : [src/services/telemetry.ts](src/services/telemetry.ts) + endpoints `POST /pedagogy/events` et `GET /pedagogy/events` dans [backend/src/routes/pedagogy.ts](backend/src/routes/pedagogy.ts).
- [x] **Comportement de secours hors-ligne** : fallback local dans `ChildInterface.tsx` + mise en file locale des événements (`local_buffer`) et resynchronisation automatique.

