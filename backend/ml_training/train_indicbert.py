"""
IndicBERT Phishing SMS Classifier Training
==========================================
Fine-tunes ai4bharat/indic-bert on phishing SMS data for Hindi + English.

Dataset sources:
1. I4C NCRP phishing SMS corpus (apply for access: cybercrime.gov.in)
2. Public spam/phishing SMS datasets (UCI, Kaggle)
3. Manually curated Hindi phishing patterns

Requirements: GPU recommended (AWS g4dn.xlarge ~Rs.150/hr on spot)

Run:
    python ml_training/train_indicbert.py

Output:
    ml_training/artifacts/indicbert_phishing/  (HuggingFace model dir)
"""

# NOTE: This requires: transformers, torch, datasets, scikit-learn
# pip install transformers torch datasets accelerate

import os
from typing import List, Dict

# ---------------------------------------------------------------------------
# Sample training data — REPLACE with real I4C NCRP dataset
# ---------------------------------------------------------------------------
SAMPLE_PHISHING_SMS = [
    {"text": "Your SBI account will be blocked. Update KYC immediately: bit.ly/sbi-kyc", "label": 1},
    {"text": "ALERT: Unusual login on your HDFC account. Click to secure: hdfc-secure.xyz", "label": 1},
    {"text": "Congratulations! You won Rs.50,000 in KBC lottery. Send OTP to claim.", "label": 1},
    {"text": "Aapka Aadhar KYC expire ho raha hai. Abhi update karein: paytm-kyc.tk", "label": 1},
    {"text": "ED case filed against you. Pay Rs.5000 to avoid arrest. Call 9876543210", "label": 1},
    # Legitimate SMS examples
    {"text": "Your HDFC Bank OTP is 123456. Valid for 10 minutes. Do not share.", "label": 0},
    {"text": "Transaction of Rs.500 debited from your account. Available balance: Rs.12,450", "label": 0},
    {"text": "Your UPI transaction of Rs.200 to Amazon is successful. Ref: TXN123", "label": 0},
]


def prepare_dataset(samples: List[Dict]) -> Dict:
    """Convert sample data to HuggingFace dataset format."""
    return {
        "text": [s["text"] for s in samples],
        "label": [s["label"] for s in samples],
    }


def train():
    """
    Fine-tune IndicBERT for phishing classification.
    This is a simplified training loop — for production, use HuggingFace Trainer.
    """
    try:
        from transformers import (
            AutoTokenizer,
            AutoModelForSequenceClassification,
            TrainingArguments,
            Trainer,
        )
        from datasets import Dataset
        import torch
    except ImportError:
        print("ERROR: Install required packages:")
        print("  pip install transformers torch datasets accelerate")
        return

    os.makedirs("ml_training/artifacts/indicbert_phishing", exist_ok=True)

    print("Loading IndicBERT tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained("ai4bharat/indic-bert")

    print("Loading IndicBERT model (2-class classification)...")
    model = AutoModelForSequenceClassification.from_pretrained(
        "ai4bharat/indic-bert",
        num_labels=2,  # 0=legitimate, 1=phishing
    )

    # Prepare dataset
    data = prepare_dataset(SAMPLE_PHISHING_SMS)
    dataset = Dataset.from_dict(data)

    def tokenize(batch):
        return tokenizer(batch["text"], truncation=True, padding=True, max_length=128)

    dataset = dataset.map(tokenize, batched=True)

    # Training arguments
    training_args = TrainingArguments(
        output_dir="ml_training/artifacts/indicbert_phishing",
        num_train_epochs=3,
        per_device_train_batch_size=8,
        evaluation_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        logging_steps=10,
        report_to="none",  # Disable wandb for now
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        eval_dataset=dataset,  # Use same data for demo — use split in production
    )

    print("Training IndicBERT...")
    print("NOTE: Replace SAMPLE_PHISHING_SMS with real I4C NCRP dataset!")
    trainer.train()

    # Save fine-tuned model
    model.save_pretrained("ml_training/artifacts/indicbert_phishing")
    tokenizer.save_pretrained("ml_training/artifacts/indicbert_phishing")
    print("IndicBERT model saved to: ml_training/artifacts/indicbert_phishing/")


if __name__ == "__main__":
    train()
