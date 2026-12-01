"""Prepare the real UK bank dataset; preserve merchant families across splits."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import json
import random
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from src.data.bank_transactions import eligible_records

ROOT=Path(__file__).resolve().parents[1]
SEED=42
TRAINABLE=(1,2,3,5)  # only one Health row in the source


def prepare():
    rows=[r for r in eligible_records() if r['category'] in TRAINABLE]
    # Exact and near variants of the same merchant share a group. Compare only
    # names with a common three-character start to avoid broad accidental merges.
    names=defaultdict(set)
    for r in rows: names[r['group']].add(r['normalized'])
    parent={key:key for key in names}
    def find(key):
        while parent[key]!=key:
            parent[key]=parent[parent[key]];key=parent[key]
        return key
    keys=list(names)
    for i,a in enumerate(keys):
        for b in keys[i+1:]:
            if a[:3]!=b[:3]: continue
            if any(abs(len(x)-len(y))<=4 and SequenceMatcher(None,x,y).ratio()>=.9
                   for x in names[a] for y in names[b]):
                parent[find(b)]=find(a)
    for r in rows: r['group']=find(r['group'])
    groups=defaultdict(list)
    for r in rows: groups[r['group']].append(r)
    # A component with two app categories cannot supply a reliable training label.
    conflicts={key for key,group in groups.items() if len({r['category'] for r in group})>1}
    rows=[r for r in rows if r['group'] not in conflicts]
    groups=defaultdict(list)
    for r in rows: groups[r['group']].append(r)
    by_class=defaultdict(list)
    for key,group in groups.items(): by_class[group[0]['category']].append(key)
    rng=random.Random(SEED); partitions={'train':[],'validation':[],'test':[]}
    for label in TRAINABLE:
        keys=sorted(by_class[label]);rng.shuffle(keys)
        n=len(keys);a=max(1,round(n*.6));b=max(a+1,round(n*.8))
        for name,part in (('train',keys[:a]),('validation',keys[a:b]),('test',keys[b:])):
            for key in part: partitions[name].extend(groups[key])
    for first,second in (('train','validation'),('train','test'),('validation','test')):
        left={r['normalized'] for r in partitions[first]}
        right={r['normalized'] for r in partitions[second]}
        assert not left & right, f'exact description leakage: {first}/{second}'
        assert not any(abs(len(a)-len(b))<=4 and SequenceMatcher(None,a,b).ratio()>=.9
                       for a in left for b in right), f'near description leakage: {first}/{second}'
    destination=ROOT/'data'/'processed'/'bank_transactions';destination.mkdir(parents=True,exist_ok=True)
    for name,part in partitions.items():
        with (destination/f'{name}.jsonl').open('w',encoding='utf-8') as f:
            for row in part:
                f.write(json.dumps({'text':row['description'],'label':row['category'],
                                    'group':row['group']},ensure_ascii=False)+'\n')
    summary={'source_eligible':len(list(eligible_records())),'trainable_before_conflicts':len([r for r in eligible_records() if r['category'] in TRAINABLE]),
             'conflict_groups':len(conflicts),'partitions':{name:{'rows':len(part),'groups':len({r['group'] for r in part}),
                   'classes':dict(Counter(r['category'] for r in part))} for name,part in partitions.items()},
             'seed':SEED}
    summary['excluded_conflict_rows']=summary['trainable_before_conflicts']-len(rows)
    (destination/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary


if __name__=='__main__': print(json.dumps(prepare(),ensure_ascii=False,indent=2))
