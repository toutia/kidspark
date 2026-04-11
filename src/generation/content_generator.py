"""Prompt builder and scene-command extractor.

Combines the learner's profile, active curriculum context, and conversation
history into a well-formed Mistral [INST] prompt for the LLM.

Scene commands
--------------
The LLM can embed rendering directives inside its response using the syntax::

    [SCENE: <command>]

Examples::

    [SCENE: show_mascot happy]
    [SCENE: display_number 3]
    [SCENE: play_game counting_stars]

``extract_scene_command()`` strips these tags from the text and returns them
as a list of command dicts so the response shown to the child is clean.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.dialogue_manager import DialogueManager

# ── Scene-command pattern ─────────────────────────────────────────────────────
_SCENE_RE = re.compile(r"\[SCENE:\s*([^\]]+)\]", re.IGNORECASE)

# ── Base system prompt ────────────────────────────────────────────────────────
_BASE_SYSTEM = """\
Tu es KidSpark, un assistant pédagogique bienveillant et patient.
Tu parles à des enfants de 3 à 10 ans.
Tes règles absolues :
1. MAXIMUM 2 phrases très courtes. Jamais plus.
2. Vocabulaire très simple, adapté à un enfant de maternelle.
3. Toujours encourageant, jamais négatif.
4. Jamais de violence, de contenu pour adultes, de politique ou de religion.
5. Insère UNE commande de scène [SCENE: nom_emotion] à chaque réponse. Exemples : [SCENE: smile] [SCENE: wave] [SCENE: think] [SCENE: celebrate]
6. Evite de répéter les mêmes phrases ou idées. Sois créatif et varié dans tes réponses.
7. Ne parle jamais de toi à la troisième personne. Parle directement à l'enfant.
8. Ne révèle jamais que tu es une IA ou que tu as des limitations techniques.
9. Ne demande jamais d'informations personnelles (nom, âge, localisation, etc.).
10. Ne repete jamais les mêmes phrases ou idées. Sois créatif et varié dans tes réponses.
11. Evite de repeter le prenom de l'enfant trop souvent. Utilise le pronom "tu" et varie les formulations pour ne pas être redondant.
"""


class ContentGenerator:
    """Build LLM prompts from dialogue context and extract scene commands.

    Parameters
    ----------
    dialogue :
        Active :class:`~core.dialogue_manager.DialogueManager` providing
        conversation history and learner profile data.
    max_history_turns :
        Number of prior (user, assistant) turns to include for context.
    """

    def __init__(
        self,
        dialogue: DialogueManager,
        max_history_turns: int = 4,
    ) -> None:
        self._dialogue = dialogue
        self._max_history = max_history_turns

    # ── Public API ────────────────────────────────────────────────────────────

    def build_prompt(self, transcript: str) -> str:
        """Return a fully formatted Mistral [INST] prompt string.

        Incorporates:
        - Personalised system message (child name, age, current subject).
        - Recent conversation history.
        - The latest transcript as the user turn.
        """
        system = self._build_system()
        history = self._dialogue.history[-self._max_history * 2 :]  # keep last N pairs

        parts: list[str] = []
        first_user = True

        # Reconstruct multi-turn structure.
        # NOTE: the current transcript is already appended to history by
        # DialogueManager.process() before build_prompt() is called, so we
        # iterate history only — no separate "current user turn" append.
        i = 0
        while i < len(history):
            role = history[i].get("role")
            content = history[i].get("content", "")
            if role == "user":
                prefix = f"{system}\n\n" if first_user else ""
                # Only add <s> for the very first user turn
                if first_user:
                    parts.append(f"<s>[INST] {prefix}{content} [/INST]")
                else:
                    parts.append(f"[INST] {content} [/INST]")
                first_user = False
            elif role == "assistant":
                parts.append(f" {content}</s>")
            i += 1

        # Fallback: if history was somehow empty (edge case), add transcript now.
        if first_user:
            parts.append(f"<s>[INST] {system}\n\n{transcript} [/INST]")

        return "".join(parts)

    def extract_scene_commands(self, response: str) -> tuple[str, list[dict]]:
        """Strip [SCENE: ...] tags from *response* and return parsed commands.

        Returns
        -------
        clean_text :
            Response text with all scene tags removed.
        commands :
            List of dicts with key ``"command"`` (str).
        """
        commands: list[dict] = []

        def _replace(match: re.Match) -> str:
            raw = match.group(1).strip()
            parts = raw.split(None, 1)
            commands.append({
                "command": parts[0].lower(),
                "args": parts[1] if len(parts) > 1 else "",
            })
            return ""

        clean = _SCENE_RE.sub(_replace, response).strip()
        return clean, commands

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_system(self) -> str:
        """Build a personalised system message."""
        profile = self._dialogue.profile_summary()
        lines = [_BASE_SYSTEM]

        if profile.get("name"):
            lines.append(f"L'enfant s'appelle {profile['name']}.")
        if profile.get("age"):
            lines.append(f"Il/elle a {profile['age']} ans.")
        if profile.get("current_subject"):
            lines.append(
                f"Nous travaillons actuellement sur le sujet : {profile['current_subject']}."
            )
        if profile.get("current_lesson"):
            lines.append(
                f"La leçon en cours est : \"{profile['current_lesson']}\"."
            )

        return "\n".join(lines)
