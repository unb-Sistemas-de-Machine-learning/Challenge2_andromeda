import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))

from src.data.bank_transactions import LABEL_MAP, group_key
from src.inference.bank_expense import BankExpenseClassifier
from run_benchmark import Linear, Vectorizer


class BankClassifierTests(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(LABEL_MAP['Groceries'],1)
        self.assertEqual(LABEL_MAP['Bills'],3)
        self.assertEqual(LABEL_MAP['Health'],4)
        self.assertNotIn('Amazon',LABEL_MAP)
        self.assertEqual(group_key('TESCO STORE 3033'),group_key('TESCO STORE 2960'))

    def test_train_linear_baseline(self):
        rows=[{'text':'lidl grocery','label':1},{'text':'tesco grocery','label':1},
              {'text':'uber trip','label':2},{'text':'train ticket','label':2},
              {'text':'water bill','label':3},{'text':'energy bill','label':3},
              {'text':'cinema ticket','label':5},{'text':'movie store','label':5}]
        vectorizer=Vectorizer('word').fit(rows)
        model=Linear('logistic',.01,classes=[1,2,3,5])
        model.fit(vectorizer.transform(rows),[r['label'] for r in rows],len(vectorizer.vocab))
        pred,_=model.predict(vectorizer.transform(rows))
        self.assertEqual(len(pred),len(rows))
        self.assertTrue(set(pred).issubset({1,2,3,5}))

    def test_prepared_group_isolation(self):
        root=ROOT/'data'/'processed'/'bank_transactions'
        parts={name:[json.loads(line) for line in (root/f'{name}.jsonl').read_text(encoding='utf-8').splitlines()]
               for name in ('train','validation','test')}
        for first,second in (('train','validation'),('train','test'),('validation','test')):
            self.assertFalse({r['group'] for r in parts[first]} & {r['group'] for r in parts[second]})
            self.assertFalse({r['text'].casefold() for r in parts[first]} & {r['text'].casefold() for r in parts[second]})
        self.assertTrue(all(r['label']!=4 for part in parts.values() for r in part))

    def test_inference_valid_and_invalid(self):
        classifier=BankExpenseClassifier()
        for description in ('',None,'zzzxqv 999'):
            result=classifier.predict(description)
            self.assertIsNone(result['categoria'])
            self.assertTrue(result['requer_revisao'])
        self.assertEqual(set(classifier.predict('LIDL GB')),
                         {'categoria','nome_categoria','confianca','requer_revisao'})
        data=ROOT/'data'/'processed'/'bank_transactions'/'train.jsonl'
        examples=[json.loads(line)['text'] for line in data.read_text(encoding='utf-8').splitlines()]
        accepted=[classifier.predict(s) for s in examples]
        self.assertTrue(any(r['categoria'] in {1,2,3,5} for r in accepted))
        self.assertTrue(all(r['requer_revisao'] and r['confianca'] is None for r in accepted))


if __name__=='__main__': unittest.main()
