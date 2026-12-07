"""Reusable text features and candidate models for FinApp transaction classification.

The TF-IDF vocabulary and document frequencies are fitted on unique merchant
names from the training partition, not on repeated transaction rows. This
matches the grouped-by-merchant evaluation objective.
"""

from __future__ import annotations

from collections import Counter
import unicodedata

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline


REQUIRED_INPUT_COLUMNS = ("description_norm", "amount")


def normalize_group_key(value: object) -> str:
    """Return a stable merchant key consistent with dataset grouping."""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


def _validate_frame(X: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(X, pd.DataFrame):
        raise TypeError("A entrada do modelo deve ser um pandas.DataFrame.")
    missing = set(REQUIRED_INPUT_COLUMNS) - set(X.columns)
    if missing:
        raise ValueError(f"Colunas ausentes na entrada: {sorted(missing)}")

    frame = X.loc[:, list(REQUIRED_INPUT_COLUMNS)].copy()
    frame["description_norm"] = frame["description_norm"].fillna("").map(
        lambda value: " ".join(unicodedata.normalize("NFKC", str(value)).split())
    )
    if frame["description_norm"].str.strip().eq("").any():
        raise ValueError("Existem descrições vazias.")

    frame["amount"] = pd.to_numeric(frame["amount"], errors="raise")
    amounts = frame["amount"].to_numpy(dtype=np.float64)
    if not np.isfinite(amounts).all():
        raise ValueError("Existem valores financeiros não finitos.")
    return frame


class TransactionTextFeatures(BaseEstimator, TransformerMixin):
    """TF-IDF text representation, optionally augmented with log amount.

    Supported representations:
      * word: word unigrams and bigrams;
      * char24: character n-grams 2-4;
      * char35: character n-grams 3-5;
      * combined: word unigrams/bigrams concatenated with character 2-4.

    Vectorizers are fitted on distinct merchant descriptions from X. Inference
    accepts the stable raw contract: description_norm and amount. The amount is
    ignored when use_amount=False.
    """

    def __init__(
        self,
        representation: str = "combined",
        use_amount: bool = False,
        min_df: int = 2,
        max_word_features: int = 6000,
        max_char_features: int = 12000,
    ):
        self.representation = representation
        self.use_amount = use_amount
        self.min_df = min_df
        self.max_word_features = max_word_features
        self.max_char_features = max_char_features

    def fit(self, X: pd.DataFrame, y=None):
        frame = _validate_frame(X)
        if self.representation not in {"word", "char24", "char35", "combined"}:
            raise ValueError(f"Representação desconhecida: {self.representation}")
        if self.min_df < 1:
            raise ValueError("min_df deve ser >= 1.")

        # One document per distinct merchant avoids treating 20 repeated
        # transactions as 20 independent documents for document frequency.
        unique_texts = sorted({normalize_group_key(value) for value in frame["description_norm"]})
        if len(unique_texts) < self.min_df:
            raise ValueError("Estabelecimentos insuficientes para ajustar o TF-IDF.")

        self.word_vectorizer_ = None
        self.char_vectorizer_ = None

        if self.representation in {"word", "combined"}:
            self.word_vectorizer_ = TfidfVectorizer(
                analyzer="word",
                ngram_range=(1, 2),
                min_df=self.min_df,
                max_features=self.max_word_features,
                sublinear_tf=True,
                strip_accents="unicode",
                lowercase=True,
                dtype=np.float32,
            )
            self.word_vectorizer_.fit(unique_texts)

        if self.representation in {"char24", "combined"}:
            self.char_vectorizer_ = TfidfVectorizer(
                analyzer="char",
                ngram_range=(2, 4),
                min_df=self.min_df,
                max_features=self.max_char_features,
                sublinear_tf=True,
                strip_accents="unicode",
                lowercase=True,
                dtype=np.float32,
            )
            self.char_vectorizer_.fit(unique_texts)
        elif self.representation == "char35":
            self.char_vectorizer_ = TfidfVectorizer(
                analyzer="char",
                ngram_range=(3, 5),
                min_df=self.min_df,
                max_features=self.max_char_features,
                sublinear_tf=True,
                strip_accents="unicode",
                lowercase=True,
                dtype=np.float32,
            )
            self.char_vectorizer_.fit(unique_texts)

        if self.use_amount:
            transformed = self._transform_amount(frame["amount"].to_numpy(dtype=np.float64))
            self.amount_mean_ = float(transformed.mean())
            self.amount_scale_ = float(transformed.std()) or 1.0
        return self

    @staticmethod
    def _transform_amount(amounts: np.ndarray) -> np.ndarray:
        # Signed log transform supports both debit and credit conventions.
        return np.sign(amounts) * np.log1p(np.abs(amounts))

    def transform(self, X: pd.DataFrame):
        if not hasattr(self, "word_vectorizer_"):
            raise RuntimeError("O transformador precisa ser ajustado antes da inferência.")
        frame = _validate_frame(X)
        texts = frame["description_norm"].tolist()
        matrices = []

        if self.word_vectorizer_ is not None:
            matrices.append(self.word_vectorizer_.transform(texts))
        if self.char_vectorizer_ is not None:
            matrices.append(self.char_vectorizer_.transform(texts))

        if len(matrices) == 1:
            result = matrices[0]
        else:
            result = hstack(matrices, format="csr", dtype=np.float32)

        if self.use_amount:
            values = self._transform_amount(frame["amount"].to_numpy(dtype=np.float64))
            values = (values - self.amount_mean_) / self.amount_scale_
            values = np.clip(values, -3.0, 3.0).astype(np.float32).reshape(-1, 1)
            result = hstack([result, csr_matrix(values)], format="csr", dtype=np.float32)

        return result

    def get_feature_names_out(self, input_features=None):
        names = []
        if self.word_vectorizer_ is not None:
            names.extend(
                f"word__{name}" for name in self.word_vectorizer_.get_feature_names_out()
            )
        if self.char_vectorizer_ is not None:
            names.extend(
                f"char__{name}" for name in self.char_vectorizer_.get_feature_names_out()
            )
        if self.use_amount:
            names.append("numeric__signed_log_amount")
        return np.asarray(names, dtype=object)


def candidate_specs() -> list[dict]:
    """Predeclared candidates; the grouped CV, never the test set, selects one."""
    return [
        {"name": "logreg_word_c1", "representation": "word", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": False},
        {"name": "logreg_char24_c1", "representation": "char24", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": False},
        {"name": "logreg_char35_c1", "representation": "char35", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": False},
        {"name": "logreg_combined_c1", "representation": "combined", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": False},
        {"name": "logreg_combined_c1_balanced", "representation": "combined", "algorithm": "logistic_regression", "C": 1.0, "class_weight": "balanced", "use_amount": False},
        {"name": "logreg_combined_c03", "representation": "combined", "algorithm": "logistic_regression", "C": 0.3, "class_weight": None, "use_amount": False},
        {"name": "logreg_combined_c10", "representation": "combined", "algorithm": "logistic_regression", "C": 10.0, "class_weight": None, "use_amount": False},
        {"name": "logreg_combined_amount_c1", "representation": "combined", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": True},
        {"name": "logreg_char24_amount_c1", "representation": "char24", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None, "use_amount": True},
        {"name": "sgd_combined_alpha_1e4", "representation": "combined", "algorithm": "sgd_log_loss", "alpha": 1e-4, "class_weight": None, "use_amount": False},
        {"name": "complement_nb_char24_alpha_01", "representation": "char24", "algorithm": "complement_nb", "alpha": 0.1, "class_weight": None, "use_amount": False},
        {"name": "complement_nb_combined_alpha_01", "representation": "combined", "algorithm": "complement_nb", "alpha": 0.1, "class_weight": None, "use_amount": False},
    ]


def build_model(spec: dict, random_state: int = 42) -> Pipeline:
    """Build a complete, serializable sklearn pipeline for a candidate."""
    algorithm = spec["algorithm"]
    if algorithm == "logistic_regression":
        classifier = LogisticRegression(
            C=float(spec["C"]),
            class_weight=spec.get("class_weight"),
            max_iter=3000,
            solver="lbfgs",
            random_state=random_state,
        )
    elif algorithm == "sgd_log_loss":
        classifier = SGDClassifier(
            loss="log_loss",
            alpha=float(spec["alpha"]),
            class_weight=spec.get("class_weight"),
            max_iter=3000,
            tol=1e-4,
            random_state=random_state,
        )
    elif algorithm == "complement_nb":
        if spec.get("use_amount"):
            raise ValueError("ComplementNB não aceita a feature numérica padronizada.")
        classifier = ComplementNB(alpha=float(spec["alpha"]))
    else:
        raise ValueError(f"Algoritmo desconhecido: {algorithm}")

    features = TransactionTextFeatures(
        representation=spec["representation"],
        use_amount=bool(spec.get("use_amount", False)),
    )
    return Pipeline([("features", features), ("classifier", classifier)])


def calculate_metrics(y_true, y_pred, labels: list[str]) -> dict:
    from sklearn.metrics import (
        accuracy_score,
        balanced_accuracy_score,
        classification_report,
        f1_score,
        precision_score,
        recall_score,
    )

    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "precision_macro": float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "f1_weighted": float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0)),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=labels,
            target_names=labels,
            output_dict=True,
            zero_division=0,
        ),
    }


def collapse_by_group(frame: pd.DataFrame, predictions) -> tuple[list[str], list[str], list[str]]:
    """Create one deterministic majority-vote prediction per merchant."""
    if len(frame) != len(predictions):
        raise ValueError("Quantidade de previsões diferente da quantidade de registros.")

    grouped: dict[str, dict] = {}
    for description, truth, prediction in zip(
        frame["description_norm"].tolist(),
        frame["category"].tolist(),
        list(predictions),
    ):
        key = normalize_group_key(description)
        item = grouped.setdefault(key, {"truth": truth, "predictions": Counter()})
        if item["truth"] != truth:
            raise ValueError(f"Estabelecimento com rótulos conflitantes: {description!r}")
        item["predictions"][str(prediction)] += 1

    group_names = sorted(grouped)
    y_true, y_pred = [], []
    for key in group_names:
        item = grouped[key]
        counts = item["predictions"]
        max_count = max(counts.values())
        winners = sorted(label for label, count in counts.items() if count == max_count)
        y_true.append(item["truth"])
        y_pred.append(winners[0])
    return y_true, y_pred, group_names
