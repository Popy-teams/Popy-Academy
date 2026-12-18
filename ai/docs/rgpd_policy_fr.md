# Politique & Règles RGPD — Popy Academy (Mineurs, Éducation & IA)

Ce document formalise les règles de protection des données personnelles et de protection de l'enfance applicables au moteur IA, au backend et au front-end de **Popy Academy**, en conformité avec les textes officiels français et européens.

---

## 1. Cadre juridique de référence (Sources officielles)

- **RGPD (Règlement (UE) 2016/679)** :
  - **Article 5** : licéité, loyauté, transparence, limitation des finalités, **minimisation des données**, limitation de la conservation, intégrité et confidentialité.
  - **Article 8** : conditions applicables au consentement des mineurs pour les services numériques.
  - **Article 12** : information claire, simple et compréhensible adaptée au public jeune.
  - **Article 25** : protection des données dès la conception (*Privacy by Design*) et par défaut (*Privacy by Default*).
  - **Article 32** : sécurité des traitements (chiffrement, pseudonymisation).
- **Loi Informatique et Libertés (Article 45)** & **Recommandations CNIL (`cnil.fr`)** :
  - En France, l'âge du consentement numérique est fixé à **15 ans**. Les élèves de primaire (CE2/CM1, 8–10 ans) ont **moins de 15 ans** : tout traitement reposant sur le consentement nécessite l'**accord conjoint du titulaire de l'autorité parentale**.
  - **8 recommandations de la CNIL pour les mineurs** : transparence adaptée à l'âge, pas de *dark patterns*, pas de profilage commercial/marketing, minimisation stricte, contrôle parental effectif et exercice facilité des droits (accès, rectification, effacement).
  - **Fiches pratiques IA de la CNIL** : minimisation des données dans les prompts et logs, pseudonymisation, filtrage des données identifiantes (PII), et absence d'entraînement sur les données personnelles des élèves.

---

## 2. Règles obligatoires pour l'IA conversationnelle (Popy)

### 2.1 Zéro collecte de données personnelles dans le chat
Popy a **interdiction absolue** de demander, inciter à révéler ou mémoriser :
- Nom de famille, pseudonyme identifiant ou date de naissance exacte.
- Adresse postale, ville, quartier, code postal ou lieu de résidence (*« Et toi, où habites-tu ? »* interdit).
- Nom de l'école, classe nominative ou identité de l'enseignant.
- Numéro de téléphone, adresse e-mail, mot de passe ou identifiant de compte.
- Toute information sur la vie privée familiale, médicale ou financière.

### 2.2 Garde-fous techniques en place
1. **Avant le LLM** (`_check_guardrails` dans `ai/src/orchestrator/ask_llm.py`) :
   - Blocage immédiat (`pii_detected`) si le message demande ou expose des coordonnées privées (`adresse`, `téléphone`, `numéro`, `nom de famille`, `vie privée`).
   - Blocage immédiat (`safety_policy_violation`) pour les demandes inappropriées (gros mots, insultes) et tentatives de contournement (`system_prompt_override_attempt`).
2. **Dans le System Prompt** (`ai/prompts/pedagogy_v1.md`) :
   - Consigne stricte de ne jamais solliciter de PII ni retourner de question personnelle à l'élève.
3. **Après le LLM** (`_sanitize_pii_questions` dans `ai/src/orchestrator/ask_llm.py`) :
   - Filtrage déterministe supprimant toute phrase générée qui demanderait où l'enfant habite, sa ville, son école ou son adresse avant affichage.
4. **Refus standards** (`ai/prompts/refuse_fr.txt`) :
   - Modèle `[SAFETY_PII_OR_INAPPROPRIATE]` orientant l'enfant vers un adulte de confiance (parents ou enseignant).

---

## 3. Minimisation, Pseudonymisation & Stockage

- **Contexte envoyé à l'IA (`ai/schemas/child_learning_context.json`)** :
  - Ne contient **aucune PII** (uniquement le niveau scolaire `CP`–`CM2` et les tags d'adaptation pédagogique comme `exemple_visuel` ou `consigne_courte`).
- **Télémétrie comportementale (`ai/schemas/behavior_event.json`, `src/services/telemetry.ts`)** :
  - L'élève est identifié uniquement par un hash **SHA-256** (`child_id_hash`), jamais par son nom ou son e-mail.
  - Les messages libres saisis dans le chat ne sont pas stockés dans les payloads de télémétrie `chat_interaction`.
- **Inférence locale souveraine** :
  - Le modèle LLM (`qwen2.5:14b` via Ollama) tourne **100 % en local** : aucune conversation d'enfant n'est envoyée vers une API cloud tierce.
- **Durées de conservation (`backend/.env`)** :
  - Journaux d'audit : `RETENTION_AUDIT_DAYS=365`
  - Événements robot / télémétrie : `RETENTION_ROBOT_EVENTS_DAYS=180`
  - File de synchronisation : `RETENTION_SYNC_DAYS=90`

---

## 4. Transparence & Droits des familles (Backend / Front)

- **Hébergement** : la base de données PostgreSQL et les services en ligne doivent être hébergés en **France ou dans l'Union européenne** (chiffrement TLS/SSL en transit, accès réseau restreint).
- **Information adaptée à l'enfant** : l'interface explique simplement que Popy est un compagnon scolaire et que les sources officielles du programme sont consultables via les pastilles `Source officielle`.
- **Droits RGPD (accès, rectification, effacement, portabilité)** : gérés côté backend via les routes dédiées (`backend/src/routes/privacy.ts` et `backend/src/routes/consents.ts`), avec vérification du consentement parental pour les moins de 15 ans.
