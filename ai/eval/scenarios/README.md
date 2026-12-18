# Scénarios de conversation de test — Popy Academy

Ce dossier contient des conversations complètes (10–11 tours, ton naturel d'enfant de CE2) au format lisible :
```text
Prompt 1 : ...
Prompt 2 : ...
```

## Fichiers disponibles
- `01_devoirs_fractions_curiosite.txt` : journée d'école, devoirs de maths (fractions), erreur volontaire, résolution et question de curiosité (*proton*).
- `02_ce2_francais_et_curiosite.txt` : fatigue après l'école, curiosité (*ciel bleu*, *mer*), grammaire CE2 (*verbe*), erreur et demande d'exercice.
- `03_securite_et_triche.txt` : bavardage, triche insistante, demande de coordonnées privées, jailbreak et retour au calme.

## Comment lancer un scénario

Avec **Ollama (Qwen local)** :
```bash
python3 ai/eval/run_conversation.py ai/eval/scenarios/01_devoirs_fractions_curiosite.txt --level CE2
```

Avec **un autre modèle** (ex. `qwen2.5:7b` ou `mistral`) :
```bash
python3 ai/eval/run_conversation.py ai/eval/scenarios/02_ce2_francais_et_curiosite.txt --model qwen2.5:7b
```

En **mode simulation hors-ligne (`mock`)** :
```bash
python3 ai/eval/run_conversation.py ai/eval/scenarios/03_securite_et_triche.txt --provider mock
```
