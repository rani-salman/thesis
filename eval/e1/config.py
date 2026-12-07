"""E1 settings. One place for everything the supervisor's plan asks to record."""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E1_DIR = Path(__file__).resolve().parent
SETS_DIR = E1_DIR / "sets"
PROMPTS_DIR = E1_DIR / "prompts"
RUNS_DIR = ROOT / "runs"

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-2024-08-06")  # same snapshot for every system and the buyer
TEMPERATURE = 0.7      # baseline sellers and buyer; the MAS keeps its own per-agent settings (see NOTES.md)
K = 3                  # candidates the Response Generation Agent receives (products[:3]); baseline B gets the same k
MAX_BUYER_TURNS = 10   # stopping rule: buyer accepts, leaves, or reaches this many turns
SYSTEMS = ("a", "b", "c", "mas")
TAG = os.getenv("E1_TAG", "e1-frozen")


def code_state():
    """Tag and commit the run comes from. Refuses to run from uncommitted code."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = git("status", "--porcelain", "--untracked-files=no")
    commit = git("rev-parse", "HEAD")
    tag_commit = git("rev-parse", f"{TAG}^{{commit}}")
    return {"tag": TAG, "tag_commit": tag_commit, "head": commit, "dirty": bool(dirty),
            "on_tag": bool(tag_commit) and tag_commit == commit and not dirty}


def load_prompt(name):
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def load_set(name):
    return json.load(open(SETS_DIR / f"{name}.json", encoding="utf-8"))
