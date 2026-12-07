"""OpenAI client wrapper: fixed snapshot, per-call seed, and a per-turn record of latency and tokens.

The MAS calls the API from several agents; wrapping its client object lets one seller turn's
calls be summed without changing the pipeline code.
"""
import time
from openai import OpenAI


class MeteredClient:
    def __init__(self, client=None, seed=None):
        self._client = client or OpenAI()
        self.seed = seed
        self.calls = []
        self.chat = self
        self.completions = self
        self.models = self._client.models
        self.redact = {}  # long fixed prompt text -> short reference, kept out of the saved records

    def start_turn(self, seed):
        self.seed = seed
        self.calls = []

    def create(self, **kwargs):
        kwargs.setdefault("seed", self.seed)
        t0 = time.perf_counter()
        resp = self._client.chat.completions.create(**kwargs)
        dt = time.perf_counter() - t0
        u = resp.usage
        self.calls.append({
            "model": resp.model, "requested_model": kwargs.get("model"),
            "temperature": kwargs.get("temperature"), "seed": kwargs.get("seed"),
            "latency_s": round(dt, 3),
            "input_tokens": u.prompt_tokens if u else None,
            "output_tokens": u.completion_tokens if u else None,
            "cached_input_tokens": getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", None) if u else None,
            "system_fingerprint": getattr(resp, "system_fingerprint", None),
            "messages": [dict(m, content=self.redact.get(m.get("content"), m.get("content")))
                         for m in kwargs.get("messages") or []],
            "reply": resp.choices[0].message.content,
        })
        return resp

    def turn_summary(self):
        return {
            "llm_calls": len(self.calls),
            "latency_s": round(sum(c["latency_s"] for c in self.calls), 3),
            "input_tokens": sum(c["input_tokens"] or 0 for c in self.calls),
            "output_tokens": sum(c["output_tokens"] or 0 for c in self.calls),
            "cached_input_tokens": sum(c["cached_input_tokens"] or 0 for c in self.calls),
        }
