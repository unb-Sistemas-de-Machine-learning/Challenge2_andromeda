"""Train a first expense model on the prepared MoneyData subset.

Reuses the repository's existing NumPy TF-IDF/linear baseline because sklearn is
unavailable in the offline environment. Selection uses validation only.
"""
import csv
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_benchmark import Vectorizer, Linear, metrics

DATA=ROOT/'data'/'processed'/'bank_transactions'
CLASSES=[1,2,3,5]


def load(name):
    return [{'text':r['text'],'label':r['label'],'group':r['group']} for r in
            (json.loads(line) for line in (DATA/f'{name}.jsonl').read_text(encoding='utf-8').splitlines())]


def evaluate(rows,model,vectorizer):
    y=[r['label'] for r in rows]
    x=vectorizer.transform(rows)
    start=time.perf_counter();pred,scores=model.predict(x)
    batch_ms=(time.perf_counter()-start)*1000/len(rows)
    latencies=[]
    for item in x[:min(100,len(x))]:
        t=time.perf_counter();model.predict([item]);latencies.append((time.perf_counter()-t)*1000)
    return metrics(y,pred,CLASSES),pred,scores,{'batch_linear_only_ms_per_row':batch_ms,
          'single_linear_only_median_ms':float(np.median(latencies)),
          'single_linear_only_p95_ms':float(np.percentile(latencies,95))}


def coverage(y,pred,scores,threshold):
    accepted=scores>=threshold
    return {'threshold':threshold,'coverage':float(accepted.mean()),'accepted':int(accepted.sum()),
            'error_among_accepted':float(np.mean(np.array(y)[accepted]!=pred[accepted])) if accepted.any() else None}


def main():
    train,val,test=[load(name) for name in ('train','validation','test')]
    assert all({1,2,3,5}.issubset({r['label'] for r in part}) for part in (train,val,test))
    assert not ({r['group'] for r in train}&{r['group'] for r in val})
    assert not ({r['group'] for r in train}&{r['group'] for r in test})
    assert not ({r['group'] for r in val}&{r['group'] for r in test})
    candidates=[]
    for kind in ('word','char','combined'):
        vec=Vectorizer(kind).fit(train)
        xtrain=vec.transform(train)
        for alpha in (.001,.01,.1):
            model=Linear('logistic',alpha,classes=CLASSES)
            seconds=model.fit(xtrain,[r['label'] for r in train],len(vec.vocab))
            val_metrics,_,_,_=evaluate(val,model,vec)
            candidates.append({'kind':kind,'alpha':alpha,'validation_macro_f1':val_metrics['macro_f1'],
                               'train_seconds':seconds,'model':model,'vectorizer':vec})
    best=max(candidates,key=lambda c:(c['validation_macro_f1'],-c['alpha']))
    model=best['model'];vec=best['vectorizer']
    validation,vpred,vscores,vtime=evaluate(val,model,vec)
    # A score cutoff is selected on validation alone. This is a ranking score,
    # not a calibrated probability. The deployment interface still asks for review.
    val_y=[r['label'] for r in val]
    thresholds=[.50,.60,.70,.80,.90,.95,.98,.99]
    val_coverage=[coverage(val_y,vpred,vscores,t) for t in thresholds]
    usable=[item for item in val_coverage if item['accepted']>=20 and item['error_among_accepted']<=.10]
    chosen=min(usable,key=lambda item:item['threshold'])['threshold'] if usable else None
    test_metrics,pred,scores,latency=evaluate(test,model,vec)
    test_coverage=[coverage([r['label'] for r in test],pred,scores,t) for t in thresholds]
    model_dir=ROOT/'models'/'bank_transactions_v1';model_dir.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(model_dir/'weights.npz',w=model.w,b=model.b,idf=vec.idf)
    (model_dir/'metadata.json').write_text(json.dumps({'kind':best['kind'],'fields':'description','vocab':vec.vocab,
         'classes':CLASSES,'alpha':best['alpha'],'validation_score_threshold':chosen,
         'confidence':'uncalibrated; interface returns null','source':'Bank Transactions Dataset.zip',
         'selection':'highest validation macro-F1 among 9 configurations'},ensure_ascii=False),encoding='utf-8')
    sys.path.insert(0,str(ROOT))
    from src.inference.bank_expense import BankExpenseClassifier
    deployed=BankExpenseClassifier(model_dir)
    decisions=[];total_times=[]
    for row in test:
        start=time.perf_counter();decision=deployed.predict(row['text'])
        total_times.append((time.perf_counter()-start)*1000);decisions.append(decision)
    accepted=[(row,decision) for row,decision in zip(test,decisions) if decision['categoria'] is not None]
    report={'source':'Bank Transactions Dataset.zip/Bank Transactions Dataset/laramee26openBankTransactionData.xlsx',
            'protocol':'merchant-family holdout, seed 42','classes_evaluated':CLASSES,
            'classes_unavailable':[4],'counts':{name:{str(c):sum(r['label']==c for r in part) for c in CLASSES}
                for name,part in (('train',train),('validation',val),('test',test))},
            'selection':{'kind':best['kind'],'alpha':best['alpha'],'validation_macro_f1':validation['macro_f1'],
                         'score_threshold':chosen},
            'candidates':[{'kind':c['kind'],'alpha':c['alpha'],'validation_macro_f1':c['validation_macro_f1'],
                           'train_seconds':c['train_seconds']} for c in candidates],
            'validation':validation,'validation_coverage':val_coverage,
            'test':test_metrics,'test_coverage':test_coverage,'latency':latency,
            'deployed_abstention':{'accepted':len(accepted),'coverage':len(accepted)/len(test),
                'error_among_accepted':sum(row['label']!=d['categoria'] for row,d in accepted)/len(accepted) if accepted else None,
                'all_require_review':all(d['requer_revisao'] for d in decisions)},
            'end_to_end_inference_median_ms':float(np.median(total_times)),
            'end_to_end_inference_p95_ms':float(np.percentile(total_times,95)),
            'train_seconds':best['train_seconds'],'model_bytes':sum(p.stat().st_size for p in model_dir.iterdir()),
            'examples':{'correct':[{'description':r['text'],'true':r['label'],'predicted':int(p)} for r,p in zip(test,pred) if r['label']==p][:5],
                        'errors':[{'description':r['text'],'true':r['label'],'predicted':int(p)} for r,p in zip(test,pred) if r['label']!=p][:10]}}
    destination=ROOT/'reports'
    (destination/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (destination/'results.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['kind','alpha','validation_macro_f1','train_seconds',
                                       'selected','test_accuracy','test_macro_f1','test_weighted_f1']);w.writeheader()
        for candidate in report['candidates']:
            selected=candidate['kind']==best['kind'] and candidate['alpha']==best['alpha']
            w.writerow({**candidate,'selected':selected,
                        'test_accuracy':test_metrics['accuracy'] if selected else '',
                        'test_macro_f1':test_metrics['macro_f1'] if selected else '',
                        'test_weighted_f1':test_metrics['weighted_f1'] if selected else ''})
    print(json.dumps({'selected':report['selection'],'test':{k:test_metrics[k] for k in ('accuracy','macro_f1','weighted_f1')},
                      'test_rows':len(test),'model_dir':str(model_dir)},ensure_ascii=False))


if __name__=='__main__': main()
