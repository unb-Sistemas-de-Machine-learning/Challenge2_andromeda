"""Standalone inference loader for a synthetic-data experimental classifier."""

import json
from pathlib import Path

import numpy as np

from scripts.run_benchmark import Linear, Vectorizer
from scripts.train_synthetic_expense import clean_text


class ExperimentalSyntheticClassifier:
    def __init__(self, model_dir):
        model_dir = Path(model_dir)
        self.metadata = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
        if self.metadata["fields"] != "description" or self.metadata["features"] != ["destinatario"]:
            raise ValueError("Artefato não corresponde ao modelo experimental baseado só em texto")
        with np.load(model_dir / "weights.npz") as values:
            self.vectorizer = Vectorizer(self.metadata["kind"], self.metadata["fields"])
            self.vectorizer.vocab = self.metadata["vocab"]
            self.vectorizer.idf = values["idf"]
            self.model = Linear("logistic", self.metadata["alpha"], classes=self.metadata["classes"])
            self.model.w = values["w"]
            self.model.b = values["b"]

    def predict(self, destinatario):
        if not isinstance(destinatario, str) or not destinatario.strip():
            raise ValueError("Destinatário precisa ser texto não vazio")
        text = clean_text(destinatario, self.metadata["classes"])
        if not text:
            raise ValueError("Destinatário vazio após retirar nomes de categorias")
        prediction, score = self.model.predict(self.vectorizer.transform([{"text": text}]))
        return {"categoria": str(prediction[0]), "pontuacao_nao_calibrada": float(score[0])}
