"""Offline inference for the benchmark's saved linear model."""
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _tokens(text, kind):
    text=text.lower(); words=re.findall(r'\w+',text,flags=re.UNICODE)
    word=['w:'+w for w in words]+['b:'+a+'_'+b for a,b in zip(words,words[1:])]
    chars=['c:'+text[i:i+n] for n in (2,3,4) for i in range(max(0,len(text)-n+1))]
    return word if kind=='word' else chars if kind=='char' else word+chars


class Classifier:
    def __init__(self, model_dir=None):
        model_dir=Path(model_dir or ROOT/'models'/'selected_brazil_group')
        self.meta=json.loads((model_dir/'metadata.json').read_text(encoding='utf-8'))
        with np.load(model_dir/'weights.npz') as data:
            self.w=data['w'];self.b=data['b'];self.idf=data['idf']
        self.categories={int(k):v for k,v in json.loads((ROOT/'config/categories.json').read_text(encoding='utf-8')).items()}

    def score(self, transaction):
        """Return label, uncalibrated top softmax score, and known token count."""
        from collections import Counter
        text=str(transaction.get('destinatario') or '')
        generated=_tokens(text,self.meta['kind'])
        counts=Counter(self.meta['vocab'][t] for t in generated if t in self.meta['vocab'])
        known_alpha=sum(t in self.meta['vocab'] and len(t[2:])>=3 and t[2:].isalpha() for t in generated)
        ix=np.fromiter(counts.keys(),dtype=np.int32)
        x=np.fromiter(counts.values(),dtype=np.float32)*self.idf[ix]
        norm=np.linalg.norm(x)
        if norm: x/=norm
        scores=self.w[:,ix]@x+self.b
        z=np.exp(scores-scores.max());z/=z.sum()
        label=int(self.meta['classes'][int(np.argmax(z))])
        return label,float(z.max()),known_alpha

    def predict(self, transaction):
        """Accept valor, data, horario, destinatario. Missing fields are allowed."""
        label,_,_=self.score(transaction)
        return {'categoria':label,'nome_categoria':self.categories[label],
                'confianca':None}


if __name__=='__main__':
    import sys
    print(json.dumps(Classifier().predict(json.loads(sys.stdin.read())),ensure_ascii=False))
