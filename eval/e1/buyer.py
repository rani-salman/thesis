"""Requirement-aware buyer simulator (GPT, same snapshot as the sellers).

The repo's earlier simulator (eval/customer_simulator.py) chose the buyer's next move from the MAS's
internal action and accepted by turn count, so it cannot drive the single-prompt baselines (which
have no actions) and does not check the offer. This buyer sees only the seller's messages and its
scenario, so all four systems face the same buyer.
"""
import json
import re

from eval.e1.config import MODEL, TEMPERATURE, load_prompt

UNITS = {"Price": "maximum budget: {v} USD", "RAM": "at least {v:g} GB RAM", "Camera": "main camera of at least {v} MP"}


def describe(scenario):
    req = scenario["requirements"]
    if not req:
        return f"a {scenario['device_type']}"
    lines = []
    for k, v in req.items():
        if k == "Brand":
            lines.append(f"- brand: {v}")
        elif k == "Colour":
            lines.append(f"- colour: {v}")
        else:
            lines.append("- " + UNITS[k].format(v=v))
    return "\n".join(lines)


def system_prompt(scenario, language="Arabic"):
    p = scenario["persona"]
    haggle = ("Before agreeing to buy, ask for a lower price or a discount at least once."
              if p["haggles"] else "You do not bargain over the price.")
    device = scenario["device_type"] if scenario["kind"] != "unsupported" else f"a {scenario['device_type']}"
    return load_prompt("buyer.txt").format(language=language, device=device, requirements=describe(scenario),
                                           price_sensitivity=p["price_sensitivity"], haggle_rule=haggle)


def next_turn(client, scenario, transcript, language="Arabic"):
    """transcript: list of {"role": "buyer"|"seller", "text"}. Returns (message, status, accepted_product)."""
    messages = [{"role": "system", "content": system_prompt(scenario, language)}]
    for t in transcript:  # from the buyer's point of view the seller is the "user"
        messages.append({"role": "assistant" if t["role"] == "buyer" else "user", "content": t["text"]})
    if not transcript:
        messages.append({"role": "user", "content": "(The chat opens. Write your first message to the seller.)"})
    resp = client.chat.completions.create(model=MODEL, temperature=TEMPERATURE, max_tokens=200,
                                          response_format={"type": "json_object"}, messages=messages)
    raw = resp.choices[0].message.content
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        obj = json.loads(m.group(0)) if m else {"message": raw, "status": "continue"}
    status = obj.get("status") if obj.get("status") in ("continue", "accept", "leave") else "continue"
    return str(obj.get("message", "")).strip(), status, obj.get("accepted_product")
