"""Frozen stage-2 candidate comparison on the original merchant-family split.

Candidate selection and the abstention gate use validation only. Test evaluation
is performed after selection and is never fed back into hyperparameters.
"""
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from train_bank_classifier import load
from run_benchmark import Vectorizer, Linear, ComplementNB, metrics
from src.inference.predict import Classifier

CLASSES=[1,2,3,5]
SEED=42
THRESHOLDS=[.35,.40,.45,.50,.55,.60,.65,.70,.75,.80,.90]
# Specified before seeing stage-2 test predictions. This is a gate for any
# unattended acceptance; all user-facing predictions still request review.
POLICY={'max_row_error':.10,'max_family_error':.10,'min_families':20,
        'max_single_family_share':.25,'max_wilson95_family_error':.20}


def sample_weights(rows,mode):
    if mode=='row':return None
    n=len(rows);by_class=Counter(r['label'] for r in rows);by_group=Counter(r['group'] for r in rows)
    raw=[]
    for r in rows:
        class_factor=(n/(len(CLASSES)*by_class[r['label']]))**.5 if 'class' in mode else 1
        group_factor=(n/(len(by_group)*by_group[r['group']]))**.5 if 'group' in mode else 1
        raw.append(class_factor*group_factor)
    raw=np.asarray(raw,dtype=np.float32)
    return raw/raw.mean()


def predict_with_score(model,x,kind):
    scores=np.array([(model.w[:,ix]@v+model.b) if kind=='logistic' else -(model.w[:,ix]@v)
                     for ix,v in x])
    p=np.exp(scores-scores.max(axis=1,keepdims=True));p/=p.sum(axis=1,keepdims=True)
    return np.array(CLASSES)[p.argmax(axis=1)],p.max(axis=1)


def group_metrics(rows,pred):
    grouped=defaultdict(list)
    for row,p in zip(rows,pred):grouped[row['group']].append((row['label'],int(p)))
    y=[];p=[]
    for group in grouped.values():
        y.append(group[0][0]);counts=Counter(item[1] for item in group)
        p.append(min(k for k,v in counts.items() if v==max(counts.values())))
    return metrics(y,p,CLASSES)


def wilson_upper(wrong,total):
    if not total:return None
    z=1.96; rate=wrong/total;den=1+z*z/total
    return (rate+z*z/(2*total)+z*np.sqrt((rate*(1-rate)+z*z/(4*total))/total))/den


def risk_table(rows,pred,score):
    y=np.array([r['label'] for r in rows]);out=[]
    for threshold in THRESHOLDS:
        mask=score>=threshold
        groups=defaultdict(list)
        for row,p,accepted in zip(rows,pred,mask):
            if accepted:groups[row['group']].append(int(p)!=row['label'])
        accepted=int(mask.sum());errors=int(np.sum(pred[mask]!=y[mask]))
        bad_groups=sum(any(v) for v in groups.values());largest=max(map(len,groups.values()),default=0)
        out.append({'threshold':threshold,'accepted':accepted,'coverage':accepted/len(rows),
                    'errors':errors,'row_error':errors/accepted if accepted else None,
                    'accepted_families':len(groups),'family_error':bad_groups/len(groups) if groups else None,
                    'wilson95_family_error_upper':wilson_upper(bad_groups,len(groups)),
                    'largest_family_share':largest/accepted if accepted else None,
                    'accepted_predictions':{str(c):int(np.sum(pred[mask]==c)) for c in CLASSES}})
    return out


def policy_pass(row):
    return (row['accepted_families']>=POLICY['min_families'] and
            row['row_error']<=POLICY['max_row_error'] and
            row['family_error']<=POLICY['max_family_error'] and
            row['largest_family_share']<=POLICY['max_single_family_share'] and
            row['wilson95_family_error_upper']<=POLICY['max_wilson95_family_error'])


def artifact_bytes(model,vec,kind,alpha,mode):
    bio=io.BytesIO()
    w=model.w if kind=='logistic' else -model.w
    b=model.b if kind=='logistic' else np.zeros(len(CLASSES),dtype=np.float32)
    np.savez_compressed(bio,w=w,b=b,idf=vec.idf)
    meta={'kind':vec.kind,'vocab':vec.vocab,'classes':CLASSES,'alpha':alpha,'weights':mode}
    return len(bio.getvalue())+len(json.dumps(meta,ensure_ascii=False).encode('utf-8'))


def bootstrap_difference(rows,base_pred,new_pred,repeats=1000):
    grouped=defaultdict(list)
    for index,row in enumerate(rows):grouped[row['group']].append(index)
    by_class=defaultdict(list)
    for group,indices in grouped.items():by_class[rows[indices[0]]['label']].append(indices)
    rng=np.random.default_rng(SEED);diff=[]
    y=np.array([r['label'] for r in rows])
    for _ in range(repeats):
        ix=[]
        for c in CLASSES:
            families=by_class[c]
            for j in rng.integers(0,len(families),size=len(families)):ix.extend(families[j])
        ix=np.array(ix,dtype=np.int32)
        diff.append(metrics(y[ix],new_pred[ix],CLASSES)['macro_f1']-metrics(y[ix],base_pred[ix],CLASSES)['macro_f1'])
    return {'median':float(np.median(diff)),'ci95':[float(np.percentile(diff,2.5)),float(np.percentile(diff,97.5))],
            'unit':'resampled merchant families within class','replicates':repeats}


def main():
    train,val,test=[load(name) for name in ('train','validation','test')]
    v1=Classifier(ROOT/'models'/'bank_transactions_v1')
    old=json.loads((ROOT/'reports'/'results.json').read_text(encoding='utf-8'))
    # Candidate list is fixed before any stage-2 test prediction.
    specs=[('baseline_v1','char',.1,'row','logistic'),
           ('word','word',.1,'row','logistic'),('combined','combined',.1,'row','logistic'),
           ('char_alpha_001','char',.01,'row','logistic'),
           ('char_class','char',.1,'class','logistic'),('char_group','char',.1,'group','logistic'),
           ('char_group_class','char',.1,'group_class','logistic'),
           ('word_group_class','word',.1,'group_class','logistic'),
           ('combined_group_class','combined',.1,'group_class','logistic'),
           ('word_complement_nb','word',None,'row','nb'),
           ('char_complement_nb','char',None,'row','nb')]
    vectors={kind:Vectorizer(kind).fit(train) for kind in ('word','char','combined')}
    xtrain={kind:v.transform(train) for kind,v in vectors.items()}
    xval={kind:v.transform(val) for kind,v in vectors.items()}
    trained=[]
    for name,kind,alpha,weight_mode,algorithm in specs:
        vec=vectors[kind]
        model=Linear('logistic',alpha,CLASSES) if algorithm=='logistic' else ComplementNB(CLASSES)
        weights=sample_weights(train,weight_mode)
        seconds=(model.fit(xtrain[kind],[r['label'] for r in train],len(vec.vocab),weights)
                 if algorithm=='logistic' else model.fit(xtrain[kind],[r['label'] for r in train],len(vec.vocab)))
        pv,sv=predict_with_score(model,xval[kind],algorithm)
        val_row=metrics([r['label'] for r in val],pv,CLASSES)
        val_group=group_metrics(val,pv)
        trained.append({'name':name,'kind':kind,'alpha':alpha,'weight_mode':weight_mode,
                        'algorithm':algorithm,'train_seconds':seconds,'artifact_bytes':artifact_bytes(model,vec,algorithm,alpha,weight_mode),
                        'validation':val_row,'validation_group':val_group,
                        'validation_risk':risk_table(val,pv,sv),'model':model,'vectorizer':vec})
    baseline=trained[0]
    fresh_pred,_=predict_with_score(baseline['model'],xval['char'],'logistic')
    saved_pred=np.array([v1.score({'destinatario':r['text']})[0] for r in val])
    assert np.array_equal(fresh_pred,saved_pred)
    assert abs(baseline['validation']['macro_f1']-old['validation']['macro_f1'])<1e-12
    # Predeclared selection: highest family-level macro-F1, then row macro-F1.
    chosen=max(trained,key=lambda t:(t['validation_group']['macro_f1'],t['validation']['macro_f1']))
    qualified=[r for r in chosen['validation_risk'] if policy_pass(r)]
    threshold=max(qualified,key=lambda r:r['coverage'])['threshold'] if qualified else None
    # Persist the validation-selected candidate before any test evaluation.
    out_dir=ROOT/'models'/'bank_transactions_stage2_candidate';out_dir.mkdir(parents=True,exist_ok=True)
    model=chosen['model'];vec=chosen['vectorizer']
    w=model.w if chosen['algorithm']=='logistic' else -model.w
    b=model.b if chosen['algorithm']=='logistic' else np.zeros(len(CLASSES),dtype=np.float32)
    np.savez_compressed(out_dir/'weights.npz',w=w,b=b,idf=vec.idf)
    (out_dir/'metadata.json').write_text(json.dumps({'kind':chosen['kind'],'fields':'description','vocab':vec.vocab,
       'classes':CLASSES,'alpha':chosen['alpha'],'weight_mode':chosen['weight_mode'],
       'algorithm':chosen['algorithm'],'validation_score_threshold':threshold,
       'confidence':'uncalibrated; interface returns null','selection':'validation family macro-F1 then row macro-F1',
       'policy':POLICY},ensure_ascii=False),encoding='utf-8')
    # Only here does the held-out test enter the computation.
    xtest={kind:v.transform(test) for kind,v in vectors.items()}
    for item in trained:
        p,s=predict_with_score(item['model'],xtest[item['kind']],item['algorithm'])
        item['test']=metrics([r['label'] for r in test],p,CLASSES)
        item['test_group']=group_metrics(test,p)
        item['test_risk']=risk_table(test,p,s)
        lat=[]
        for row in test[:100]:
            t=time.perf_counter();x=item['vectorizer'].transform([row]);predict_with_score(item['model'],x,item['algorithm'])
            lat.append((time.perf_counter()-t)*1000)
        item['latency_end_to_end_median_ms']=float(np.median(lat))
        item['latency_end_to_end_p95_ms']=float(np.percentile(lat,95))
        item['_test_pred']=p
    for item in trained:
        item['test_vs_baseline_posthoc']=bootstrap_difference(test,baseline['_test_pred'],item['_test_pred'])
    assert baseline['test']['confusion_matrix']==old['test']['confusion_matrix']
    assert abs(baseline['test']['macro_f1']-old['test']['macro_f1'])<1e-12
    difference=bootstrap_difference(test,baseline['_test_pred'],chosen['_test_pred'])
    validation_difference=bootstrap_difference(val,
        predict_with_score(baseline['model'],xval['char'],'logistic')[0],
        predict_with_score(chosen['model'],xval[chosen['kind']],chosen['algorithm'])[0])
    public=[]
    for item in trained:
        public.append({k:v for k,v in item.items() if k not in ('model','vectorizer','_test_pred')})
    result={'seed':SEED,'protocol':'unchanged stage-1 merchant-family split','classes_evaluated':CLASSES,
            'candidate_specifications':[list(s) for s in specs],'selection_rule':'highest validation family macro-F1; row macro-F1 tie-break',
            'selected_candidate':chosen['name'],'policy_criterion':POLICY,'selected_threshold':threshold,
            'baseline_reproduced':True,'validation_bootstrap_difference':validation_difference,
            'test_bootstrap_difference_posthoc':difference,'candidates':public,
            'deployment':'v1 remains default until the prespecified confirmation gate is assessed'}
    reports=ROOT/'reports';(reports/'improvement_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with (reports/'improvement_results.csv').open('w',newline='',encoding='utf-8') as f:
        fields=['name','kind','alpha','weight_mode','algorithm','validation_macro_f1','validation_group_macro_f1',
                'test_macro_f1','test_group_macro_f1','test_accuracy','test_weighted_f1','recall_1','recall_2','recall_3','recall_5',
                'train_seconds','artifact_bytes','latency_end_to_end_median_ms']
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for item in public:
            writer.writerow({**{k:item.get(k) for k in fields},
                'validation_macro_f1':item['validation']['macro_f1'],
                'validation_group_macro_f1':item['validation_group']['macro_f1'],
                'test_macro_f1':item['test']['macro_f1'],'test_group_macro_f1':item['test_group']['macro_f1'],
                'test_accuracy':item['test']['accuracy'],'test_weighted_f1':item['test']['weighted_f1'],
                **{f'recall_{c}':item['test']['per_class'][str(c)]['recall'] for c in CLASSES}})
    print(json.dumps({'selected':chosen['name'],'validation_group_macro_f1':chosen['validation_group']['macro_f1'],
                      'test_macro_f1':chosen['test']['macro_f1'],'baseline_test_macro_f1':baseline['test']['macro_f1'],
                      'selected_threshold':threshold,'test_difference_ci95':difference['ci95']},ensure_ascii=False))


if __name__=='__main__':main()
