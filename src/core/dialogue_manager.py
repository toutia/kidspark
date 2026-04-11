"""Conversation state machine for KidSpark.

States
------
IDLE       → waiting for the child to speak
LISTENING  → child is speaking (ASR streaming)
PROCESSING → transcript received, LLM is generating a response
SPEAKING   → TTS is playing the response

Transitions are triggered explicitly by the Orchestrator as events flow
through the pipeline.
"""
from __future__ import annotations

import logging
import re
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.learner_profile import LearnerProfile

logger = logging.getLogger(__name__)

# ── Noise filtering ──────────────────────────────────────────────────────────
# Strip punctuation before counting word length.
_PUNCT_RE = re.compile(r'[^\w\s]', re.UNICODE)
# Single-word utterances that are valid child responses (keep even if short).
_VALID_SHORT = frozenset({
    'oui', 'non', 'ok', 'merci', 'bonjour', 'bonsoir', 'pardon',
    'bravo', 'super', 'aide', 'encore', 'quoi', 'comment', 'pourquoi',
    'voilà', 'voila', 'salut',
})
# Known filler / breath / ambient sounds that ASR sometimes transcribes.
# These are never valid child turns and should always be discarded.
_FILLER_SOUNDS = frozenset({
    'mm', 'hm', 'hmm', 'hmmm', 'hmmmm',
    'euh', 'euhh', 'euhhh',
    'ah', 'ahh', 'eh', 'ehh', 'oh', 'ohh',
    'pff', 'pfff', 'pffff',
    'ha', 'haha', 'hahaha',
    'mh', 'mhm',
})
# Multi-word ghost phrases: common high-confidence false positives produced
# when background room speech leaks into the mic at low amplitude.  These are
# never treated as child turns regardless of Riva confidence.
_GHOST_PHRASES = frozenset({
    'au revoir',
    'bonne nuit',
    'bonne journée',
    'à bientôt',
    'a bientot',
    's\'il vous plaît',
    "s'il vous plaît",
    'merci beaucoup',
    'd\'accord',
    "d'accord",
    'très bien',
    'tres bien',
})

# ── State machine ─────────────────────────────────────────────────────────────


class State(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"


_VALID_TRANSITIONS: dict[State, set[State]] = {
    State.IDLE:       {State.LISTENING},
    State.LISTENING:  {State.PROCESSING, State.IDLE},
    State.PROCESSING: {State.SPEAKING, State.IDLE},
    State.SPEAKING:   {State.IDLE, State.LISTENING},
}


class DialogueManager:
    """Manage conversation state and history for a single child session.

    Parameters
    ----------
    child_id :
        Unique identifier for the child (used to load/persist the profile).
    profile :
        Open :class:`~core.learner_profile.LearnerProfile` instance.
    max_history :
        Maximum number of message dicts kept in ``history``.
    """

    def __init__(
        self,
        child_id: str,
        profile: LearnerProfile,
        max_history: int = 20,
    ) -> None:
        self.child_id = child_id
        self._profile = profile
        self._max_history = max_history
        self._state = State.IDLE
        self.history: list[dict[str, str]] = []

    # ── State machine ─────────────────────────────────────────────────────────

    @property
    def state(self) -> State:
        return self._state

    def transition(self, new_state: State) -> None:
        """Move to *new_state*, raising ``ValueError`` for invalid transitions."""
        allowed = _VALID_TRANSITIONS.get(self._state, set())
        if new_state not in allowed:
            raise ValueError(
                f"Invalid transition: {self._state} → {new_state}. "
                f"Allowed: {allowed}"
            )
        logger.debug("[Dialogue] %s → %s", self._state, new_state)
        self._state = new_state

    # ── Transcript processing ─────────────────────────────────────────────────

    def process(self, transcript: str) -> bool:
        """Record *transcript* as a user turn and decide whether to respond.

        Returns
        -------
        bool
            ``True`` if the orchestrator should proceed with LLM generation,
            ``False`` if the transcript should be ignored (empty, duplicate,
            or system is currently speaking).
        """
        transcript = transcript.strip()
        if not transcript:
            return False

        # Noise filter 1: known multi-word ghost phrases from background speech.
        clean_lower = _PUNCT_RE.sub('', transcript).lower().strip()
        if clean_lower in _GHOST_PHRASES:
            logger.debug("[Dialogue] Ghost phrase ignored: %r", transcript)
            return False

        # Noise filter 2: single-word fillers and very short unknown words.
        clean_words = clean_lower.split()
        if len(clean_words) == 1:
            word = clean_words[0]
            if word in _FILLER_SOUNDS:
                logger.debug("[Dialogue] Filler sound ignored: %r", transcript)
                return False
            if word not in _VALID_SHORT and len(word) <= 5:
                logger.debug("[Dialogue] Noise transcript ignored: %r", transcript)
                return False
        if not clean_words:
            return False

        # Single-turn processing: while one response is being generated,
        # drop additional ASR finals to prevent PROCESSING->PROCESSING races.
        if self._state == State.PROCESSING:
            logger.debug("[Dialogue] Ignoring transcript while PROCESSING.")
            return False
        
        # Ignore new transcript while still speaking (debounce)
        if self._state == State.SPEAKING:
            logger.debug("[Dialogue] Ignoring transcript while SPEAKING.")
            return False

        # Deduplicate consecutive identical utterances
        if self.history and self.history[-1] == {"role": "user", "content": transcript}:
            logger.debug("[Dialogue] Duplicate transcript — ignored.")
            return False

        # A final transcript implies we were listening. If we are still IDLE,
        # normalize to LISTENING before entering PROCESSING.
        try:
            if self._state == State.IDLE:
                self.transition(State.LISTENING)

            self._append({"role": "user", "content": transcript})
            self.transition(State.PROCESSING)
        except ValueError:
            logger.exception("[Dialogue] Dropping transcript due to invalid state transition.")
            return False
        return True

    def record_response(self, response: str) -> None:
        """Append the assistant's response to history and transition to SPEAKING."""
        self._append({"role": "assistant", "content": response})
        self.transition(State.SPEAKING)

    def finish_speaking(self) -> None:
        """Signal that TTS playback has finished; return to IDLE. Robust to stuck state."""
        try:
            self.transition(State.IDLE)
        except ValueError:
            logger.warning("[Dialogue] Invalid transition to IDLE from %s. Forcing state.", self._state)
            self._state = State.IDLE
        # Optionally clear history if needed (uncomment if desired)
        # self.history.clear()

    # ── Profile access ────────────────────────────────────────────────────────

    def profile_summary(self) -> dict:
        """Return a lightweight snapshot of the learner's profile for prompt building."""
        return self._profile.summary(self.child_id)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _append(self, message: dict[str, str]) -> None:
        self.history.append(message)
        # Trim history to avoid unbounded growth
        if len(self.history) > self._max_history:
            # Keep the oldest 2 messages (for context continuity) + the newest N-2
            self.history = self.history[:2] + self.history[-(self._max_history - 2):]
