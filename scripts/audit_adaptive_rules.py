"""Static audit of the experimental v2 alias configuration; no transaction data needed."""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.inference.adaptive_expense import UNSAFE_GENERIC, risk_reason
from src.inference.hybrid_expense import normalize


def audit(path):
    config = json.loads(Path(path).read_text(encoding='utf-8'))
    issues = []
    aliases = collections.defaultdict(set)
    required = {'id','version','aliases','category','source','justification','scope','confidence','reviewable'}
    for rule in config['rules']:
        if not required <= rule.keys() or not rule['reviewable']:
            issues.append('missing_metadata_or_review')
        for alias in rule['aliases']:
            clean = normalize(alias)
            if not clean or clean in UNSAFE_GENERIC or len(clean.split()) < 2 or risk_reason(alias):
                issues.append('generic_or_unsafe_alias')
            aliases[clean].add(rule['category'])
    conflicts = sum(len(labels) > 1 for labels in aliases.values())
    if conflicts:
        issues.append('cross_category_alias_conflict')
    return {'rule_version': config['version'], 'rules': len(config['rules']),
            'unique_aliases': len(aliases), 'conflicting_aliases': conflicts,
            'issues': sorted(set(issues))}


if __name__ == '__main__':
    result = audit(ROOT / 'config/adaptive_rules_v2.json')
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(1 if result['issues'] else 0)
