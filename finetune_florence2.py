"""
finetune_florence2.py
======================
Parameter-efficient (LoRA) fine-tuning of Florence-2 for product attribute
extraction (brand, color, model, device type) from e-commerce product images.

Matches the methodology described in the paper: Florence-2 is fine-tuned on
labeled product images using LoRA rather than full fine-tuning.

--------------------------------------------------------------------------
EXPECTED DATA FORMAT
--------------------------------------------------------------------------
An annotations file (JSON) shaped like:

[
  {"image": "images/0001.jpg", "brand": "samsung", "color": "black"},
  {"image": "images/0002.jpg", "brand": "apple",   "color": "silver"},
  ...
]

Adjust `attribute_fields` below if you also want to train on "model" or
"device_type"; each field becomes part of the target text the model learns
to generate.

--------------------------------------------------------------------------
INSTALL
--------------------------------------------------------------------------
pip install torch transformers peft pillow accelerate --break-system-packages

--------------------------------------------------------------------------
RUN
--------------------------------------------------------------------------
python finetune_florence2.py \
    --train_json data/train_annotations.json \
    --val_json   data/val_annotations.json \
    --image_dir  data/images \
    --output_dir checkpoints/florence2-lora-product \
    --epochs 5 --batch_size 4 --lr 1e-4
"""

import argparse
import json
import os

import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from transformers import AutoModelForCausalLM, AutoProcessor, get_scheduler
from peft import LoraConfig, get_peft_model


MODEL_ID = "microsoft/Florence-2-base"  # swap for "microsoft/Florence-2-large" if you have the GPU budget
TASK_PROMPT = "<PRODUCT_ATTR>"  # custom task token used consistently at train and inference time


def build_target_text(example: dict, attribute_fields: list[str]) -> str:
    """Turn {"brand": "samsung", "color": "black"} into 'brand: samsung, color: black'."""
    return ", ".join(f"{field}: {example[field]}" for field in attribute_fields if field in example)


class ProductAttributeDataset(Dataset):
    def __init__(self, json_path: str, image_dir: str, processor, attribute_fields: list[str]):
        with open(json_path, "r", encoding="utf-8") as f:
            self.examples = json.load(f)
        self.image_dir = image_dir
        self.processor = processor
        self.attribute_fields = attribute_fields

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, idx):
        example = self.examples[idx]
        image_path = os.path.join(self.image_dir, example["image"])
        image = Image.open(image_path).convert("RGB")
        target_text = build_target_text(example, self.attribute_fields)
        return {"image": image, "prompt": TASK_PROMPT, "target": target_text}


def make_collate_fn(processor, max_target_length: int = 64):
    def collate_fn(batch):
        images = [item["image"] for item in batch]
        prompts = [item["prompt"] for item in batch]
        targets = [item["target"] for item in batch]

        inputs = processor(
            text=prompts,
            images=images,
            return_tensors="pt",
            padding=True,
        )

        # Labels: tokenize target text; Florence-2 uses the same tokenizer for text I/O.
        labels = processor.tokenizer(
            targets,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=max_target_length,
        ).input_ids
        labels[labels == processor.tokenizer.pad_token_id] = -100  # ignore padding in the loss

        inputs["labels"] = labels
        return inputs

    return collate_fn


def apply_lora(model):
    """Attach LoRA adapters to the language-model attention projections.
    Target module names may need adjusting if a newer/different Florence-2
    checkpoint changes its internal naming -- inspect with
    `for n, _ in model.named_modules(): print(n)` if this errors out."""
    lora_config = LoraConfig(
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "out_proj"],
    )
    return get_peft_model(model, lora_config)


def train(args):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    processor = AutoProcessor.from_pretrained(MODEL_ID, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, trust_remote_code=True)
    model = apply_lora(model)
    model.to(device)
    model.print_trainable_parameters()

    attribute_fields = args.attribute_fields.split(",")

    train_dataset = ProductAttributeDataset(args.train_json, args.image_dir, processor, attribute_fields)
    val_dataset = ProductAttributeDataset(args.val_json, args.image_dir, processor, attribute_fields)

    collate_fn = make_collate_fn(processor)
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True, collate_fn=collate_fn)
    val_loader = DataLoader(val_dataset, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
    num_training_steps = args.epochs * len(train_loader)
    lr_scheduler = get_scheduler(
        "linear", optimizer=optimizer, num_warmup_steps=int(0.06 * num_training_steps),
        num_training_steps=num_training_steps,
    )

    os.makedirs(args.output_dir, exist_ok=True)
    best_val_loss = float("inf")

    for epoch in range(args.epochs):
        model.train()
        running_loss = 0.0
        for step, batch in enumerate(train_loader):
            batch = {k: v.to(device) for k, v in batch.items()}
            outputs = model(**batch)
            loss = outputs.loss

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            lr_scheduler.step()
            optimizer.zero_grad()

            running_loss += loss.item()
            if step % 20 == 0:
                print(f"epoch {epoch+1}/{args.epochs}  step {step}/{len(train_loader)}  loss {loss.item():.4f}")

        avg_train_loss = running_loss / len(train_loader)

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for batch in val_loader:
                batch = {k: v.to(device) for k, v in batch.items()}
                outputs = model(**batch)
                val_loss += outputs.loss.item()
        avg_val_loss = val_loss / len(val_loader)

        print(f"== epoch {epoch+1} done: train_loss={avg_train_loss:.4f}  val_loss={avg_val_loss:.4f} ==")

        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            save_path = os.path.join(args.output_dir, "best")
            model.save_pretrained(save_path)
            processor.save_pretrained(save_path)
            print(f"  -> new best model saved to {save_path}")

    final_path = os.path.join(args.output_dir, "final")
    model.save_pretrained(final_path)
    processor.save_pretrained(final_path)
    print(f"Training complete. Final model saved to {final_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LoRA fine-tune Florence-2 for product attribute extraction")
    parser.add_argument("--train_json", required=True, help="Path to training annotations JSON")
    parser.add_argument("--val_json", required=True, help="Path to validation annotations JSON")
    parser.add_argument("--image_dir", required=True, help="Directory containing the product images")
    parser.add_argument("--output_dir", required=True, help="Where to save checkpoints")
    parser.add_argument("--attribute_fields", default="brand,color",
                         help="Comma-separated list of JSON fields to train on, e.g. 'brand,color,model'")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch_size", type=int, default=4)
    parser.add_argument("--lr", type=float, default=1e-4)
    args = parser.parse_args()
    train(args)
