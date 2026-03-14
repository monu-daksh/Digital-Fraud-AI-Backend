"""
XGBoost Fraud Detection Model Training
=========================================
Trains the transaction anomaly detection model on I4C NCRP dataset.

Dataset sources (free, public):
1. I4C NCRP public fraud data: https://cybercrime.gov.in/
2. RBI CIMS fraud reports: https://rbi.org.in/
3. data.gov.in digital payment datasets

Run this script offline (not in production):
    python ml_training/train_xgboost.py

Output:
    ml_training/artifacts/xgboost_fraud_model.pkl

Features:
    See FEATURE_COLUMNS below. Do NOT reorder — breaks model compatibility.
    Add new features to the END and retrain.
"""

import os
import pickle
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.preprocessing import LabelEncoder
import xgboost as xgb


# ---------------------------------------------------------------------------
# Feature columns — MUST match TransactionScorer._extract_features() order
# ---------------------------------------------------------------------------
FEATURE_COLUMNS = [
    "log_amount",        # log1p(transaction amount in INR)
    "hour_ist",          # Hour of day in IST (0-23)
    "day_of_week",       # Day of week (0=Monday, 6=Sunday)
    "is_new_payee",      # 1 if payer has never paid this payee before
    "tx_type_encoded",   # 0=p2p, 1=p2m, 2=collect, 3=refund
]

TARGET_COLUMN = "is_fraud"  # 1 = fraud, 0 = legitimate


def generate_sample_data(n_samples: int = 10000) -> pd.DataFrame:
    """
    Generates synthetic training data for initial model development.

    IMPORTANT: Replace with real I4C NCRP data as soon as available.
    Real data significantly improves model accuracy for Indian fraud patterns.

    Fraud patterns embedded in synthetic data:
    - Collect requests at odd hours -> high fraud
    - Large amounts to new payees -> high fraud
    - Round amounts (Rs.50K, Rs.1L) -> moderate fraud signal
    """
    np.random.seed(42)

    # Generate legitimate transactions (95% of dataset)
    n_legit = int(n_samples * 0.95)
    n_fraud = n_samples - n_legit

    legit = pd.DataFrame({
        "log_amount": np.random.normal(7.5, 2.0, n_legit),   # ~Rs.1,800 avg
        "hour_ist": np.random.choice(range(8, 22), n_legit),  # Business hours
        "day_of_week": np.random.randint(0, 7, n_legit),
        "is_new_payee": np.random.choice([0, 1], n_legit, p=[0.8, 0.2]),
        "tx_type_encoded": np.random.choice([0, 1, 2, 3], n_legit, p=[0.6, 0.3, 0.05, 0.05]),
        TARGET_COLUMN: 0,
    })

    # Generate fraudulent transactions (higher amounts, odd hours, collect type)
    fraud = pd.DataFrame({
        "log_amount": np.random.normal(10.5, 1.5, n_fraud),   # ~Rs.36,000 avg
        "hour_ist": np.random.choice(list(range(0, 6)) + list(range(22, 24)), n_fraud),
        "day_of_week": np.random.randint(0, 7, n_fraud),
        "is_new_payee": np.random.choice([0, 1], n_fraud, p=[0.2, 0.8]),  # Mostly new payees
        "tx_type_encoded": np.random.choice([0, 1, 2, 3], n_fraud, p=[0.2, 0.1, 0.6, 0.1]),
        TARGET_COLUMN: 1,
    })

    return pd.concat([legit, fraud], ignore_index=True).sample(frac=1, random_state=42)


def train_model(df: pd.DataFrame) -> xgb.XGBClassifier:
    """
    Train XGBoost fraud classifier.

    Hyperparameters tuned for:
    - High precision (minimize false blocks of legit transactions)
    - High recall (catch as many fraud cases as possible)
    - Fast inference (< 5ms per prediction)
    """
    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # Class imbalance: weight fraud class higher (95:5 ratio -> weight=19)
    scale_pos_weight = (y_train == 0).sum() / (y_train == 1).sum()

    model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,  # Handle class imbalance
        use_label_encoder=False,
        eval_metric="auc",
        random_state=42,
        n_jobs=-1,  # Use all CPU cores
    )

    model.fit(
        X_train,
        y_train,
        eval_set=[(X_test, y_test)],
        verbose=50,
    )

    # Evaluation
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    print("\n=== Model Evaluation ===")
    print(classification_report(y_test, y_pred, target_names=["Legitimate", "Fraud"]))
    print(f"ROC-AUC Score: {roc_auc_score(y_test, y_proba):.4f}")
    print(
        "\nFeature Importances:",
        dict(zip(FEATURE_COLUMNS, model.feature_importances_.round(3))),
    )

    return model


def main():
    """Main training pipeline."""
    os.makedirs("ml_training/artifacts", exist_ok=True)

    print("Generating training data...")
    print("NOTE: Replace with real I4C NCRP data for production accuracy!")
    df = generate_sample_data(n_samples=10000)
    print(f"Dataset: {len(df)} samples, {df[TARGET_COLUMN].sum()} fraud cases")

    print("\nTraining XGBoost model...")
    model = train_model(df)

    # Save model artifact
    artifact_path = "ml_training/artifacts/xgboost_fraud_model.pkl"
    with open(artifact_path, "wb") as f:
        pickle.dump(model, f)

    print(f"\nModel saved to: {artifact_path}")
    print("Next: Run the FastAPI server — it will auto-load this model.")


if __name__ == "__main__":
    main()
