import os
import sys
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

"""
SupportPilot — Module 1: AI Classification Agent
=================================================
Complete training pipeline:
  1. Data loading & EDA
  2. Text preprocessing
  3. Feature engineering (TF-IDF + Sentence-Transformer embeddings)
  4. Multi-model training for 4 targets (category, subcategory, priority, sentiment)
     - Intent == subcategory, so one model serves both.
  5. Cross-validated evaluation with metrics & confusion matrices
  6. Best-model selection and saving to models/ticket_classifier.pkl

Usage:
    python train_model.py
"""

import os
import re
import string
import warnings
import time

import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from wordcloud import WordCloud

from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC, SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    f1_score,
    make_scorer,
)
from xgboost import XGBClassifier
from sentence_transformers import SentenceTransformer

import nltk

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "Data", "knowledge_base_tickets.json")
MODELS_DIR = os.path.join(BASE_DIR, "models")
PLOTS_DIR = os.path.join(BASE_DIR, "outputs", "plots")
REPORTS_DIR = os.path.join(BASE_DIR, "outputs", "reports")

RANDOM_STATE = 42
TEST_SIZE = 0.2
CV_FOLDS = 5
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

# Targets to train (intent is identical to subcategory — reuse its model)
TARGETS = ["category", "subcategory", "priority", "sentiment"]


def ensure_dirs():
    """Create output directories if they don't exist."""
    for d in [MODELS_DIR, PLOTS_DIR, REPORTS_DIR]:
        os.makedirs(d, exist_ok=True)


# ═══════════════════════════════════════════════
# 1. DATA LOADING & EDA
# ═══════════════════════════════════════════════
def load_data():
    """Load and return the dataset."""
    print("=" * 70)
    print("  STEP 1: DATA LOADING & EXPLORATORY DATA ANALYSIS")
    print("=" * 70)

    if DATA_PATH.endswith(".json"):
        df = pd.read_json(DATA_PATH)
    else:
        df = pd.read_csv(DATA_PATH)
    print(f"\n✅ Loaded {len(df)} rows × {len(df.columns)} columns from {DATA_PATH}")
    print(f"\nColumns: {list(df.columns)}")
    print(f"\nMissing values:\n{df.isnull().sum()}")
    print(f"\nDuplicate rows: {df.duplicated().sum()}")
    print(f"\nData types:\n{df.dtypes}")
    return df


def run_eda(df):
    """Generate comprehensive EDA plots and statistics."""
    print("\n📊 Generating EDA visualizations...")

    # --- Message length analysis ---
    df["msg_length"] = df["customer_message"].str.len()
    df["word_count"] = df["customer_message"].str.split().str.len()
    print(f"\nMessage length stats:")
    print(f"  Characters: min={df['msg_length'].min()}, max={df['msg_length'].max()}, "
          f"mean={df['msg_length'].mean():.1f}")
    print(f"  Words: min={df['word_count'].min()}, max={df['word_count'].max()}, "
          f"mean={df['word_count'].mean():.1f}")

    # --- 1. Target distributions ---
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle("Target Variable Distributions", fontsize=16, fontweight="bold")

    for ax, target in zip(axes.ravel(), TARGETS):
        counts = df[target].value_counts()
        colors = sns.color_palette("viridis", len(counts))
        counts.plot(kind="barh" if len(counts) > 8 else "bar", ax=ax, color=colors)
        ax.set_title(f"{target.title()} Distribution ({len(counts)} classes)", fontweight="bold")
        ax.set_xlabel("Count")
        for i, v in enumerate(counts.values):
            if len(counts) > 8:
                ax.text(v + 0.3, i, str(v), va="center", fontsize=8)
            else:
                ax.text(i, v + 0.3, str(v), ha="center", fontsize=9)

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "01_target_distributions.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 01_target_distributions.png")

    # --- 2. Category x Priority heatmap ---
    fig, axes = plt.subplots(1, 2, figsize=(18, 7))
    ct1 = pd.crosstab(df["category"], df["priority"])
    priority_order = ["Low", "Medium", "High", "Critical"]
    ct1 = ct1.reindex(columns=[c for c in priority_order if c in ct1.columns])
    sns.heatmap(ct1, annot=True, fmt="d", cmap="YlOrRd", ax=axes[0])
    axes[0].set_title("Category × Priority", fontweight="bold")

    ct2 = pd.crosstab(df["category"], df["sentiment"])
    sns.heatmap(ct2, annot=True, fmt="d", cmap="RdYlGn_r", ax=axes[1])
    axes[1].set_title("Category × Sentiment", fontweight="bold")

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "02_category_cross_analysis.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 02_category_cross_analysis.png")

    # --- 3. AI confidence distribution ---
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    axes[0].hist(df["ai_confidence"], bins=20, color="steelblue", edgecolor="black", alpha=0.8)
    axes[0].set_title("AI Confidence Distribution", fontweight="bold")
    axes[0].set_xlabel("Confidence Score")
    axes[0].set_ylabel("Count")
    axes[0].axvline(df["ai_confidence"].mean(), color="red", linestyle="--",
                    label=f"Mean: {df['ai_confidence'].mean():.2f}")
    axes[0].legend()

    df.boxplot(column="ai_confidence", by="category", ax=axes[1], rot=45)
    axes[1].set_title("AI Confidence by Category", fontweight="bold")
    axes[1].set_xlabel("Category")
    plt.suptitle("")

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "03_confidence_analysis.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 03_confidence_analysis.png")

    # --- 4. Message length distribution ---
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].hist(df["msg_length"], bins=25, color="coral", edgecolor="black", alpha=0.8)
    axes[0].set_title("Message Length (Characters)", fontweight="bold")
    axes[0].set_xlabel("Characters")

    axes[1].hist(df["word_count"], bins=20, color="mediumseagreen", edgecolor="black", alpha=0.8)
    axes[1].set_title("Message Length (Words)", fontweight="bold")
    axes[1].set_xlabel("Words")

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "04_message_length.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 04_message_length.png")

    # --- 5. Word Cloud ---
    all_text = " ".join(df["customer_message"].values)
    wc = WordCloud(width=1200, height=600, background_color="white",
                   colormap="viridis", max_words=150).generate(all_text)
    fig, ax = plt.subplots(figsize=(14, 7))
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    ax.set_title("Word Cloud — Customer Messages", fontsize=16, fontweight="bold")
    plt.savefig(os.path.join(PLOTS_DIR, "05_wordcloud.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 05_wordcloud.png")

    # --- 6. Escalation & Ticket Status ---
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    df["escalation_required"].value_counts().plot(
        kind="pie", autopct="%1.1f%%", colors=["#2ecc71", "#e74c3c"], ax=axes[0]
    )
    axes[0].set_title("Escalation Required", fontweight="bold")
    axes[0].set_ylabel("")

    status_counts = df["ticket_status"].value_counts()
    status_counts.plot(kind="bar", color=sns.color_palette("Set2", len(status_counts)), ax=axes[1])
    axes[1].set_title("Ticket Status Distribution", fontweight="bold")
    axes[1].set_xlabel("")
    for i, v in enumerate(status_counts.values):
        axes[1].text(i, v + 0.5, str(v), ha="center", fontsize=10)

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "06_escalation_status.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 06_escalation_status.png")

    # --- Print class distribution summary ---
    print("\n" + "─" * 50)
    print("CLASS DISTRIBUTION SUMMARY")
    print("─" * 50)
    for target in TARGETS:
        vc = df[target].value_counts()
        print(f"\n{target.upper()} ({len(vc)} classes):")
        for cls, cnt in vc.items():
            pct = cnt / len(df) * 100
            bar = "█" * int(pct / 2)
            print(f"  {cls:<35s} {cnt:>4d}  ({pct:5.1f}%)  {bar}")

    # Confirm intent == subcategory
    if (df["intent"] == df["subcategory"]).all():
        print("\n⚠️  Confirmed: 'intent' is identical to 'subcategory' → training one model for both.")

    return df


# ═══════════════════════════════════════════════
# 2. TEXT PREPROCESSING
# ═══════════════════════════════════════════════
def preprocess_text(text):
    """Clean and normalize text."""
    text = text.lower()
    text = re.sub(r"[^a-z\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def preprocess_dataframe(df):
    """Apply text preprocessing to the dataframe."""
    print("\n" + "=" * 70)
    print("  STEP 2: TEXT PREPROCESSING")
    print("=" * 70)
    df["clean_message"] = df["customer_message"].apply(preprocess_text)
    print(f"  ✅ Preprocessed {len(df)} messages")
    print(f"  Sample: '{df['customer_message'].iloc[0]}'")
    print(f"       → '{df['clean_message'].iloc[0]}'")
    return df


# ═══════════════════════════════════════════════
# 3. FEATURE ENGINEERING
# ═══════════════════════════════════════════════
def generate_features(df):
    """Generate TF-IDF and sentence-transformer embedding features."""
    print("\n" + "=" * 70)
    print("  STEP 3: FEATURE ENGINEERING")
    print("=" * 70)

    # --- TF-IDF Features ---
    print("\n🔤 Generating TF-IDF features...")
    tfidf = TfidfVectorizer(
        max_features=3000,
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.95,
        sublinear_tf=True,
    )
    X_tfidf = tfidf.fit_transform(df["clean_message"])
    print(f"  ✅ TF-IDF shape: {X_tfidf.shape}")
    print(f"  Top features: {tfidf.get_feature_names_out()[:20].tolist()}")

    # --- Sentence Embeddings ---
    print(f"\n🧠 Generating sentence embeddings ({EMBEDDING_MODEL_NAME})...")
    print("  (This downloads ~80MB on first run, runs on CPU)")
    st_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    X_embeddings = st_model.encode(
        df["clean_message"].tolist(),
        show_progress_bar=True,
        batch_size=32,
    )
    X_embeddings = np.array(X_embeddings)
    print(f"  ✅ Embeddings shape: {X_embeddings.shape}")

    return X_tfidf, X_embeddings, tfidf


# ═══════════════════════════════════════════════
# 4. MODEL TRAINING & EVALUATION
# ═══════════════════════════════════════════════
def get_models(n_classes=None):
    """Return the classifiers to train."""
    xgb_params = dict(
        n_estimators=200, max_depth=6, learning_rate=0.1,
        use_label_encoder=False, eval_metric="mlogloss",
        random_state=RANDOM_STATE, verbosity=0,
    )
    if n_classes is not None and n_classes > 2:
        xgb_params["num_class"] = n_classes
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=2000, class_weight="balanced", random_state=RANDOM_STATE, C=1.0
        ),
        "SVM (Linear)": LinearSVC(
            max_iter=5000, class_weight="balanced", random_state=RANDOM_STATE, C=1.0, dual="auto"
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=200, class_weight="balanced", random_state=RANDOM_STATE,
            max_depth=None, min_samples_split=3,
        ),
        "XGBoost": XGBClassifier(**xgb_params),
    }


def safe_cross_val(model, X, y, cv_folds, scorer):
    """Run cross-validation, reducing folds if class counts are too low."""
    min_class_count = pd.Series(y).value_counts().min()
    actual_folds = min(cv_folds, min_class_count)
    if actual_folds < 2:
        return np.array([0.0])
    skf = StratifiedKFold(n_splits=actual_folds, shuffle=True, random_state=RANDOM_STATE)
    try:
        scores = cross_val_score(model, X, y, cv=skf, scoring=scorer, n_jobs=-1)
        return scores
    except Exception:
        return np.array([0.0])


def train_and_evaluate(X_train, X_test, y_train, y_test, target_name, feature_name, n_classes=None):
    """Train all models on a given feature set for a given target."""
    models = get_models(n_classes=n_classes)
    results = []
    trained_models = {}

    scorer = make_scorer(f1_score, average="weighted", zero_division=0)

    for model_name, model in models.items():
        try:
            # Train
            model.fit(X_train, y_train)
            # Predict
            y_pred = model.predict(X_test)
            # Metrics
            acc = accuracy_score(y_test, y_pred)
            f1_w = f1_score(y_test, y_pred, average="weighted", zero_division=0)
            f1_m = f1_score(y_test, y_pred, average="macro", zero_division=0)
            # Cross-validation
            cv_scores = safe_cross_val(model.__class__(**model.get_params()), X_train, y_train,
                                       CV_FOLDS, scorer)
            results.append({
                "Target": target_name,
                "Features": feature_name,
                "Model": model_name,
                "Accuracy": acc,
                "F1 (Weighted)": f1_w,
                "F1 (Macro)": f1_m,
                "CV Mean F1": cv_scores.mean(),
                "CV Std": cv_scores.std(),
            })
            trained_models[f"{model_name}_{feature_name}"] = {
                "model": model,
                "y_pred": y_pred,
                "accuracy": acc,
                "f1_weighted": f1_w,
            }
        except Exception as e:
            print(f"    ⚠️  {model_name} failed: {e}")
            results.append({
                "Target": target_name,
                "Features": feature_name,
                "Model": model_name,
                "Accuracy": 0.0,
                "F1 (Weighted)": 0.0,
                "F1 (Macro)": 0.0,
                "CV Mean F1": 0.0,
                "CV Std": 0.0,
            })

    return results, trained_models


def train_all_targets(df, X_tfidf, X_embeddings):
    """Train models for all targets on both feature sets."""
    print("\n" + "=" * 70)
    print("  STEP 4: MODEL TRAINING & EVALUATION")
    print("=" * 70)

    all_results = []
    best_models = {}
    label_encoders = {}

    for target in TARGETS:
        print(f"\n{'─' * 60}")
        print(f"  TARGET: {target.upper()} ({df[target].nunique()} classes)")
        print(f"{'─' * 60}")

        # Encode labels
        le = LabelEncoder()
        y = le.fit_transform(df[target])
        label_encoders[target] = le
        print(f"  Classes: {list(le.classes_)}")

        # Handle stratified split — ensure min 2 samples per class in train
        min_class = pd.Series(y).value_counts().min()
        test_size = TEST_SIZE
        if min_class < 3:
            test_size = max(0.1, 1.0 / min_class) if min_class > 1 else 0.15
            print(f"  ⚠️  Small class detected (min={min_class}), adjusting test_size={test_size:.2f}")

        # Split — use category for stratification base when possible
        try:
            train_idx, test_idx = train_test_split(
                np.arange(len(y)), test_size=test_size, stratify=y, random_state=RANDOM_STATE
            )
        except ValueError:
            print(f"  ⚠️  Stratified split failed, using random split")
            train_idx, test_idx = train_test_split(
                np.arange(len(y)), test_size=test_size, random_state=RANDOM_STATE
            )

        y_train, y_test = y[train_idx], y[test_idx]
        n_classes = len(le.classes_)

        # --- TF-IDF ---
        X_tfidf_arr = X_tfidf.toarray()
        X_tfidf_train, X_tfidf_test = X_tfidf_arr[train_idx], X_tfidf_arr[test_idx]

        print(f"\n  📦 Training with TF-IDF features ({X_tfidf_train.shape[1]} dims)...")
        tfidf_results, tfidf_models = train_and_evaluate(
            X_tfidf_train, X_tfidf_test, y_train, y_test, target, "TF-IDF", n_classes=n_classes
        )
        all_results.extend(tfidf_results)

        # --- Embeddings ---
        X_emb_train, X_emb_test = X_embeddings[train_idx], X_embeddings[test_idx]

        print(f"  📦 Training with Embeddings ({X_emb_train.shape[1]} dims)...")
        emb_results, emb_models = train_and_evaluate(
            X_emb_train, X_emb_test, y_train, y_test, target, "Embeddings", n_classes=n_classes
        )
        all_results.extend(emb_results)

        # --- Find best model for this target ---
        all_models = {**tfidf_models, **emb_models}
        best_key = max(all_models, key=lambda k: all_models[k]["f1_weighted"])
        best = all_models[best_key]
        best_models[target] = {
            "model": best["model"],
            "key": best_key,
            "accuracy": best["accuracy"],
            "f1_weighted": best["f1_weighted"],
            "feature_type": "Embeddings" if "Embeddings" in best_key else "TF-IDF",
            "y_test": y_test,
            "y_pred": best["y_pred"],
            "test_idx": test_idx,
        }

        print(f"\n  🏆 BEST for {target}: {best_key}")
        print(f"     Accuracy: {best['accuracy']:.4f}  |  F1 (Weighted): {best['f1_weighted']:.4f}")

    return all_results, best_models, label_encoders


# ═══════════════════════════════════════════════
# 5. RESULTS & VISUALIZATIONS
# ═══════════════════════════════════════════════
def display_results(all_results, best_models, label_encoders, df):
    """Print comparison tables and generate evaluation plots."""
    print("\n" + "=" * 70)
    print("  STEP 5: RESULTS & MODEL COMPARISON")
    print("=" * 70)

    results_df = pd.DataFrame(all_results)

    # --- Print comparison table per target ---
    for target in TARGETS:
        target_df = results_df[results_df["Target"] == target].copy()
        target_df = target_df.sort_values("F1 (Weighted)", ascending=False)
        print(f"\n{'─' * 60}")
        print(f"  {target.upper()} — Model Comparison")
        print(f"{'─' * 60}")
        display_cols = ["Model", "Features", "Accuracy", "F1 (Weighted)", "F1 (Macro)", "CV Mean F1"]
        print(target_df[display_cols].to_string(index=False, float_format="%.4f"))

    # Save full results to CSV
    results_df.to_csv(os.path.join(REPORTS_DIR, "model_comparison.csv"), index=False)
    print(f"\n  ✅ Saved: outputs/reports/model_comparison.csv")

    # --- Confusion matrices for best models ---
    fig, axes = plt.subplots(2, 2, figsize=(18, 16))
    fig.suptitle("Confusion Matrices — Best Models", fontsize=16, fontweight="bold")

    for ax, target in zip(axes.ravel(), TARGETS):
        info = best_models[target]
        le = label_encoders[target]
        class_names = le.classes_

        # Only include classes present in test or predictions
        present_labels = sorted(set(info["y_test"]) | set(info["y_pred"]))
        cm = confusion_matrix(info["y_test"], info["y_pred"], labels=present_labels)
        present_names = [class_names[i] for i in present_labels]

        if len(present_names) > 15:
            sns.heatmap(cm, cmap="Blues", ax=ax, cbar=True, fmt="d", annot=True, annot_kws={"size": 5})
            ax.set_xticklabels(range(len(present_names)), fontsize=5, rotation=90)
            ax.set_yticklabels(range(len(present_names)), fontsize=5, rotation=0)
        else:
            sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax,
                        xticklabels=present_names, yticklabels=present_names)
            ax.tick_params(axis="x", rotation=45, labelsize=8)
            ax.tick_params(axis="y", rotation=0, labelsize=8)

        ax.set_title(
            f"{target.title()} — {info['key']}\n"
            f"Acc: {info['accuracy']:.3f} | F1: {info['f1_weighted']:.3f}",
            fontweight="bold", fontsize=10,
        )
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "07_confusion_matrices.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 07_confusion_matrices.png")

    # --- Bar chart: F1 comparison ---
    fig, axes = plt.subplots(2, 2, figsize=(18, 12))
    fig.suptitle("Model F1 Score Comparison by Target", fontsize=16, fontweight="bold")

    for ax, target in zip(axes.ravel(), TARGETS):
        target_df = results_df[results_df["Target"] == target].copy()
        target_df["Label"] = target_df["Model"] + "\n(" + target_df["Features"] + ")"
        target_df = target_df.sort_values("F1 (Weighted)", ascending=True)
        colors = ["#e74c3c" if "TF-IDF" in feat else "#3498db" for feat in target_df["Features"]]
        ax.barh(target_df["Label"], target_df["F1 (Weighted)"], color=colors, edgecolor="black", alpha=0.85)
        ax.set_title(f"{target.title()}", fontweight="bold")
        ax.set_xlabel("F1 Score (Weighted)")
        ax.set_xlim(0, 1.05)
        for i, (_, row) in enumerate(target_df.iterrows()):
            ax.text(row["F1 (Weighted)"] + 0.01, i, f"{row['F1 (Weighted)']:.3f}", va="center", fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "08_f1_comparison.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  ✅ Saved: 08_f1_comparison.png")

    # --- Classification reports for best models ---
    print("\n" + "─" * 60)
    print("  DETAILED CLASSIFICATION REPORTS (Best Models)")
    print("─" * 60)
    for target in TARGETS:
        info = best_models[target]
        le = label_encoders[target]
        print(f"\n{'━' * 50}")
        print(f"  {target.upper()} — {info['key']}")
        print(f"{'━' * 50}")

        # Use only labels present in test/predictions
        present_labels = sorted(set(info["y_test"]) | set(info["y_pred"]))
        present_names = [le.classes_[i] for i in present_labels]

        report = classification_report(
            info["y_test"], info["y_pred"],
            labels=present_labels,
            target_names=present_names,
            zero_division=0,
        )
        print(report)
        # Save report to CSV
        report_dict = classification_report(
            info["y_test"], info["y_pred"],
            labels=present_labels,
            target_names=present_names,
            output_dict=True,
            zero_division=0,
        )
        report_df = pd.DataFrame(report_dict).transpose()
        report_df.to_csv(os.path.join(REPORTS_DIR, f"classification_report_{target}.csv"))

    return results_df


# ═══════════════════════════════════════════════
# 6. SAVE MODELS
# ═══════════════════════════════════════════════
def save_pipeline(best_models, label_encoders, tfidf_vectorizer, results_df):
    """Save the best models, encoders, and metadata to a single pickle file."""
    print("\n" + "=" * 70)
    print("  STEP 6: SAVING MODELS")
    print("=" * 70)

    pipeline = {
        "models": {},
        "label_encoders": {},
        "tfidf_vectorizer": tfidf_vectorizer,
        "embedding_model_name": EMBEDDING_MODEL_NAME,
        "targets": TARGETS,
        "metadata": {
            "training_date": pd.Timestamp.now().isoformat(),
            "dataset_size": 250,
            "cv_folds": CV_FOLDS,
            "test_size": TEST_SIZE,
        },
        "metrics": {},
    }

    for target in TARGETS:
        info = best_models[target]
        pipeline["models"][target] = info["model"]
        pipeline["label_encoders"][target] = label_encoders[target]
        pipeline["metrics"][target] = {
            "best_model": info["key"],
            "feature_type": info["feature_type"],
            "accuracy": float(info["accuracy"]),
            "f1_weighted": float(info["f1_weighted"]),
        }

    save_path = os.path.join(MODELS_DIR, "ticket_classifier.pkl")
    joblib.dump(pipeline, save_path)
    file_size = os.path.getsize(save_path) / (1024 * 1024)
    print(f"\n  ✅ Saved pipeline to: {save_path} ({file_size:.1f} MB)")

    # --- Final summary ---
    print("\n" + "═" * 70)
    print("  ✨ TRAINING COMPLETE — FINAL SUMMARY")
    print("═" * 70)
    print(f"\n  {'Target':<15s} {'Best Model':<40s} {'Accuracy':>10s} {'F1 (W)':>10s} {'Features':>12s}")
    print(f"  {'─' * 87}")
    for target in TARGETS:
        m = pipeline["metrics"][target]
        print(f"  {target:<15s} {m['best_model']:<40s} {m['accuracy']:>10.4f} {m['f1_weighted']:>10.4f} {m['feature_type']:>12s}")

    print(f"\n  Intent model: reuses subcategory model (they are identical)")
    print(f"  Pipeline saved to: models/ticket_classifier.pkl")
    print(f"  Plots saved to:    outputs/plots/")
    print(f"  Reports saved to:  outputs/reports/")
    print("═" * 70)

    return pipeline


# ═══════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════
def main():
    start_time = time.time()
    print("\n" + "═" * 70)
    print("  🚀 SupportPilot — Module 1: AI Classification Agent Training")
    print("═" * 70)

    ensure_dirs()

    # 1. Load & EDA
    df = load_data()
    df = run_eda(df)

    # 2. Preprocess
    df = preprocess_dataframe(df)

    # 3. Features
    X_tfidf, X_embeddings, tfidf_vectorizer = generate_features(df)

    # 4. Train & Evaluate
    all_results, best_models, label_encoders = train_all_targets(df, X_tfidf, X_embeddings)

    # 5. Display results
    results_df = display_results(all_results, best_models, label_encoders, df)

    # 6. Save
    save_pipeline(best_models, label_encoders, tfidf_vectorizer, results_df)

    elapsed = time.time() - start_time
    print(f"\n  ⏱️  Total training time: {elapsed:.1f} seconds")
    print("  🎉 Done! Run 'python app.py' to launch the web interface.\n")


if __name__ == "__main__":
    main()
