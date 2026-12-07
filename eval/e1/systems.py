"""The four E1 sellers. Each takes the conversation so far and returns the next seller message.

a   single prompt, no catalog (control; hallucination only)
b   single prompt + the Product Matching Agent's top-k candidates for the buyer's latest message
c   single prompt + the whole phone/laptop catalog in context
mas the multi-agent pipeline (src/enhanced_chatbot_pipeline.py)
"""
import json

from eval.e1.config import MODEL, TEMPERATURE, K, load_prompt
from eval.e1.catalog import products

C_FIELDS_FULL = ["brand", "model", "colour", "price", "ram", "p_camera", "battery", "released", "discount"]
C_FIELDS_MATCH = ["brand", "model", "colour", "price", "ram", "p_camera"]  # used because the full set is ~117k tokens


import os

# Which catalog C gets in context (eval/e1/NOTES.md):
#   full            all 2,723 phones and laptops (85.8k tokens with matching fields)
#   scenario_brands every product of the brands named in the scenario specs, fixed before any run (68.3k tokens)
#   mas_mentioned   only the products named in the MAS's own E1 conversations (needs runs/mas first)
C_CATALOG = os.getenv("E1_C_CATALOG", "scenario_brands")


def c_rows(mode=None):
    mode = mode or C_CATALOG
    rows = [p for dev in ("phone", "laptop") for p in products(dev)]
    if mode == "full":
        return rows
    if mode == "scenario_brands":
        from eval.e1.config import load_set
        brands = {(s["device_type"], s["requirements"].get("Brand"))
                  for n in ("task_success_100", "hallucination_200") for s in load_set(n)["scenarios"]
                  if s["requirements"].get("Brand")}
        return [p for p in rows if (p["_id"].split(":")[0], str(p.get("brand", "")).lower()) in brands]
    if mode == "mas_mentioned":
        from eval.e1.catalog import find_by_model
        from eval.e1.config import RUNS_DIR
        keep = set()
        for f in (RUNS_DIR / "_metrics" / "claims" / "mas").glob("*.json"):
            for msg in json.load(open(f, encoding="utf-8")):
                for c in msg:
                    keep |= {p["_id"] for p in find_by_model(c.get("model"), c.get("brand"))}
        if not keep:
            raise SystemExit("mas_mentioned needs the MAS runs and their claim extraction first")
        return [p for p in rows if p["_id"] in keep]
    raise ValueError(mode)


def catalog_context(fields=C_FIELDS_MATCH, mode=None):
    return "\n".join(json.dumps({k: p.get(k) for k in fields if p.get(k) not in (None, "")},
                                ensure_ascii=False, separators=(",", ":")) for p in c_rows(mode))


def _history(transcript):
    return [{"role": "user" if t["role"] == "buyer" else "assistant", "content": t["text"]} for t in transcript]


class SinglePromptSeller:
    def __init__(self, system, client):
        self.system, self.client = system, client
        if system == "c":
            import hashlib
            self.prompt = load_prompt("seller_c.txt").format(catalog=catalog_context())
            # saved as a reference: the prompt is rebuilt exactly from the file and the catalog
            client.redact[self.prompt] = (f"<prompts/seller_c.txt with catalog_context(C_FIELDS_MATCH, {C_CATALOG!r}); sha256="
                                          + hashlib.sha256(self.prompt.encode()).hexdigest() + ">")
        else:
            self.prompt = load_prompt(f"seller_{system}.txt")
        if system == "b":
            from src.arabic_nlp import ArabicNLPManager
            from src.data_manager import ProductDataManager
            from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
            self.nlp = ArabicNLPManager()
            self.nlp.openai_client = client  # its intent call is metered with the seller turn
            self.dm = ProductDataManager()
            # the MAS's own formatter, so B's candidates read exactly as the Response Generation Agent's
            self.fmt = lambda ps: EnhancedArabicEcommerceChatbot._format_products_for_prompt(EnhancedArabicEcommerceChatbot, ps)

    def retrieve(self, buyer_message):
        """Same retrieval as the MAS's Product Matching step, on the latest buyer message only."""
        intent = self.nlp.extract_intent(buyer_message)
        device = intent.get("device_type") or "phone"
        if device == "unsupported":
            return [], intent
        if device != self.dm.device_type:
            self.dm.switch_device_type(device)
        filters = self.nlp._translate_filters(intent)
        exact = self.dm.filter_products(filters)
        ranked = self.dm.get_ranked_matches(filters, top_n=5, min_match_ratio=0.5)
        return (exact if exact else ranked)[:K], intent

    def reply(self, transcript, scenario=None):
        messages = [{"role": "system", "content": self.prompt}] + _history(transcript)
        extra = {}
        if self.system == "b":
            cands, intent = self.retrieve(transcript[-1]["text"])
            block = load_prompt("seller_b_candidates.txt").format(
                n=len(cands), candidates=self.fmt(cands) or "لا توجد منتجات مطابقة")
            messages.append({"role": "system", "content": block})
            extra = {"candidates": [c.get("model") for c in cands], "intent": intent}
        resp = self.client.chat.completions.create(model=MODEL, temperature=TEMPERATURE, max_tokens=300,
                                                   messages=messages)
        return resp.choices[0].message.content.strip(), extra


class MASSeller:
    def __init__(self, client):
        from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
        self.bot = EnhancedArabicEcommerceChatbot(use_florence=False)
        self.bot.nlp_manager.openai_client = client
        self.user = None

    def reply(self, transcript, scenario):
        self.user = scenario["id"]
        r = self.bot.process_message(transcript[-1]["text"], self.user)
        extra = {"action": r.get("action"), "action_type_name": r.get("action_type_name"),
                 "slots": r.get("slots"), "candidates": [p.get("model") for p in r.get("products") or []],
                 "error": (r.get("metadata") or {}).get("error")}
        return r["response"], extra


def make_seller(system, client):
    return MASSeller(client) if system == "mas" else SinglePromptSeller(system, client)
