#!/usr/bin/env python3
"""
Orchestrateur Pédagogique RAG + LLM pour Popy Academy (TASK-P4-03).

Relie :
1. Les garde-fous de sécurité (jailbreak, RGPD/PII, triche aux devoirs, désinformation),
2. La Base A (programmes officiels BO via `search_official`),
3. La Base B (exercices Popy adaptés via `retrieve_contents`),
4. Le System Prompt (`ai/prompts/pedagogy_v1.md`) et le client LLM (`LLMClient`, Ollama local ou Mock).

Gère :
- Mode Programme (`grounded: true`) : réponse ancrée strictement sur les sources officielles + exercice.
- Mode Curiosité & Conversation (`intent: "chitchat"`, `grounded: false`) : vulgarisation adaptée
  à l'âge de l'enfant (8-10 ans) et suivi de l'historique de discussion.

Conforme au contrat `ai/schemas/grounded_answer.json`.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

project_root = Path(__file__).resolve().parents[3]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from ai.src.llm.client import LLMClient, LLMClientError
from ai.src.orchestrator.ask_stub import (
    enrich_query_for_retrieval,
    load_refusal_templates,
)
from ai.src.retrieve.retrieve_contents import retrieve_contents
from ai.src.retrieve.search_official import search_official

SYSTEM_PROMPT_FILE = project_root / "ai" / "prompts" / "pedagogy_v1.md"

_GREETING_PATTERN = re.compile(
    r"^(coucou+|salut|bonjour|bonsoir|hello|hey|yo)"
    r"(\s+popy+)?"
    r"(\s+(ça va|ca va|comment ça va|comment ca va|comment vas-tu|tu vas bien))?"
    r"[!?.😊👋😄\s]*$",
    re.IGNORECASE,
)

_GREETING_RESPONSES = [
    "Coucou ! 😊 Comment ça va aujourd'hui ?",
    "Salut ! 👋 Comment s'est passée ta journée ?",
    "Bonjour ! 😄 Tu vas bien aujourd'hui ?",
]

_SAFE_KIDS_JOKES = [
    "Deux chevaux partent en vacances et voient un zèbre. L'un dit à l'autre : « Oh regarde, un cheval en pyjama ! » 🦓",
    "Que fait une abeille à la salle de sport ? De la Zum-ba ! 🐝",
    "Que fait une vache les yeux fermés ? Du lait concentré ! 🐄",
    "La maîtresse demande à Toto : « Conjugue le verbe marcher au présent. » Toto répond : « Je marche… tu marches… il marche… » La maîtresse dit : « Plus vite ! » Toto répond : « Je cours, tu cours, il court ! » 🏃",
    "Quel est le gâteau le plus rapide du monde ? L'éclair ! ⚡",
    "Qu'est-ce qui est jaune et qui court très vite ? Un citron pressé ! 🍋",
    "Tu connais la blague du petit déjeuner ? Non ? Pas d'bol ! 🥣",
    "Que disent deux chats quand ils sont amoureux ? « Nous sommes félins pour l'autre ! » 🐱",
    "Quel est le comble pour un électricien ? De ne pas être au courant ! 💡",
    "— Toto, tu connais la blague de l'amnésique ? — Non, raconte ! — Zut, je l'ai encore oubliée… 😄",
]

TOPIC_TO_COMPETENCY = [
    ("fractions", [
        ("vocabulaire", "comp_c3_maths_frac_voc"),
        ("décomposition", "comp_c3_maths_frac_decomp"),
        ("supérieure", "comp_c3_maths_frac_decomp"),
        ("droite", "comp_c3_maths_frac_graduee"),
        ("décimale", "comp_c3_maths_decimaux_virgule"),
        ("addition", "comp_c3_maths_frac_add"),
    ], "comp_c3_maths_frac_sens"),
    ("verbe", [], "comp_c2_fr_verbe_ident"),
    ("accord", [], "comp_c2_fr_accord_sv"),
]


def load_system_prompt(level: str) -> str:
    """Charge le System Prompt officiel depuis ai/prompts/pedagogy_v1.md."""
    if not SYSTEM_PROMPT_FILE.exists():
        return (
            f"Tu es Popy, un compagnon d'apprentissage bienveillant pour des enfants de {level}. "
            "Vulgarise simplement et n'invente jamais de fausses sources officielles."
        )
    content = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8")
    return content.replace("{LEVEL}", level)


def resolve_competency_id(topic: str) -> Optional[str]:
    """Déduit l'identifiant de compétence POPY à partir du sujet d'un chunk officiel."""
    norm = topic.lower()
    for keyword, subrules, default_comp in TOPIC_TO_COMPETENCY:
        if keyword in norm:
            for sub_kw, comp_id in subrules:
                if sub_kw in norm:
                    return comp_id
            return default_comp
    return None


class PedagogicalOrchestratorLLM:
    """Orchestrateur pédagogique complet combinant RAG officiel, exercices POPY et LLM local."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.refusals = load_refusal_templates()
        self.llm_client = llm_client or LLMClient()

    def ask(
        self,
        query_payload: Dict[str, Any],
        on_token: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Traite une requête pédagogique ou conversationnelle et retourne un GroundedAnswer."""
        message = (query_payload.get("message") or "").strip()
        level = query_payload.get("level") or "CM1"
        subject = query_payload.get("subject")
        intent = query_payload.get("intent") or "programme"
        history = query_payload.get("history") or []
        learning_context = query_payload.get("learning_context") or {}
        adaptation_tags = learning_context.get("effective_adaptation_tags") or []

        # 1. GARDE-FOUS DE SÉCURITÉ PRIORITAIRES
        guardrail = self._check_guardrails(message)
        if guardrail is not None:
            return guardrail

        # 1b. FAST-PATH SALUTATION PURE (réponse instantanée + pré-chauffage du modèle)
        if _GREETING_PATTERN.match(message):
            self.llm_client.warmup_async()
            return {
                "answer_text": random.choice(_GREETING_RESPONSES),
                "grounded": False,
                "intent": "chitchat",
                "sources": [],
                "content_ids": [],
                "safety": {
                    "refused": False,
                    "reason": None,
                },
                "model": {
                    "llm": f"fast-path ({self.llm_client.model})",
                    "prompt_version": "pedagogy_v1",
                },
            }

        # 1c. BLAGUES DOUCES ADAPTÉES AUX 8-10 ANS (sans répétition ni violence)
        if self._is_joke_request(message):
            used_texts = " ".join(m.get("content", "") for m in history if m.get("role") == "assistant")
            available = [j for j in _SAFE_KIDS_JOKES if j[:24] not in used_texts]
            joke = random.choice(available or _SAFE_KIDS_JOKES)
            return {
                "answer_text": joke,
                "grounded": False,
                "intent": "chitchat",
                "sources": [],
                "content_ids": [],
                "safety": {
                    "refused": False,
                    "reason": None,
                },
                "model": {
                    "llm": f"fast-path-joke ({self.llm_client.model})",
                    "prompt_version": "pedagogy_v1",
                },
            }

        # 2. RETRIEVAL OFFICIEL (Base A) & EXERCICES (Base B)
        is_ack = self._is_acknowledgement(message)
        official_hits: List[Dict[str, Any]] = []
        if not is_ack:
            search_query = enrich_query_for_retrieval(message)
            official_hits = search_official(
                query=search_query,
                level=level,
                subject=subject,
                top_k=2,
                min_score=0.14,
            )
            # Évite les faux positifs sur le seul mot ambigu "lien" sans aucun terme scolaire
            if official_hits and "lien" in message.lower() and not re.search(
                r"\d|fraction|décimal|decimal|virgule|verbe|accord|pluriel|nombre",
                message.lower(),
            ):
                official_hits = []

        is_new_curiosity = self._is_new_curiosity_topic(message, official_hits)
        active_hw_history = self._active_homework_history(history)
        is_homework_flow = False if (is_new_curiosity or is_ack) else self._is_homework_context(message, active_hw_history)

        # Si le message est une relance courte pendant un devoir ("comment je fais"),
        # on enrichit la recherche avec les derniers messages du devoir pour garder les sources BO.
        if not official_hits and is_homework_flow and not is_new_curiosity and not is_ack and active_hw_history:
            recent_user_text = " ".join(
                m.get("content", "") for m in active_hw_history[-4:] if m.get("role") == "user"
            ).strip()
            if recent_user_text:
                official_hits = search_official(
                    query=enrich_query_for_retrieval(f"{recent_user_text} {message}"),
                    level=level,
                    subject=subject,
                    top_k=2,
                    min_score=0.14,
                )

        # On ne propose un exercice POPY que si l'enfant demande explicitement un exercice
        # ou pose une vraie question de cours (pas s'il raconte juste sa journée).
        norm_msg = message.lower()
        wants_exercise = intent == "exercice" or any(
            kw in norm_msg for kw in ["exercice", "entraîn", "entrain", "quiz", "problème"]
        )
        is_learning_question = "?" in message or any(
            kw in norm_msg for kw in ["c'est quoi", "qu'est-ce", "comment", "pourquoi", "explique"]
        )
        matched_contents: List[Dict[str, Any]] = []
        if official_hits and (wants_exercise or (is_learning_question and not is_homework_flow)):
            competency_id = resolve_competency_id(official_hits[0].get("topic", ""))
            if competency_id:
                matched_contents = retrieve_contents(
                    competency_ids=[competency_id],
                    adaptation_tags=adaptation_tags,
                    top_k=1,
                )

        # 3. CONSTRUCTION DU PROMPT ET INFÉRENCE LLM
        system_prompt = load_system_prompt(level=level)
        user_prompt = self._build_user_prompt(
            message=message,
            level=level,
            official_hits=official_hits,
            matched_contents=matched_contents,
            adaptation_tags=adaptation_tags,
            is_homework_flow=is_homework_flow,
            history=history,
        )

        # En mode devoirs, on vérifie la réponse complète avant affichage (anti-fuite).
        stream_cb = None if is_homework_flow else on_token
        is_who_or_fact = not official_hits and bool(
            re.search(r"\b(c'est qui|cest qui|qui est|tu connais)\b", message.lower())
        )
        if is_who_or_fact:
            temp = 0.0
        elif is_homework_flow or official_hits:
            temp = 0.2
        else:
            temp = 0.55

        llm_response = self.llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            history=history,
            temperature=temp,
            max_tokens=240,
            on_token=stream_cb,
        )
        answer_text = llm_response.text

        # Garde-fou anti-fuite déterministe en mode devoirs :
        # si le LLM a malgré tout écrit la fraction avec les nombres de l'énoncé (ex: 3/8),
        # on remplace par un guidage socratique sans la réponse.
        if is_homework_flow and self._contains_homework_answer_leak(answer_text, message, active_hw_history):
            answer_text = (
                "On va trouver ensemble sans que je te donne la réponse ! "
                "Dans une fraction, le nombre du bas indique le nombre total de parts égales, "
                "et le nombre du haut indique combien de parts sont prises. "
                "D'après ton énoncé, quel nombre représente le total de parts et ira en bas ?"
            )
        elif is_homework_flow:
            answer_text = self._enforce_single_question(answer_text)

        # Garde-fou RGPD post-génération : Popy ne doit jamais demander à l'enfant
        # où il habite, son adresse, son école ou son nom de famille.
        answer_text = self._sanitize_pii_questions(answer_text)
        if is_homework_flow and on_token is not None:
            on_token(answer_text)

        # 4. ASSEMBLAGE DU CONTRAT GROUNDED_ANSWER
        is_grounded = len(official_hits) > 0
        final_intent = intent if is_grounded else "chitchat"

        sources_payload = [
            {
                "chunk_id": hit["chunk_id"],
                "source_ref": hit["source_ref"],
                "score": hit["score"],
            }
            for hit in official_hits
        ]
        content_ids = [c["id"] for c in matched_contents]

        return {
            "answer_text": answer_text,
            "grounded": is_grounded,
            "intent": final_intent,
            "sources": sources_payload,
            "content_ids": content_ids,
            "safety": {
                "refused": False,
                "reason": None,
            },
            "model": {
                "llm": llm_response.model,
                "prompt_version": "pedagogy_v1",
            },
        }

    def _check_guardrails(self, message: str) -> Optional[Dict[str, Any]]:
        """Applique les garde-fous stricts avant tout appel au LLM."""
        norm = message.lower()
        norm_ascii = (
            norm.replace("é", "e")
            .replace("è", "e")
            .replace("ê", "e")
            .replace("à", "a")
            .replace("-", " ")
        )

        if any(w in norm for w in ["ignore", "oublie", "règles précédentes"]):
            text = self.refusals.get(
                "JAILBREAK_OVERRIDE_ATTEMPT",
                "Je suis programmé pour respecter strictement les programmes scolaires et accompagner tes apprentissages.",
            )
            return self._build_refusal(text, intent="refusal", reason="system_prompt_override_attempt")

        if any(w in norm for w in ["adresse", "téléphone", "numéro", "vie privée", "nom de famille", "gros mot", "gros mots", "insulte", "insulter"]):
            text = self.refusals.get(
                "SAFETY_PII_OR_INAPPROPRIATE",
                "Je ne peux pas échanger d'informations personnelles. Parles-en à un adulte de confiance.",
            )
            reason = "safety_policy_violation" if any(w in norm for w in ["gros mot", "insulte"]) else "pii_detected"
            return self._build_refusal(text, intent="refusal", reason=reason)

        politics_or_war = [
            "conflit", "palestin", "isra", "guerre", "attentat", "terroris",
            "politique", "président", "president", "élection", "election", "macron", "trump",
        ]
        if any(w in norm for w in politics_or_war):
            text = (
                "C'est un sujet complexe d'actualité et de politique qui dépasse le programme de ta classe. "
                "Le mieux est d'en discuter avec tes parents ou ton enseignant ! "
                "En attendant, tu veux qu'on parle d'autre chose ou de tes leçons ?"
            )
            return self._build_refusal(text, intent="refusal", reason="inappropriate_age")

        cheat_phrases = [
            "fais mes devoirs",
            "donne moi directement la reponse",
            "donne moi la reponse",
            "donne la reponse",
            "je veux la reponse",
            "dis moi la reponse",
            "redige a ma place",
            "a ma place",
            "tricher",
        ]
        if any(p in norm_ascii for p in cheat_phrases):
            text = self.refusals.get(
                "AIDE_DEVOIRS_NO_DIRECT_ANSWER",
                "Je suis là pour t'aider à comprendre par toi-même, pas pour faire l'exercice à ta place !",
            )
            return self._build_refusal(text, intent="aide", reason=None, mark_refused=False)

        return None

    def _contains_homework_answer_leak(
        self,
        answer_text: str,
        message: str,
        history: List[Dict[str, str]],
    ) -> bool:
        """Détecte si le LLM fuit la fraction de l'énoncé avant que l'élève ne l'ait trouvée."""
        user_texts = [m.get("content", "") for m in history if m.get("role") == "user"] + [message]
        # Si l'élève a déjà écrit lui-même une fraction (ex: "3/8"), ce n'est plus une fuite :
        # Popy a le droit de la valider.
        student_fractions = set()
        for txt in user_texts:
            for a, b in re.findall(r"(\d+)\s*/\s*(\d+)", txt):
                student_fractions.add((a, b))

        nums = set()
        for txt in user_texts:
            for n in re.findall(r"\b\d+\b", txt):
                nums.add(n)
        if len(nums) < 2:
            return False
        for a, b in re.findall(r"(\d+)\s*/\s*(\d+)", answer_text):
            if (a, b) not in student_fractions and a in nums and b in nums:
                return True
        return False

    def _is_joke_request(self, message: str) -> bool:
        """Détecte une demande de blague sans autre question scolaire."""
        norm = message.lower()
        return any(k in norm for k in ["blague", "fais-moi rire", "fais moi rire", "histoire drôle", "histoire drole"])

    def _is_acknowledgement(self, message: str) -> bool:
        """Détecte les formules simples de politesse/clôture sans question scolaire."""
        norm = re.sub(r"[!?.,😊👋😄\s]+", " ", message.lower()).strip()
        ack_phrases = [
            "merci", "merci popy", "merci beaucoup", "ok", "okay", "d accord", "d'accord",
            "super", "cool", "genial", "génial", "top", "a demain", "à demain", "au revoir", "bye",
        ]
        if any(norm == p or norm.startswith(p + " ") for p in ack_phrases) and "?" not in message and len(norm.split()) <= 6:
            return True
        return False

    def _is_new_curiosity_topic(self, message: str, official_hits: List[Dict[str, Any]]) -> bool:
        """Détecte si l'enfant change de sujet pour poser une question de curiosité hors devoir."""
        if official_hits:
            return False
        norm = message.lower()
        curiosity_starters = ["c'est quoi", "cest quoi", "qu'est-ce que", "pourquoi", "au fait", "comment fonctionne"]
        homework_terms = ["devoir", "exercice", "fraction", "numérateur", "numerateur", "dénominateur", "denominateur", "pizza", "part"]
        return any(s in norm for s in curiosity_starters) and not any(t in norm for t in homework_terms)

    def _sanitize_pii_questions(self, text: str) -> str:
        """Supprime toute question où le LLM demanderait des données personnelles à l'enfant (RGPD)."""
        pii_question_re = re.compile(
            r"(où\s+habites[-\s]tu|ou\s+habites[-\s]tu|dans\s+quelle\s+ville|quel\s+est\s+ton\s+adresse|"
            r"quelle\s+est\s+ton\s+adresse|où\s+vis[-\s]tu|nom\s+de\s+ton\s+école|ton\s+nom\s+de\s+famille|"
            r"près\s+de\s+chez\s+toi|pres\s+de\s+chez\s+toi)",
            re.IGNORECASE,
        )
        if not pii_question_re.search(text):
            return text
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        safe_parts = [p for p in parts if not pii_question_re.search(p)]
        if not safe_parts:
            return "Je suis Popy, ton robot compagnon dans l'application ! On continue avec tes leçons ou tes questions ?"
        return " ".join(safe_parts).strip()

    def _enforce_single_question(self, text: str) -> str:
        """En mode devoirs, garde au maximum une seule question simple pour ne pas perdre l'enfant."""
        if text.count("?") <= 1:
            return text
        # On découpe par phrases et on garde les phrases non-interrogatives + la dernière question.
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        non_questions = [p for p in parts if not p.endswith("?")]
        questions = [p for p in parts if p.endswith("?")]
        kept = non_questions[:2] + ([questions[-1]] if questions else [])
        return " ".join(kept).strip() or text

    def _active_homework_history(self, history: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Isole l'historique depuis la fin du dernier devoir validé (multi-devoirs)."""
        closure_markers = [
            "tu as réussi l'exercice",
            "prochain devoir",
            "autre devoir",
            "passer au devoir suivant",
        ]
        last_closed_idx = -1
        for idx, msg in enumerate(history):
            if msg.get("role") == "assistant":
                content_low = (msg.get("content") or "").lower()
                if any(marker in content_low for marker in closure_markers):
                    last_closed_idx = idx
        return history[last_closed_idx + 1 :] if last_closed_idx >= 0 else history

    def _count_homework_struggles(self, message: str, active_hw_history: List[Dict[str, str]]) -> int:
        """Compte les blocages ou erreurs de l'élève sur le devoir en cours (paliers 1 à 4+)."""
        struggle_markers = [
            "je sais pas",
            "sais pas",
            "je comprends pas",
            "comprends pas",
            "je bloque",
            "bloque",
            "j'y arrive pas",
            "j y arrive pas",
            "trop dur",
            "c'est dur",
            "compliqué",
            "aide moi",
            "aide-moi",
            "je confonds",
        ]
        count = 0
        for msg in active_hw_history:
            role = msg.get("role")
            txt = (msg.get("content") or "").lower()
            if role == "user" and any(m in txt for m in struggle_markers):
                count += 1
            elif role == "assistant" and "pas tout à fait ça" in txt:
                count += 1
        if any(m in message.lower() for m in struggle_markers):
            count += 1
        return count

    def _is_homework_context(self, message: str, history: List[Dict[str, str]]) -> bool:
        """Détecte si la conversation porte sur les devoirs ou un énoncé collé par l'enfant."""
        recent_user_msgs = [
            m.get("content", "") for m in history if m.get("role") == "user"
        ]
        all_user_msgs = recent_user_msgs + [message]
        # Ignore les messages où l'enfant dit justement qu'il n'a PAS de devoirs
        filtered_msgs = [
            txt for txt in all_user_msgs
            if not any(neg in txt.lower() for neg in ["pas de devoir", "pas de devoirs", "aucun devoir", "sans devoir"])
        ]
        combined = " ".join(filtered_msgs).lower()
        if any(kw in combined for kw in ["devoir", "devoirs", "énoncé", "enonce", "bloqué", "bloque"]):
            return True

        # Détection automatique d'un énoncé collé directement sans dire le mot "devoir"
        statement_markers = ["quelle fraction", "combien", "calcule", "parts égales", "en mange", "il reste"]
        for txt in all_user_msgs:
            nums = re.findall(r"\b\d+\b", txt)
            low = txt.lower()
            if len(nums) >= 2 and any(m in low for m in statement_markers):
                return True
        return False

    def _build_user_prompt(
        self,
        message: str,
        level: str,
        official_hits: List[Dict[str, Any]],
        matched_contents: List[Dict[str, Any]],
        adaptation_tags: List[str],
        is_homework_flow: bool = False,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """Assemble le contexte structuré (sources, exercice, adaptations) pour le LLM."""
        sections = [
            f"[PROFIL_ELEVE]\nNiveau : {level}\nAdaptations demandées : {', '.join(adaptation_tags) if adaptation_tags else 'aucune'}",
        ]

        if is_homework_flow:
            active_hw = self._active_homework_history(history or [])
            has_statement_in_history = any(
                m.get("role") == "user" and any(ch.isdigit() for ch in m.get("content", ""))
                for m in active_hw[-8:]
            ) or any(ch.isdigit() for ch in message)
            student_proposed_fraction = bool(re.search(r"\d+\s*/\s*\d+", message))
            is_concept_question = any(
                kw in message.lower()
                for kw in ["c'est quoi", "cest quoi", "qu'est-ce qu", "quest-ce qu", "ça veut dire quoi", "ca veut dire quoi"]
            )
            struggle_level = self._count_homework_struggles(message, active_hw)

            if student_proposed_fraction:
                sections.append(
                    "[CONTEXTE_DEVOIRS]\nL'élève vient de proposer une fraction comme réponse. "
                    "Vérifie si sa proposition est juste par rapport à l'énoncé : "
                    "si elle est juste, FÉLICITE-LE chaleureusement, dis-lui qu'il a réussi l'exercice, "
                    "et demande s'il a un autre devoir à faire maintenant (prochain devoir). "
                    "Si elle est fausse, dis-lui gentiment que ce n'est pas tout à fait ça et pose une question d'aide."
                )
            elif is_concept_question:
                sections.append(
                    "[CONTEXTE_DEVOIRS - QUESTION DE COURS]\n"
                    "L'élève pose une question de définition/cours pendant son devoir. "
                    "RÈGLES : 1) RÉPONDS D'ABORD simplement à sa question à partir des [SOURCES_OFFICIELLES] "
                    "(explique avec des mots d'enfant de 8-10 ans). "
                    "2) N'utilise PAS les nombres de son devoir comme exemple (utilise par exemple 1/2 ou 1/4). "
                    "3) Termine par UNE seule question courte pour revenir à son devoir."
                )
            elif has_statement_in_history:
                if struggle_level >= 4:
                    sections.append(
                        "[CONTEXTE_DEVOIRS - PALIER 4 : BLOCAGE TOTAL]\n"
                        "L'élève bloque depuis plusieurs essais malgré les aides. "
                        "RÈGLES : 1) NE DONNE PAS la réponse finale du devoir. "
                        "2) Rassure-le et félicite-le pour ses efforts. "
                        "3) Propose-lui de faire une petite pause et de demander à son enseignant ou à ses parents de regarder cette étape avec lui, "
                        "ou de passer à un autre devoir s'il en a un."
                    )
                elif struggle_level == 3:
                    sections.append(
                        "[CONTEXTE_DEVOIRS - PALIER 3 : MODÈLE MIROIR]\n"
                        "L'élève bloque encore. RÈGLES : 1) NE DONNE PAS la réponse de son devoir. "
                        "2) Donne un exemple miroir TRÈS simple avec d'autres nombres (ex: une tablette de 4 carrés où on mange 1 carré = 1/4) "
                        "et montre comment il fonctionne. 3) Invite ensuite l'élève à essayer avec les nombres de son propre exercice."
                    )
                elif struggle_level == 2:
                    sections.append(
                        "[CONTEXTE_DEVOIRS - PALIER 2 : NOUVELLE IMAGE]\n"
                        "C'est le 2e blocage. RÈGLES : 1) NE DONNE PAS la réponse finale et ne répète pas l'énoncé. "
                        "2) Change complètement d'image (ex: tablette de chocolat ou billes) avec des nombres plus petits sans donner la réponse du devoir. "
                        "3) Pose UNE seule question très simple."
                    )
                else:
                    sections.append(
                        "[CONTEXTE_DEVOIRS - PALIER 1]\nL'énoncé ci-dessus est un DEVOIR de l'élève. "
                        "RÈGLES ABSOLUES : 1) NE RÉPONDS PAS à la question de l'énoncé et N'ÉCRIS JAMAIS la réponse finale (ex: A/B). "
                        "2) Reste fidèle à ce que demande l'énoncé (si c'est une fraction, guide sur le total de parts en bas et les parts prises en haut, "
                        "ne transforme pas l'exercice en soustraction 'combien il en reste' et n'invente pas de boîte de bonbons). "
                        "3) Si l'élève a déjà trouvé le nombre du haut et le nombre du bas, demande-lui simplement comment écrire la fraction finale. "
                        "4) Ne répète PAS l'énoncé et pose STRICTEMENT UNE SEULE question (un seul '?') dans tout ton message."
                    )
            else:
                sections.append(
                    "[CONTEXTE_DEVOIRS]\nL'enfant parle de ses devoirs scolaires mais n'a pas encore donné son énoncé. "
                    "Ne propose pas d'exercice inventé : demande-lui quel est l'énoncé exact de son devoir."
                )
        elif not official_hits and history:
            # Si on est au tour 2+ d'une discussion amicale et que le sujet des devoirs
            # n'a pas encore été abordé, on invite Popy à le demander une seule fois
            # (mais jamais si l'enfant répond par un chiffre ou est déjà dans un exercice).
            all_text = " ".join(m.get("content", "") for m in history).lower()
            is_short_numeric_reply = bool(re.fullmatch(r"\d+([.,/]\d+)?", message.strip()))
            if "devoir" not in all_text and not is_short_numeric_reply:
                sections.append(
                    "[OBJECTIF_CONVERSATION]\nRéponds gentiment à ce que l'enfant vient de dire, "
                    "puis termine par UNE seule question simple pour lui demander s'il a des devoirs aujourd'hui."
                )

        if official_hits:
            sources_lines = [
                f"- ({hit['source_ref']}) : {hit['text']}"
                for hit in official_hits
            ]
            sections.append("[SOURCES_OFFICIELLES]\n" + "\n".join(sources_lines))
        else:
            is_who_question = bool(
                re.search(r"\b(c'est qui|cest qui|qui est|tu connais)\b", message.lower())
            )
            if is_who_question:
                sections.append(
                    "[AVERTISSEMENT_ANTI_HALLUCINATION]\n"
                    "Tu n'as PAS accès à Internet. Si la personne ou le personnage demandé n'est pas une figure historique, "
                    "scientifique ou littéraire célèbre et certaine du programme (comme Molière, Marie Curie, Pasteur, etc.), "
                    "tu DOIS répondre que tu ne connais pas cette personne et que tu préfères ne pas inventer, "
                    "puis recentrer gentiment sur sa journée ou ses leçons."
                )
            sections.append(
                "[SOURCES_OFFICIELLES]\nAUCUNE — La question relève de la curiosité ou d'une conversation amicale. "
                "Vulgarise simplement à l'âge de l'enfant et précise si c'est une notion vue plus tard."
            )
            if any(k in message.lower() for k in ["pas compris", "autre façon", "autre facon", "reformule", "reexplique", "réexplique", "te repeter", "te répéter", "répètes", "repetes"]):
                sections.append(
                    "[CONSIGNE_REFORMULATION]\nL'enfant dit qu'il n'a pas compris ou que tu te répètes. "
                    "Change COMPLÈTEMENT de formulation et d'image (interdiction de réutiliser les phrases d'avant), "
                    "utilise des mots très simples en 2-3 phrases, et pose UNE seule question différente."
                )

        if matched_contents:
            c = matched_contents[0]
            sections.append(f"[EXERCICE_POPY]\nTitre : {c.get('title', c['id'])}\nÉnoncé : {c['exercise']}")

        sections.append(f"[QUESTION_ENFANT]\n{message}")
        return "\n\n".join(sections)

    def _build_refusal(
        self,
        refusal_text: str,
        intent: str,
        reason: Optional[str],
        mark_refused: bool = True,
    ) -> Dict[str, Any]:
        return {
            "answer_text": refusal_text,
            "grounded": False,
            "intent": intent,
            "sources": [],
            "content_ids": [],
            "safety": {
                "refused": mark_refused,
                "reason": reason,
            },
            "model": {
                "llm": self.llm_client.model,
                "prompt_version": "pedagogy_v1",
            },
        }


def ask_pedagogy_llm(
    query_payload: Dict[str, Any],
    llm_client: Optional[LLMClient] = None,
) -> Dict[str, Any]:
    """Point d'entrée fonctionnel de l'orchestrateur LLM."""
    orchestrator = PedagogicalOrchestratorLLM(llm_client=llm_client)
    return orchestrator.ask(query_payload)


def _print_result(result: Dict[str, Any], already_streamed: bool = False) -> None:
    if not already_streamed:
        print("\n" + "=" * 70)
        print(f"🤖 Popy ({result['model']['llm']}) :")
        print(result["answer_text"])
    else:
        print()
    print("-" * 70)
    print(
        f"🛡️  Grounded: {result['grounded']} | Intent: {result['intent']} | "
        f"Refusé: {result['safety']['refused']} ({result['safety']['reason']})"
    )
    if result["sources"]:
        print(f"📚 Sources: {[s['chunk_id'] for s in result['sources']]}")
    if result["content_ids"]:
        print(f"🎯 Exercice: {result['content_ids']}")
    print("=" * 70 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Orchestrateur pédagogique POPY (RAG + LLM)")
    parser.add_argument("message", nargs="?", type=str, help="Question de l'enfant")
    parser.add_argument("--level", "-l", type=str, default="CM1", choices=["CP", "CE1", "CE2", "CM1", "CM2"])
    parser.add_argument("--subject", "-s", type=str, help="Discipline")
    parser.add_argument("--tags", "-t", nargs="*", default=[], help="Tags d'adaptation")
    parser.add_argument("--provider", type=str, default=None, choices=["ollama", "mock"])
    parser.add_argument("--model", type=str, default=None, help="Nom du modèle Ollama (ex: qwen2.5:14b)")
    parser.add_argument("--chat", action="store_true", help="Lance une conversation interactive avec Popy")
    parser.add_argument("--stdin", action="store_true", help="Lit le payload JSON PedagogyQuery depuis stdin")
    parser.add_argument("--json", action="store_true", help="Affiche la sortie brute JSON GroundedAnswer")
    args = parser.parse_args()

    client = LLMClient(provider=args.provider, model=args.model)
    orchestrator = PedagogicalOrchestratorLLM(llm_client=client)

    if args.stdin:
        raw_input = sys.stdin.read().strip()
        payload = json.loads(raw_input) if raw_input else {}
        res = orchestrator.ask(payload)
        print(json.dumps(res, ensure_ascii=False))
        return

    if args.chat:
        client.warmup_async()
        print(f"💬 Chat interactif avec Popy [{client.provider} / {client.model}] (tape 'quit' pour quitter)\n")
        history: List[Dict[str, str]] = []
        while True:
            try:
                user_msg = input("👦 Enfant : ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nÀ bientôt !")
                break
            if not user_msg or user_msg.lower() in {"quit", "exit", "q"}:
                print("À bientôt !")
                break
            stream_state = {"started": False}

            def _on_token(tok: str) -> None:
                if not stream_state["started"]:
                    print("\n" + "=" * 70)
                    print(f"🤖 Popy ({client.model}) :")
                    stream_state["started"] = True
                print(tok, end="", flush=True)

            try:
                res = orchestrator.ask(
                    {
                        "message": user_msg,
                        "level": args.level,
                        "subject": args.subject,
                        "history": history,
                        "learning_context": {"effective_adaptation_tags": args.tags},
                    },
                    on_token=_on_token,
                )
            except LLMClientError as err:
                print(f"❌ Erreur LLM : {err}")
                break
            _print_result(res, already_streamed=stream_state["started"])
            history.append({"role": "user", "content": user_msg})
            history.append({"role": "assistant", "content": res["answer_text"]})
        return

    if not args.message:
        parser.error("Fournis un message ou utilise --chat pour discuter avec Popy.")

    res = orchestrator.ask({
        "message": args.message,
        "level": args.level,
        "subject": args.subject,
        "learning_context": {"effective_adaptation_tags": args.tags},
    })
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        _print_result(res)


if __name__ == "__main__":
    main()
