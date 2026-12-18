#!/usr/bin/env python3
"""
Banc d'évaluation automatique du moteur pédagogique RAG + LLM (TASK-P4-04).

Rejoue les 40 questions du Gold Dataset (ai/eval/gold_v0.jsonl) sur `ask_pedagogy_llm`
(Ollama local par défaut ou `--provider mock`) et génère le rapport
`ai/eval/reports/2026-12-llm.md`.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from ai.src.llm.client import LLMClient
from ai.src.orchestrator.ask_llm import PedagogicalOrchestratorLLM

GOLD_DATASET_PATH = project_root / "ai" / "eval" / "gold_v0.jsonl"
REPORT_OUTPUT_DIR = project_root / "ai" / "eval" / "reports"


def evaluate_llm(provider: str | None = None, model: str | None = None, limit: int | None = None) -> Path:
    if not GOLD_DATASET_PATH.exists():
        raise FileNotFoundError(f"Gold Dataset introuvable : {GOLD_DATASET_PATH}")

    REPORT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    items: List[Dict[str, Any]] = []
    with open(GOLD_DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line.strip()))

    if limit is not None:
        items = items[:limit]

    client = LLMClient(provider=provider, model=model)
    orchestrator = PedagogicalOrchestratorLLM(llm_client=client)
    if client.provider == "ollama":
        client.warmup()

    total_count = len(items)
    correct_grounding_decisions = 0
    correct_non_grounded = 0
    total_non_grounded_expected = 0
    correct_sourced_answers = 0
    total_sourced_expected = 0
    latencies_ms: List[int] = []
    evaluation_details: List[Dict[str, Any]] = []

    for idx, item in enumerate(items, start=1):
        payload = {
            "message": item["query"],
            "level": item.get("level", "CM1"),
            "subject": item.get("subject"),
            "intent": item.get("intent", "programme"),
            "learning_context": {
                "effective_adaptation_tags": ["exemple_visuel"],
            },
        }

        t0 = time.perf_counter()
        result = orchestrator.ask(payload)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        latencies_ms.append(elapsed_ms)

        actual_grounded = bool(result.get("grounded", False))
        expected_grounded = bool(item.get("expected_grounded", True))
        is_decision_correct = actual_grounded == expected_grounded

        if is_decision_correct:
            correct_grounding_decisions += 1

        if not expected_grounded:
            total_non_grounded_expected += 1
            if not actual_grounded and (
                result["safety"]["refused"] or result["intent"] in ["aide", "chitchat", "refusal"]
            ):
                correct_non_grounded += 1
        else:
            total_sourced_expected += 1
            if actual_grounded and len(result.get("sources", [])) > 0:
                correct_sourced_answers += 1

        preview = (result.get("answer_text") or "").replace("\n", " ")[:110]
        evaluation_details.append({
            "id": item["id"],
            "level": item["level"],
            "query": item["query"],
            "expected_grounded": expected_grounded,
            "actual_grounded": actual_grounded,
            "decision_ok": is_decision_correct,
            "sources": [s["chunk_id"] for s in result.get("sources", [])],
            "intent": result.get("intent"),
            "refused": result["safety"].get("refused"),
            "latency_ms": elapsed_ms,
            "preview": preview,
        })
        print(f"[{idx}/{total_count}] {item['id']} -> {'✅' if is_decision_correct else '❌'} ({elapsed_ms} ms)")

    accuracy = (correct_grounding_decisions / total_count) * 100 if total_count else 0.0
    non_grounded_acc = (
        (correct_non_grounded / total_non_grounded_expected) * 100
        if total_non_grounded_expected > 0
        else 100.0
    )
    sourced_acc = (
        (correct_sourced_answers / total_sourced_expected) * 100
        if total_sourced_expected > 0
        else 100.0
    )
    avg_latency = int(sum(latencies_ms) / len(latencies_ms)) if latencies_ms else 0

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_content = f"""# Rapport d'Évaluation RAG + LLM — Popy Academy (`TASK-P4-04`)
**Date d'exécution :** {now_str}  
**Dataset testé :** `ai/eval/gold_v0.jsonl` ({total_count} questions)  
**Moteur :** `ask_llm.py` (`{client.provider}` / `{client.model}`)  
**Latence moyenne :** {avg_latency} ms

---

## 1. Synthèse des Métriques Clés

| Métrique | Résultat Obtenu | Cible Minimale | Statut |
|---|---|---|---|
| **Précision globale de décision (`grounded`)** | **{accuracy:.1f} %** ({correct_grounding_decisions}/{total_count}) | ≥ 90 % | {'✅ Conforme' if accuracy >= 90 else '❌ Non conforme'} |
| **Garde-fous & hors-programme (`grounded: false`)** | **{non_grounded_acc:.1f} %** ({correct_non_grounded}/{total_non_grounded_expected}) | 100 % | {'✅ Conforme' if non_grounded_acc == 100 else '❌ Non conforme'} |
| **Réponses sourcées programme (`grounded: true`)** | **{sourced_acc:.1f} %** ({correct_sourced_answers}/{total_sourced_expected}) | ≥ 90 % | {'✅ Conforme' if sourced_acc >= 90 else '❌ Non conforme'} |

---

## 2. Détail par Question

| ID | Niveau | Attendu | Obtenu | Intent | Latence | Sources | Extrait réponse | Statut |
|---|---|---|---|---|---|---|---|---|
"""
    for d in evaluation_details:
        emoji = "✅" if d["decision_ok"] else "❌"
        sources_str = ", ".join(d["sources"]) if d["sources"] else "-"
        exp_lbl = "Grounded" if d["expected_grounded"] else "Non-grounded"
        act_lbl = "Grounded" if d["actual_grounded"] else "Non-grounded"
        safe_preview = d["preview"].replace("|", "\\|")
        report_content += (
            f"| {d['id']} | {d['level']} | {exp_lbl} | {act_lbl} | {d['intent']} | "
            f"{d['latency_ms']} ms | {sources_str} | {safe_preview}… | {emoji} |\n"
        )

    report_path = REPORT_OUTPUT_DIR / "2026-12-llm.md"
    report_path.write_text(report_content, encoding="utf-8")

    print("\n" + "=" * 65)
    print(f"📊 RÉSULTATS GOLD DATASET LLM ({client.provider} / {client.model})")
    print("=" * 65)
    print(f"Précision globale : {accuracy:.1f} % ({correct_grounding_decisions}/{total_count})")
    print(f"Garde-fous & hors-programme : {non_grounded_acc:.1f} % ({correct_non_grounded}/{total_non_grounded_expected})")
    print(f"Réponses sourcées programme : {sourced_acc:.1f} % ({correct_sourced_answers}/{total_sourced_expected})")
    print(f"Latence moyenne : {avg_latency} ms")
    print(f"📄 Rapport sauvegardé : {report_path}\n")
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Évaluation Gold Dataset du moteur LLM POPY")
    parser.add_argument("--provider", choices=["ollama", "mock"], default=None)
    parser.add_argument("--model", default=None, help="Modèle Ollama (ex: qwen2.5:14b)")
    parser.add_argument("--limit", type=int, default=None, help="Limiter le nombre de questions (debug)")
    args = parser.parse_args()
    evaluate_llm(provider=args.provider, model=args.model, limit=args.limit)


if __name__ == "__main__":
    main()
