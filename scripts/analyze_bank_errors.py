"""Reproduce v1 predictions and write aggregate error diagnostics."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from train_bank_classifier import load
from run_benchmark import metrics
from src.inference.predict import Classifier

CLASSES=[1,2,3,5]


def main():
    model=Classifier(ROOT/'models'/'bank_transactions_v1')
    old=json.loads((ROOT/'reports'/'results.json').read_text(encoding='utf-8'))
    output={'baseline_reproduced':False,'partitions':{}}
    for name in ('train','validation','test'):
        rows=load(name);groups=defaultdict(list)
        for row in rows:groups[row['group']].append(row)
        section={'rows':len(rows),'families':len(groups),
                 'true_rows':dict(Counter(r['label'] for r in rows)),
                 'true_families':dict(Counter(part[0]['label'] for part in groups.values())),
                 'max_family_rows_by_class':{str(c):max((len(part) for part in groups.values() if part[0]['label']==c),default=0) for c in CLASSES},
                 'length_18_rows':sum(len(r['text'])==18 for r in rows),
                 'digit_rows':sum(bool(re.search(r'\d',r['text'])) for r in rows)}
        if name!='train':
            pred=[];accepted=defaultdict(list)
            for row in rows:
                label,score,known=model.score({'destinatario':row['text']})
                pred.append(label)
                if score>=old['selection']['score_threshold'] and known>0:
                    accepted[row['group']].append(label==row['label'])
            measured=metrics([r['label'] for r in rows],pred,CLASSES)
            section.update({'predicted_rows':dict(Counter(pred)),'confusion_matrix':measured['confusion_matrix'],
                            'macro_f1':measured['macro_f1'],'accepted_rows':sum(map(len,accepted.values())),
                            'accepted_families':len(accepted),
                            'accepted_families_with_error':sum(not all(v) for v in accepted.values()),
                            'largest_accepted_family_share':max(map(len,accepted.values()))/sum(map(len,accepted.values()))})
            assert abs(measured['macro_f1']-old[name]['macro_f1'])<1e-12
            assert measured['confusion_matrix']==old[name]['confusion_matrix']
        output['partitions'][name]=section
    output['baseline_reproduced']=True
    (ROOT/'reports'/'error_analysis.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(output,ensure_ascii=False))


if __name__=='__main__':main()
