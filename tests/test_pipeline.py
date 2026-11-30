import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_benchmark import sample_zip, split, CLASSES, rule
from src.inference.predict import Classifier


class PipelineTest(unittest.TestCase):
    def test_merchant_holdout_disjoint(self):
        rows=sample_zip(15)
        train,val,test=split([r for r in rows if r['cohort']=='Brazil'],'merchant_holdout')
        groups=[{r['merchant'] for r in part} for part in (train,val,test)]
        self.assertFalse(groups[0]&groups[1]);self.assertFalse(groups[0]&groups[2]);self.assertFalse(groups[1]&groups[2])

    def test_mapping_and_rules(self):
        self.assertEqual(CLASSES,[1,2,4,5])
        self.assertEqual(rule('Amazon Fresh'),5)  # known ambiguous rule, measured as an error

    def test_inference_contract(self):
        output=Classifier().predict({'destinatario':'Taco Bell','valor':None,'data':None,'horario':None})
        self.assertEqual(set(output),{'categoria','nome_categoria','confianca'})
        self.assertIn(output['categoria'],CLASSES)
        self.assertIsNone(output['confianca'])


if __name__=='__main__': unittest.main()
