"""Importable inference contract for the MoneyData baseline."""
import json
from pathlib import Path

from .predict import Classifier, ROOT


class BankExpenseClassifier:
    def __init__(self, model_dir=None):
        self.model=Classifier(model_dir or ROOT/'models'/'bank_transactions_v1')
        self.threshold=self.model.meta['validation_score_threshold']

    def predict(self, description):
        if not isinstance(description,str) or not description.strip():
            return {'categoria':None,'nome_categoria':None,'confianca':None,'requer_revisao':True}
        label,score,known=self.model.score({'destinatario':description})
        if known==0 or self.threshold is None or score<self.threshold:
            return {'categoria':None,'nome_categoria':None,'confianca':None,'requer_revisao':True}
        return {'categoria':label,'nome_categoria':self.model.categories[label],
                'confianca':None,'requer_revisao':True}


def predict(description):
    return BankExpenseClassifier().predict(description)


if __name__=='__main__':
    import sys
    print(json.dumps(predict(sys.stdin.read().strip()),ensure_ascii=False))
