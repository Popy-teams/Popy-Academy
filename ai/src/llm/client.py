#!/usr/bin/env python3
"""
Interface client LLM pour Popy Academy (TASK-P4-02).

Supporte :
- Mode `mock` : simulation déterministe hors-ligne pour les tests unitaires / CI.
- Mode `ollama` : inférence locale via l'API HTTP Ollama (http://localhost:11434),
  compatible avec Qwen 2.5 (qwen2.5:14b / 7b), Mistral (mistral), Gemma 2 (gemma2:9b), etc.

Configuration via variables d'environnement :
- POPY_LLM_PROVIDER : "ollama" (défaut) ou "mock"
- POPY_LLM_MODEL    : ex. "qwen2.5:14b" (défaut), "mistral", "gemma2:9b"
- OLLAMA_BASE_URL   : défaut "http://localhost:11434"
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


DEFAULT_PROVIDER = "ollama"
DEFAULT_OLLAMA_MODEL = "qwen2.5:14b"
DEFAULT_OLLAMA_URL = "http://localhost:11434"


class LLMClientError(RuntimeError):
    """Erreur levée lors d'un appel LLM infructueux."""


@dataclass
class LLMResponse:
    """Réponse normalisée d'un appel LLM."""

    text: str
    model: str
    provider: str
    latency_ms: Optional[int] = None
    raw: Optional[Dict[str, Any]] = None


class LLMClient:
    """Connecteur LLM unifié avec bascule transparente Mock <-> Ollama local."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: int = 60,
    ) -> None:
        self.provider = (provider or os.getenv("POPY_LLM_PROVIDER", DEFAULT_PROVIDER)).strip().lower()
        self.model = (model or os.getenv("POPY_LLM_MODEL", DEFAULT_OLLAMA_MODEL)).strip()
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL)).rstrip("/")
        self.timeout_seconds = timeout_seconds

        if self.provider not in {"mock", "ollama"}:
            raise ValueError(f"Fournisseur LLM non supporté : '{self.provider}'. Utilisez 'ollama' ou 'mock'.")

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        temperature: float = 0.2,
        max_tokens: int = 512,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> LLMResponse:
        """Génère une réponse textuelle (avec streaming optionnel via `on_token`)."""
        if self.provider == "mock":
            res = self._generate_mock(system_prompt=system_prompt, user_prompt=user_prompt)
            if on_token is not None:
                on_token(res.text)
            return res

        return self._generate_ollama(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            history=history,
            temperature=temperature,
            max_tokens=max_tokens,
            on_token=on_token,
        )

    def is_available(self) -> bool:
        """Vérifie si le moteur LLM configuré est joignable."""
        if self.provider == "mock":
            return True
        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def warmup(self) -> None:
        """Pré-charge le modèle en mémoire Ollama et le garde actif 30 minutes."""
        if self.provider != "ollama":
            return
        payload = {"model": self.model, "prompt": "", "keep_alive": "30m", "stream": False}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                pass
        except Exception:
            pass

    def warmup_async(self) -> None:
        """Lance le pré-chargement du modèle en arrière-plan sans bloquer."""
        if self.provider != "ollama":
            return
        thread = threading.Thread(target=self.warmup, daemon=True)
        thread.start()

    def _generate_mock(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Mode simulation déterministe pour tests hors-ligne."""
        has_official_sources = "[SOURCES_OFFICIELLES]" in user_prompt and "AUCUNE" not in user_prompt
        if has_official_sources:
            text = (
                "Bonjour ! D'après ton programme officiel, voici l'explication simple de cette notion. "
                "Prends le temps de bien lire l'exemple, et dis-moi si tu veux t'entraîner !"
            )
        else:
            text = (
                "Quelle super question de curiosité ! Même si ce n'est pas au programme de ta classe pour le moment, "
                "je peux t'expliquer simplement : c'est comme une petite brique du monde qui nous entoure !"
            )
        return LLMResponse(
            text=text,
            model=f"mock ({self.model})",
            provider="mock",
            latency_ms=1,
            raw={"mock": True},
        )

    def _generate_ollama(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict[str, str]]],
        temperature: float,
        max_tokens: int,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> LLMResponse:
        """Appelle l'endpoint local /api/chat d'Ollama (en streaming si `on_token` est fourni)."""
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if history:
            for msg in history:
                role = msg.get("role")
                content = msg.get("content")
                if role in {"user", "assistant"} and content:
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_prompt})

        use_stream = on_token is not None
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": use_stream,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                if not use_stream:
                    body = json.loads(resp.read().decode("utf-8"))
                    message_obj = body.get("message") or {}
                    content = (message_obj.get("content") or "").strip()
                else:
                    chunks: List[str] = []
                    body = {}
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line:
                            continue
                        part = json.loads(line)
                        chunk = (part.get("message") or {}).get("content") or ""
                        if chunk:
                            chunks.append(chunk)
                            on_token(chunk)
                        if part.get("done"):
                            body = part
                    content = "".join(chunks).strip()
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="ignore")
            raise LLMClientError(
                f"Erreur HTTP Ollama ({err.code}) pour le modèle '{self.model}': {detail}"
            ) from err
        except urllib.error.URLError as err:
            raise LLMClientError(
                f"Impossible de joindre Ollama sur {self.base_url}. "
                "Vérifiez qu'Ollama est lancé (`ollama serve`) et que le modèle est téléchargé "
                f"(`ollama pull {self.model}`). Détail : {err.reason}"
            ) from err

        if not content:
            raise LLMClientError(f"Réponse vide reçue d'Ollama pour le modèle '{self.model}'.")

        total_ns = body.get("total_duration")
        latency_ms = int(total_ns / 1_000_000) if isinstance(total_ns, (int, float)) else None

        return LLMResponse(
            text=content,
            model=body.get("model", self.model),
            provider="ollama",
            latency_ms=latency_ms,
            raw=body,
        )


if __name__ == "__main__":
    # Petit test rapide en CLI (utilise POPY_LLM_PROVIDER=mock par défaut si Ollama absent)
    client = LLMClient()
    if not client.is_available():
        print(f"⚠️  Ollama non joignable sur {client.base_url}, bascule en mode mock pour le test.")
        client = LLMClient(provider="mock")

    res = client.generate(
        system_prompt="Tu es Popy, un assistant pédagogique bienveillant pour des enfants de CM1.",
        user_prompt="Salut Popy ! C'est quoi un proton ?",
    )
    print(f"[{res.provider} | {res.model} | {res.latency_ms}ms]\n{res.text}")
