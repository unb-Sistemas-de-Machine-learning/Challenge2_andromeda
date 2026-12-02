"""Explicit-input loader for the separate stage-2 experimental pipelines."""

import json
from pathlib import Path

import numpy as np

from scripts.improve_unseen_generalization import FEATURE_SETS, TextVectorizer, add_amount
from scripts.run_benchmark import Linear


class Stage2Classifier:
    def __init__(self, model_dir):
        path = Path(model_dir)
        self.metadata = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
        self.variant = self.metadata["variant"]
        if tuple(self.metadata["features"]) != FEATURE_SETS[self.variant]:
            raise ValueError("Lista de atributos inválida no artefato")
        self.vectorizer = TextVectorizer(self.metadata["config"], self.metadata["classes"])
        self.vectorizer.vocab = self.metadata["vocab"]
        self.scaler = self.metadata["scaler"]
        if (self.variant == "A") != (self.scaler is None):
            raise ValueError("Escala de valor incompatível com a variante")
        with np.load(path / "weights.npz") as weights:
            self.vectorizer.idf = weights["idf"]
            self.model = Linear("logistic", self.metadata["config"]["alpha"],
                                classes=self.metadata["classes"])
            self.model.w = weights["w"]
            self.model.b = weights["b"]

    def predict(self, destinatario, valor_brl=None):
        if not isinstance(destinatario, str) or not destinatario.strip():
            raise ValueError("Destinatário vazio")
        row = {"destinatario": destinatario, "categoria": ""}
        if self.variant == "B":
            if valor_brl is None or float(valor_brl) <= 0:
                raise ValueError("Valor positivo é obrigatório para a variante B")
            row["valor_brl"] = float(valor_brl)
        x = self.vectorizer.transform([row])
        if self.scaler is not None:
            x = add_amount(x, [row], self.scaler, len(self.vectorizer.vocab))
        prediction, scores = self.model.predict(x)
        return {"categoria": str(prediction[0]), "pontuacao_nao_calibrada": float(scores[0])}
