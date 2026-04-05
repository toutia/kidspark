"""llama.cpp CUDA wrapper for local LLM inference.

Usage
-----
    from generation.llm_client import LLMClient

    llm = LLMClient(model_path="models/llm/mistral-7b-instruct-v0.3.Q4_K_M.gguf")
    print(llm.generate("Qu'est-ce que le soleil ?"))

    for token in llm.stream_generate("Raconte-moi une histoire courte."):
        print(token, end="", flush=True)

    stats = llm.benchmark()
    print(stats)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Iterator

from llama_cpp import Llama

# ── Prompt template (Mistral [INST] format) ──────────────────────────────────
_DEFAULT_SYSTEM = (
    "Tu es KidSpark, un assistant pédagogique bienveillant et patient. "
    "Tu parles à des enfants de 3 à 10 ans. "
    "Tes réponses sont courtes, simples, encourageantes et adaptées à l'âge. "
    "Tu réponds toujours en français sauf si l'enfant parle anglais."
)

_STOP_TOKENS = ["</s>", "[INST]", "[/INST]", "###"]


def build_prompt(user_message: str, system: str = _DEFAULT_SYSTEM) -> str:
    """Format a single-turn prompt using the Mistral [INST] template."""
    return f"<s>[INST] {system}\n\n{user_message} [/INST]"


def build_chat_prompt(
    messages: list[dict[str, str]],
    system: str = _DEFAULT_SYSTEM,
) -> str:
    """Format a multi-turn conversation using the Mistral [INST] template.

    Parameters
    ----------
    messages :
        List of dicts with keys "role" ("user" | "assistant") and "content".
    system :
        System prompt prepended to the first user turn.
    """
    parts: list[str] = []
    first = True
    for msg in messages:
        if msg["role"] == "user":
            prefix = f"{system}\n\n" if first else ""
            parts.append(f"<s>[INST] {prefix}{msg['content']} [/INST]")
            first = False
        elif msg["role"] == "assistant":
            parts.append(f" {msg['content']}</s>")
    return "".join(parts)


# ── Main client ───────────────────────────────────────────────────────────────

class LLMClient:
    """Thin, streaming-capable wrapper around llama-cpp-python.

    Parameters
    ----------
    model_path :
        Path to the quantized GGUF model file.
    n_gpu_layers :
        Number of transformer layers to offload to the GPU.
        Use ``-1`` to offload all layers (recommended for Orin with ≥ 8 GB VRAM).
    n_ctx :
        Context window size in tokens (default: 2048).
    verbose :
        Forward llama.cpp log output to stderr (default: False).
    """

    def __init__(
        self,
        model_path: str | Path,
        n_gpu_layers: int = -1,
        n_ctx: int = 2048,
        verbose: bool = False,
    ) -> None:
        self._llm = Llama(
            model_path=str(model_path),
            n_gpu_layers=n_gpu_layers,
            n_ctx=n_ctx,
            verbose=verbose,
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def generate(
        self,
        prompt: str,
        max_tokens: int = 256,
        temperature: float = 0.7,
        conversation: list[dict[str, str]] | None = None,
    ) -> str:
        """Return a complete response string (blocking).

        Parameters
        ----------
        prompt :
            User message (raw text — the chat template is applied internally).
        max_tokens :
            Maximum number of tokens to generate.
        temperature :
            Sampling temperature (0 = deterministic).
        conversation :
            Optional prior turns for multi-turn context.
        """
        full_prompt = self._format_prompt(prompt, conversation)
        result = self._llm(
            full_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            stop=_STOP_TOKENS,
            echo=False,
        )
        return result["choices"][0]["text"].strip()

    def stream_generate(
        self,
        prompt: str,
        max_tokens: int = 256,
        temperature: float = 0.7,
        conversation: list[dict[str, str]] | None = None,
    ) -> Iterator[str]:
        """Yield token strings as they are generated.

        Parameters
        ----------
        prompt :
            User message (raw text — the chat template is applied internally).
        max_tokens :
            Maximum number of tokens to generate.
        temperature :
            Sampling temperature.
        conversation :
            Optional prior turns for multi-turn context.
        """
        full_prompt = self._format_prompt(prompt, conversation)
        for chunk in self._llm(
            full_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            stop=_STOP_TOKENS,
            stream=True,
            echo=False,
        ):
            text: str = chunk["choices"][0]["text"]
            if text:
                yield text

    def benchmark(
        self,
        prompt: str = "Bonjour ! Parle-moi des étoiles en deux phrases.",
        max_tokens: int = 100,
    ) -> dict:
        """Measure first-token latency and sustained throughput.

        Returns
        -------
        dict with keys:
            first_token_latency_ms, total_tokens, elapsed_s, tokens_per_sec,
            generated_text
        """
        full_prompt = build_prompt(prompt)
        tokens: list[str] = []
        first_token_latency_ms: float | None = None
        t_start = time.perf_counter()

        for chunk in self._llm(
            full_prompt,
            max_tokens=max_tokens,
            temperature=0.0,
            stop=_STOP_TOKENS,
            stream=True,
            echo=False,
        ):
            text: str = chunk["choices"][0]["text"]
            if text:
                if first_token_latency_ms is None:
                    first_token_latency_ms = (time.perf_counter() - t_start) * 1000
                tokens.append(text)

        elapsed = time.perf_counter() - t_start
        n = len(tokens)
        return {
            "first_token_latency_ms": round(first_token_latency_ms, 1) if first_token_latency_ms else None,
            "total_tokens": n,
            "elapsed_s": round(elapsed, 2),
            "tokens_per_sec": round(n / elapsed, 1) if elapsed > 0 else 0.0,
            "generated_text": "".join(tokens),
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    def _format_prompt(
        self,
        user_message: str,
        conversation: list[dict[str, str]] | None,
    ) -> str:
        if conversation:
            turns = list(conversation) + [{"role": "user", "content": user_message}]
            return build_chat_prompt(turns)
        return build_prompt(user_message)


# ── CLI entry point for quick smoke-test ─────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="KidSpark LLM smoke-test")
    parser.add_argument("model", help="Path to GGUF model file")
    parser.add_argument("--bench", action="store_true", help="Run benchmark instead of interactive")
    parser.add_argument("--n-gpu-layers", type=int, default=-1)
    args = parser.parse_args()

    client = LLMClient(model_path=args.model, n_gpu_layers=args.n_gpu_layers)

    if args.bench:
        stats = client.benchmark()
        print(f"First-token latency : {stats['first_token_latency_ms']} ms")
        print(f"Throughput          : {stats['tokens_per_sec']} tokens/sec")
        print(f"Total tokens        : {stats['total_tokens']}")
        print(f"Generated text      :\n{stats['generated_text']}")
    else:
        print("KidSpark LLM — interactive mode (Ctrl-C to quit)\n")
        while True:
            try:
                user_input = input("You: ").strip()
                if not user_input:
                    continue
                print("KidSpark: ", end="", flush=True)
                for token in client.stream_generate(user_input):
                    print(token, end="", flush=True)
                print()
            except KeyboardInterrupt:
                print("\nBye!")
                break
