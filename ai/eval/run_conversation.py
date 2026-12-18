#!/usr/bin/env python3
"""
Exécuteur de scénarios de conversation de test (ai/eval/scenarios/*.txt).
Lit les lignes au format `Prompt N : <message>` et les rejoue avec l'historique complet.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from ai.src.llm.client import LLMClient
from ai.src.orchestrator.ask_llm import PedagogicalOrchestratorLLM, _print_result

PROMPT_LINE_RE = re.compile(r"^Prompt\s+\d+\s*:\s*(.+)$", re.IGNORECASE)


def load_prompts(file_path: Path) -> List[str]:
    """Extrait les messages utilisateur depuis un fichier de conversation."""
    prompts: List[str] = []
    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = PROMPT_LINE_RE.match(line)
        prompts.append(match.group(1).strip() if match else line)
    return prompts


def main() -> None:
    parser = argparse.ArgumentParser(description="Rejoue un fichier de conversation test POPY")
    parser.add_argument("file", type=Path, help="Chemin vers le fichier .txt de conversation")
    parser.add_argument("--level", "-l", default="CE2", choices=["CP", "CE1", "CE2", "CM1", "CM2"])
    parser.add_argument("--provider", choices=["ollama", "mock"], default=None)
    parser.add_argument("--model", default=None, help="Modèle Ollama (ex: qwen2.5:14b)")
    args = parser.parse_args()

    prompts = load_prompts(args.file)
    client = LLMClient(provider=args.provider, model=args.model)
    orchestrator = PedagogicalOrchestratorLLM(llm_client=client)
    history = []

    print(f"\n🎬 Scénario : {args.file.name} [{client.provider} / {client.model} | niveau {args.level}]\n")
    for idx, user_msg in enumerate(prompts, start=1):
        print(f"👦 Prompt {idx} : {user_msg}")
        res = orchestrator.ask({
            "message": user_msg,
            "level": args.level,
            "history": history,
        })
        _print_result(res)
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": res["answer_text"]})


if __name__ == "__main__":
    main()
