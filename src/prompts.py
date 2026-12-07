"""Prompt and string loader for the pipeline's agents.

Every LLM prompt and every user-facing string lives in prompts/<lang>/, so the same code runs the
system in Arabic (the default) and in English (experiment E5b: literal translations of the same
prompts, nothing else changed). The language is chosen with the PIPELINE_LANG environment variable
and recorded in MODEL_CONFIG["language"].
"""

import json
import os
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
LANGUAGES = ("ar", "en")


def language() -> str:
    lang = os.getenv("PIPELINE_LANG", "ar").strip().lower()
    if lang not in LANGUAGES:
        raise ValueError(f"PIPELINE_LANG must be one of {LANGUAGES}, got {lang!r}")
    return lang


@lru_cache(maxsize=None)
def _read(lang: str, name: str) -> str:
    return (PROMPTS_DIR / lang / f"{name}.txt").read_text(encoding="utf-8")  # exactly as stored


@lru_cache(maxsize=None)
def _strings(lang: str) -> dict:
    return json.loads((PROMPTS_DIR / lang / "strings.json").read_text(encoding="utf-8"))


def prompt(name: str, lang: str = None) -> str:
    """The raw template prompts/<lang>/<name>.txt (str.format placeholders, {{ }} for braces)."""
    return _read(lang or language(), name)


def render(name: str, lang: str = None, **values) -> str:
    return prompt(name, lang).format(**values)


def text(key: str, lang: str = None):
    """A user-facing string or table from prompts/<lang>/strings.json."""
    return _strings(lang or language())[key]
