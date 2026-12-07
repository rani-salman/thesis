"""
compare_florence2_vs_gpt4.py
=============================
Runs the fine-tuned Florence-2 model and GPT-4 (with vision) on the same
held-out test set of product images, extracts brand/color predictions from
both, and reports per-attribute accuracy -- reproducing the paper's
"Evaluation Results of the Image Understanding Agent" table:

--------------------------------------------------------------------------
EXPECTED DATA FORMAT
--------------------------------------------------------------------------
Same annotations format as the fine-tuning script:
[
  {"image": "images/0001.jpg", "brand": "samsung", "color": "black"},
  ...
]

--------------------------------------------------------------------------
INSTALL
--------------------------------------------------------------------------
pip install torch transformers pillow openai --break-system-packages

--------------------------------------------------------------------------
SETUP
--------------------------------------------------------------------------
export OPENAI_API_KEY="sk-..."

--------------------------------------------------------------------------
RUN
--------------------------------------------------------------------------
python compare_florence2_vs_gpt4.py \
    --test_json data/test_annotations.json \
    --image_dir data/images \
    --florence2_checkpoint checkpoints/florence2-lora-product/best \
    --output_csv results/comparison.csv
"""

import argparse
import base64
import json
import os
import re
import time

import torch
from PIL import Image
from transformers import AutoModelForCausalLM, AutoProcessor
from openai import OpenAI

TASK_PROMPT = "<PRODUCT_ATTR>"  # must match the token used during fine-tuning
GPT4_MODEL = "gpt-4-turbo"      # swap for a specific dated snapshot if you need reproducibility


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

def load_test_set(json_path: str, image_dir: str) -> list[dict]:
    with open(json_path, "r", encoding="utf-8") as f:
        examples = json.load(f)
    for ex in examples:
        ex["image_path"] = os.path.join(image_dir, ex["image"])
    return examples


# --------------------------------------------------------------------------
# Florence-2 inference
# --------------------------------------------------------------------------

def load_florence2(checkpoint_path: str, device: str):
    processor = AutoProcessor.from_pretrained(checkpoint_path, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(checkpoint_path, trust_remote_code=True)
    model.to(device)
    model.eval()
    return model, processor


def parse_attribute_text(text: str) -> dict:
    """Parse 'brand: samsung, color: black' -> {"brand": "samsung", "color": "black"}.
    Falls back to empty-string fields if the model's output doesn't follow the format."""
    result = {"brand": "", "color": ""}
    for field in result:
        m = re.search(rf"{field}\s*:\s*([a-zA-Z0-9 _-]+)", text, re.IGNORECASE)
        if m:
            result[field] = m.group(1).strip().lower()
    return result


@torch.no_grad()
def run_florence2(model, processor, device: str, examples: list[dict]) -> list[dict]:
    predictions = []
    for ex in examples:
        image = Image.open(ex["image_path"]).convert("RGB")
        inputs = processor(text=TASK_PROMPT, images=image, return_tensors="pt").to(device)
        generated_ids = model.generate(
            input_ids=inputs["input_ids"],
            pixel_values=inputs["pixel_values"],
            max_new_tokens=64,
            num_beams=3,
        )
        generated_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
        predictions.append(parse_attribute_text(generated_text))
    return predictions


# --------------------------------------------------------------------------
# GPT-4 (vision) inference
# --------------------------------------------------------------------------

def encode_image_base64(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def run_gpt4(client: OpenAI, examples: list[dict], max_retries: int = 3) -> list[dict]:
    predictions = []
    prompt_text = (
        "Look at this product image and identify its brand and color. "
        "Respond with exactly this format and nothing else: brand: <brand>, color: <color>"
    )
    for ex in examples:
        b64_image = encode_image_base64(ex["image_path"])
        for attempt in range(max_retries):
            try:
                response = client.chat.completions.create(
                    model=GPT4_MODEL,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt_text},
                            {"type": "image_url",
                             "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"}},
                        ],
                    }],
                    max_tokens=50,
                    temperature=0,
                )
                text = response.choices[0].message.content
                predictions.append(parse_attribute_text(text))
                break
            except Exception as e:
                wait = 2 ** attempt
                print(f"  GPT-4 call failed ({e}); retrying in {wait}s...")
                time.sleep(wait)
        else:
            predictions.append({"brand": "", "color": ""})  # all retries exhausted
    return predictions


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------

def compute_accuracy(examples: list[dict], predictions: list[dict], field: str) -> float:
    correct = sum(
        1 for ex, pred in zip(examples, predictions)
        if ex[field].strip().lower() == pred[field].strip().lower()
    )
    return correct / len(examples) if examples else 0.0


def main(args):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    examples = load_test_set(args.test_json, args.image_dir)
    print(f"Loaded {len(examples)} test examples.")

    print("Running Florence-2 inference...")
    florence_model, florence_processor = load_florence2(args.florence2_checkpoint, device)
    florence_preds = run_florence2(florence_model, florence_processor, device, examples)

    print("Running GPT-4 inference...")
    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    gpt4_preds = run_gpt4(client, examples)

    results = {
        "Florence-2": {
            "brand": compute_accuracy(examples, florence_preds, "brand"),
            "color": compute_accuracy(examples, florence_preds, "color"),
        },
        "GPT-4 Turbo": {
            "brand": compute_accuracy(examples, gpt4_preds, "brand"),
            "color": compute_accuracy(examples, gpt4_preds, "color"),
        },
    }

    print("\nModel        Brand    Color")
    for model_name, scores in results.items():
        print(f"{model_name:<12} {scores['brand']*100:5.1f}%  {scores['color']*100:5.1f}%")

    if args.output_csv:
        os.makedirs(os.path.dirname(args.output_csv) or ".", exist_ok=True)
        with open(args.output_csv, "w", encoding="utf-8") as f:
            f.write("model,brand_accuracy,color_accuracy\n")
            for model_name, scores in results.items():
                f.write(f"{model_name},{scores['brand']:.4f},{scores['color']:.4f}\n")
        print(f"\nSaved results to {args.output_csv}")

        # Also dump raw per-example predictions for error analysis
        raw_path = args.output_csv.replace(".csv", "_raw_predictions.json")
        raw = [
            {
                "image": ex["image"],
                "ground_truth": {"brand": ex["brand"], "color": ex["color"]},
                "florence2_prediction": fp,
                "gpt4_prediction": gp,
            }
            for ex, fp, gp in zip(examples, florence_preds, gpt4_preds)
        ]
        with open(raw_path, "w", encoding="utf-8") as f:
            json.dump(raw, f, indent=2)
        print(f"Saved raw per-example predictions to {raw_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare fine-tuned Florence-2 against GPT-4 (vision)")
    parser.add_argument("--test_json", required=True, help="Path to test-set annotations JSON")
    parser.add_argument("--image_dir", required=True, help="Directory containing the product images")
    parser.add_argument("--florence2_checkpoint", required=True, help="Path to the fine-tuned Florence-2 checkpoint")
    parser.add_argument("--output_csv", default="comparison_results.csv", help="Where to save the summary CSV")
    args = parser.parse_args()
    main(args)
