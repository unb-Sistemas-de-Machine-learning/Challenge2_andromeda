"""Offline benchmark with NumPy linear models; see README for protocol limits."""
import collections
import csv
import io
import json
import math
import random
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LABELS = {int(k): v for k,v in json.loads((ROOT/'config/categories.json').read_text(encoding='utf-8')).items()}
MAPPING = {'Restaurant':1, 'Grocery':1, 'Gas':2, 'Healthcare':4, 'Entertainment':5, 'Retail':5}
CLASSES = sorted(set(MAPPING.values()))
SEED = 42


def sample_zip(cap=350):
    """First cap rows per class/cohort. Source is synthetic; no PII is retained."""
    buckets = collections.defaultdict(list)
    with zipfile.ZipFile(ROOT/'archive.zip') as z:
        with io.TextIOWrapper(z.open('synthetic_fraud_data.csv'), encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                category = row['merchant_category']
                if category not in MAPPING:
                    continue
                cohort = 'Brazil' if row['country'] == 'Brazil' else 'foreign'
                key = cohort, category
                if len(buckets[key]) >= cap:
                    if len(buckets) == 12 and all(len(v) >= cap for v in buckets.values()):
                        break
                    continue
                buckets[key].append({'text': row['merchant'], 'label': MAPPING[category],
                                     'source_label': category, 'merchant': row['merchant'],
                                     'amount': float(row['amount']), 'timestamp': row['timestamp'],
                                     'hour': int(row['transaction_hour']), 'cohort': cohort})
    return [item for bucket in buckets.values() for item in bucket]


def split(rows, protocol):
    rng = random.Random(SEED)
    train, val, test = [], [], []
    if protocol == 'stratified':
        by_label = collections.defaultdict(list)
        for row in rows: by_label[row['label']].append(row)
        for group in by_label.values():
            rng.shuffle(group); n = len(group); a = int(n*.6); b = int(n*.8)
            train += group[:a]; val += group[a:b]; test += group[b:]
    else:
        by_merchant = collections.defaultdict(list)
        for row in rows: by_merchant[row['merchant']].append(row)
        by_label = collections.defaultdict(list)
        for merchant, group in by_merchant.items():
            by_label[collections.Counter(r['label'] for r in group).most_common(1)[0][0]].append(merchant)
        for merchants in by_label.values():
            rng.shuffle(merchants); n=len(merchants); a=max(1,int(n*.6)); b=max(a+1,int(n*.8))
            for m in merchants[:a]: train += by_merchant[m]
            for m in merchants[a:b]: val += by_merchant[m]
            for m in merchants[b:]: test += by_merchant[m]
    return train, val, test


def tokens(text, kind):
    text = text.lower()
    words = re.findall(r'\w+', text, flags=re.UNICODE)
    if kind == 'word': return ['w:'+w for w in words] + ['b:'+a+'_'+b for a,b in zip(words,words[1:])]
    chars = ['c:'+text[i:i+n] for n in (2,3,4) for i in range(max(0,len(text)-n+1))]
    return chars if kind == 'char' else ['w:'+w for w in words] + ['b:'+a+'_'+b for a,b in zip(words,words[1:])] + chars


class Vectorizer:
    def __init__(self, kind, fields='description'):
        self.kind=kind; self.fields=fields
    def extras(self,row):
        p = self.fields
        bits=[]
        if 'amount' in p: bits += ['a:'+str(min(9,int(math.log1p(max(0,row['amount'])))))] if row.get('amount') is not None else ['a:missing']
        if 'hour' in p: bits += ['h:'+str(row['hour']//4)] if row.get('hour') is not None else ['h:missing']
        if 'time' in p and row.get('timestamp'):
            from datetime import datetime
            dt=datetime.fromisoformat(row['timestamp'])
            bits += ['d:'+str(dt.weekday()), 'm:'+str(dt.month)]
        return bits
    def fit(self,rows):
        df=collections.Counter()
        for row in rows: df.update(set(tokens(row['text'],self.kind)+self.extras(row)))
        self.vocab={token:i for i,(token,_) in enumerate(df.most_common(6000))}
        self.idf=np.array([math.log((1+len(rows))/(1+df[t]))+1 for t in self.vocab],dtype=np.float32)
        return self
    def transform(self,rows):
        out=[]
        for row in rows:
            counts=collections.Counter(self.vocab[t] for t in tokens(row['text'],self.kind)+self.extras(row) if t in self.vocab)
            ix=np.fromiter(counts.keys(),dtype=np.int32)
            x=np.fromiter(counts.values(),dtype=np.float32)*self.idf[ix]
            norm=np.linalg.norm(x)
            if norm: x/=norm
            out.append((ix,x))
        return out


class Linear:
    def __init__(self, loss, alpha=0.01, classes=None): self.loss=loss; self.alpha=alpha; self.classes=list(classes or CLASSES)
    def fit(self,x,y,d,sample_weight=None):
        self.w=np.zeros((len(self.classes),d),dtype=np.float32); self.b=np.zeros(len(self.classes),dtype=np.float32)
        weights=np.ones(len(y),dtype=np.float32) if sample_weight is None else np.asarray(sample_weight,dtype=np.float32)
        order=list(range(len(y))); rng=random.Random(SEED)
        start=time.perf_counter()
        for epoch in range(12):
            rng.shuffle(order); lr=.18/(1+epoch*.3)
            for i in order:
                ix,v=x[i]; scores=self.w[:,ix]@v+self.b; target=self.classes.index(y[i])
                if self.loss=='logistic':
                    p=np.exp(scores-scores.max()); p/=p.sum(); p[target]-=1
                    self.w[:,ix]-=lr*(weights[i]*p[:,None]*v[None,:]+self.alpha*self.w[:,ix])
                    self.b-=lr*weights[i]*p
                else:
                    others=scores.copy(); others[target]=-np.inf; wrong=int(np.argmax(others))
                    self.w[:,ix]*=(1-lr*self.alpha)
                    if 1+scores[wrong]-scores[target]>0:
                        self.w[target,ix]+=lr*weights[i]*v; self.w[wrong,ix]-=lr*weights[i]*v
                        self.b[target]+=lr*weights[i]; self.b[wrong]-=lr*weights[i]
        return time.perf_counter()-start
    def predict(self,x):
        scores=np.array([self.w[:,ix]@v+self.b for ix,v in x]); pred=np.array(self.classes)[scores.argmax(axis=1)]
        if self.loss=='logistic':
            p=np.exp(scores-scores.max(axis=1,keepdims=True)); p/=p.sum(axis=1,keepdims=True)
            return pred,p.max(axis=1)
        return pred,None
    def size(self): return self.w.nbytes+self.b.nbytes


class ComplementNB:
    def __init__(self,classes=None): self.classes=list(classes or CLASSES)
    def fit(self,x,y,d):
        start=time.perf_counter(); counts=np.ones((len(self.classes),d),dtype=np.float64)
        for (ix,v),label in zip(x,y): counts[self.classes.index(label),ix]+=v
        complement=counts.sum(axis=0)[None,:]-counts+1
        self.w=np.log(complement/complement.sum(axis=1)[:,None]); return time.perf_counter()-start
    def predict(self,x):
        scores=np.array([-(self.w[:,ix]@v) for ix,v in x]); return np.array(self.classes)[scores.argmax(axis=1)],None
    def size(self): return self.w.nbytes


RULES=[(1,re.compile(r'restaurant|taco|burger|pizza|cafe|coffee|market|grocery|foods|mcdonald|starbucks',re.I)),
       (2,re.compile(r'exxon|shell|chevron|gas|uber|lyft|metro|taxi',re.I)),
       (4,re.compile(r'pharma|hospital|clinic|health|cvs|walgreens',re.I)),
       (5,re.compile(r'steam|netflix|amazon|walmart|target|cinema|game|shop',re.I))]
def rule(text):
    hits=[label for label,pattern in RULES if pattern.search(text)]
    return hits[0] if len(hits)==1 else None


def metrics(y,pred,classes=None):
    classes=list(classes or CLASSES)
    y=np.array(y); pred=np.array(pred); cm=np.array([[int(np.sum((y==a)&(pred==b))) for b in classes] for a in classes])
    per={}; fs=[]; weights=[]
    for i,c in enumerate(classes):
        tp=cm[i,i]; precision=tp/cm[:,i].sum() if cm[:,i].sum() else 0; recall=tp/cm[i,:].sum() if cm[i,:].sum() else 0
        f1=2*precision*recall/(precision+recall) if precision+recall else 0
        per[str(c)]={'precision':precision,'recall':recall,'f1':f1,'support':int(cm[i,:].sum())}; fs.append(f1); weights.append(cm[i,:].sum())
    return {'accuracy':float(np.mean(y==pred)), 'macro_f1':float(np.mean(fs)),
            'weighted_f1':float(np.average(fs,weights=weights)), 'per_class':per,
            'confusion_matrix':cm.tolist(),'class_order':classes}


def latency(model,x):
    times=[]
    for item in x[:min(100,len(x))]:
        t=time.perf_counter(); model.predict([item]); times.append((time.perf_counter()-t)*1000)
    return float(np.median(times)),float(np.percentile(times,95))


def coverage(y,pred,confidence):
    return [{'threshold':t,'coverage':float(np.mean(confidence>=t)),
             'accepted_error_rate':float(np.mean(np.array(pred)[confidence>=t]!=np.array(y)[confidence>=t])) if np.any(confidence>=t) else None}
            for t in (0.5,0.7,0.9,0.95)]


def evaluate(rows,cohort,protocol):
    train,val,test=split(rows,protocol)
    if not all({1,2,4,5}.issubset({r['label'] for r in part}) for part in (train,val,test)):
        return {'cohort':cohort,'protocol':protocol,'error':'split lacks a class'}
    result={'cohort':cohort,'protocol':protocol,'sizes':{'train':len(train),'validation':len(val),'test':len(test)},'models':[]}
    ytr=[r['label'] for r in train]; yval=[r['label'] for r in val]; yte=[r['label'] for r in test]
    rp=[rule(r['text']) for r in test]; covered=[i for i,p in enumerate(rp) if p is not None]
    result['rules']={'coverage':len(covered)/len(test),'accuracy_on_covered':sum(rp[i]==yte[i] for i in covered)/len(covered) if covered else None,
                     'correct':sum(rp[i]==yte[i] for i in covered),'wrong':sum(rp[i]!=yte[i] for i in covered),'unrecognized':len(test)-len(covered)}
    best=None
    for kind in ('word','char','combined'):
        vec=Vectorizer(kind).fit(train); xtr=vec.transform(train); xv=vec.transform(val); xt=vec.transform(test)
        for loss in ('logistic','svc','nb'):
            candidates=(0.001,0.01) if loss!='nb' else (0,)
            chosen=None
            for alpha in candidates:
                model=ComplementNB() if loss=='nb' else Linear(loss,alpha)
                train_s=model.fit(xtr,ytr,len(vec.vocab)); pv,_=model.predict(xv); score=metrics(yval,pv)['macro_f1']
                if chosen is None or score>chosen[0]: chosen=(score,alpha,model,train_s)
            score,alpha,model,train_s=chosen
            pred,conf=model.predict(xt); m=metrics(yte,pred); med,p95=latency(model,xt)
            item={'name':f'tfidf_{kind}_{loss}','alpha':alpha,'validation_macro_f1':score,
                  'metrics':m,'train_seconds':train_s,'latency_median_ms':med,'latency_p95_ms':p95,
                  'model_bytes':model.size()+sum(len(s.encode()) for s in vec.vocab)}
            if conf is not None: item['confidence_note']='uncalibrated softmax'; item['coverage']=coverage(yte,pred,conf)
            result['models'].append(item)
            if loss=='logistic' and (best is None or score>best[0]): best=(score,kind,model,vec,xt,pred,conf)
    _,kind,model,vec,xt,pred,conf=best
    validation_rules=[rule(r['text']) for r in val]
    valid_rule_labels={label for label in CLASSES if
                       sum(p==label for p in validation_rules)>=5 and
                       sum(p==label and y==label for p,y in zip(validation_rules,yval))/sum(p==label for p in validation_rules)>=.95}
    accepted_rules=np.array([rule(r['text']) in valid_rule_labels for r in test])
    hybrid=np.array([rule(r['text']) if accepted else p for r,p,accepted in zip(test,pred,accepted_rules)])
    result['hybrid']={'base':f'tfidf_{kind}_logistic','metrics':metrics(yte,hybrid),
                      'validation_approved_rule_labels':sorted(valid_rule_labels),
                      'coverage':[{'threshold':t,'coverage':float(np.mean(accepted_rules | (conf>=t))),
                                   'accepted_error_rate':float(np.mean(hybrid[accepted_rules | (conf>=t)] != np.array(yte)[accepted_rules | (conf>=t)])) if np.any(accepted_rules | (conf>=t)) else None}
                                  for t in (.5,.7,.9,.95)]}
    result['errors']=[{'text':r['text'],'true':r['label'],'predicted':int(p)} for r,p in zip(test,hybrid) if r['label']!=p][:10]
    result['ablations']=[]
    for fields in ('description','description_amount','description_hour','description_time','description_amount_hour_time'):
        v=Vectorizer(kind,fields).fit(train); a=v.transform(train); b=v.transform(val); c=v.transform(test)
        m=Linear('logistic',model.alpha); secs=m.fit(a,ytr,len(v.vocab)); pv,_=m.predict(b); p,_=m.predict(c)
        result['ablations'].append({'fields':fields,'validation_macro_f1':metrics(yval,pv)['macro_f1'],
                                    'test':metrics(yte,p),'train_seconds':secs})
    result['robustness']=[]
    for name,alter in [('truncated',lambda s:s[:max(3,len(s)//2)]),('abbreviated',lambda s:''.join(w[:3] for w in s.split())),
                       ('typo',lambda s:s[:-1]+'x' if s else s),('generic',lambda s:'purchase')]:
        changed=[{**r,'text':alter(r['text'])} for r in test]; p,_=model.predict(vec.transform(changed))
        result['robustness'].append({'condition':name,**metrics(yte,p)})
    missing=[{**r,'amount':None,'hour':None,'timestamp':None} for r in test]
    p,_=model.predict(vec.transform(missing))
    result['robustness'].append({'condition':'missing_amount_and_time',**metrics(yte,p)})
    if cohort=='Brazil' and protocol=='merchant_holdout':
        destination=ROOT/'models'/'selected_brazil_group';destination.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(destination/'weights.npz',w=model.w,b=model.b,idf=vec.idf)
        (destination/'metadata.json').write_text(json.dumps({'kind':kind,'fields':'description','vocab':vec.vocab,
                'classes':CLASSES,'alpha':model.alpha,'selection':'validation macro-F1, Brazil merchant holdout',
                'confidence':'uncalibrated softmax'},ensure_ascii=False),encoding='utf-8')
    return result


def main():
    rows=sample_zip(); reports=ROOT/'reports'; reports.mkdir(exist_ok=True)
    results={'seed':SEED,'dataset':'synthetic_fraud_data.csv','source':str((ROOT/'archive.zip').resolve()),
             'sample_rows':len(rows),'class_order':CLASSES,'mapping':MAPPING,'runs':[]}
    for cohort in ('Brazil','foreign'):
        subset=[r for r in rows if r['cohort']==cohort]
        for protocol in ('stratified','merchant_holdout'):
            print(cohort,protocol,flush=True)
            results['runs'].append(evaluate(subset,cohort,protocol))
            (reports/'results_synthetic_benchmark.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    with (reports/'results_synthetic_benchmark.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['cohort','protocol','model','validation_macro_f1','test_accuracy','test_macro_f1','test_weighted_f1','train_seconds','latency_median_ms','latency_p95_ms','model_bytes']);w.writeheader()
        for run in results['runs']:
            for item in run.get('models',[]):
                w.writerow({'cohort':run['cohort'],'protocol':run['protocol'],'model':item['name'],
                            'validation_macro_f1':item['validation_macro_f1'],'test_accuracy':item['metrics']['accuracy'],
                            'test_macro_f1':item['metrics']['macro_f1'],'test_weighted_f1':item['metrics']['weighted_f1'],
                            'train_seconds':item['train_seconds'],'latency_median_ms':item['latency_median_ms'],
                            'latency_p95_ms':item['latency_p95_ms'],'model_bytes':item['model_bytes']})


if __name__=='__main__': main()
