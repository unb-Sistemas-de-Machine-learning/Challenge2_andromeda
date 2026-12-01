"""Experimental local hybrid suggestions. Existing BankExpenseClassifier remains unchanged."""
import collections
import contextlib
import json
import math
import re
import sqlite3
import unicodedata
import uuid
from pathlib import Path

from .bank_expense import BankExpenseClassifier
from .predict import ROOT

CATEGORIES = {int(k): v for k, v in json.loads((ROOT / 'config/categories.json').read_text(encoding='utf-8')).items()}
GENERIC = {'pix', 'pagamento', 'compra', 'debito', 'credito', 'transferencia', 'cartao', 'amazon', 'mercado livre', 'shopee'}
PII = re.compile(r'[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)|(?<!\d)\d{6,}(?!\d)', re.I)
STOP = {'de', 'da', 'do', 'das', 'dos', 'em', 'com', 'para', 'por', 'a', 'o', 'e'}


def normalize(text):
    if not isinstance(text, str):
        return ''
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def tokens(text):
    return {word for word in normalize(text).split() if word not in STOP and len(word) > 1}


class CorrectionStore:
    def __init__(self, path=None):
        self.path = Path(path or ROOT / 'data/private/stage5_corrections.sqlite')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS corrections (
                id TEXT PRIMARY KEY, description TEXT NOT NULL, normalized TEXT NOT NULL,
                category INTEGER NOT NULL, family_id TEXT NOT NULL,
                alias TEXT, confirmed INTEGER NOT NULL CHECK (confirmed=1),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')

    @contextlib.contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _check(description, category, alias=None):
        clean = normalize(description)
        if not clean or clean in GENERIC or PII.search(description):
            raise ValueError('description is empty, generic or contains a sensitive identifier')
        if category not in CATEGORIES:
            raise ValueError('invalid category')
        if alias is not None and (normalize(alias) in GENERIC or not normalize(alias) or PII.search(alias)):
            raise ValueError('alias is generic or contains a sensitive identifier')
        return clean

    def add(self, description, category, *, confirmed=False, family_id=None, alias=None, alias_confirmed=False):
        if not confirmed:
            raise ValueError('explicit human confirmation required')
        if alias is not None and not alias_confirmed:
            raise ValueError('alias requires separate explicit confirmation')
        clean = self._check(description, category, alias)
        family = normalize(family_id) if family_id else clean
        if not family:
            raise ValueError('family required')
        record_id = uuid.uuid4().hex
        with self._connect() as db:
            db.execute('INSERT INTO corrections(id,description,normalized,category,family_id,alias,confirmed) VALUES (?,?,?,?,?,?,1)',
                       (record_id, description, clean, category, family, normalize(alias) if alias else None))
        return record_id

    def get(self, record_id):
        with self._connect() as db:
            row = db.execute('SELECT id,description,normalized,category,family_id,alias FROM corrections WHERE id=?', (record_id,)).fetchone()
        return dict(zip(('id','description','normalized','category','family_id','alias'), row)) if row else None

    def list(self):
        with self._connect() as db:
            rows = db.execute('SELECT id,description,normalized,category,family_id,alias FROM corrections ORDER BY id').fetchall()
        return [dict(zip(('id','description','normalized','category','family_id','alias'), row)) for row in rows]

    def update(self, record_id, description, category, *, confirmed=False, family_id=None, alias=None, alias_confirmed=False):
        if not confirmed:
            raise ValueError('explicit human confirmation required')
        if alias is not None and not alias_confirmed:
            raise ValueError('alias requires separate explicit confirmation')
        clean = self._check(description, category, alias)
        family = normalize(family_id) if family_id else clean
        with self._connect() as db:
            cursor = db.execute('''UPDATE corrections SET description=?,normalized=?,category=?,family_id=?,alias=?,updated_at=CURRENT_TIMESTAMP
                                   WHERE id=?''', (description, clean, category, family, normalize(alias) if alias else None, record_id))
        if not cursor.rowcount:
            raise KeyError('correction not found')

    def delete(self, record_id):
        with self._connect() as db:
            cursor = db.execute('DELETE FROM corrections WHERE id=?', (record_id,))
        return bool(cursor.rowcount)


class RuleEngine:
    def __init__(self, path=None):
        config = json.loads(Path(path or ROOT / 'config/stage5_rules.json').read_text(encoding='utf-8'))
        self.version = config['version']
        self.rules = config['rules']
        self.aliases = collections.defaultdict(list)
        for rule in self.rules:
            if rule['category'] not in CATEGORIES or not all(key in rule for key in ('source', 'scope', 'confidence', 'reviewable')):
                raise ValueError('invalid rule')
            for alias in rule['aliases']:
                clean = normalize(alias)
                if clean in GENERIC or not clean:
                    raise ValueError('generic rule alias')
                self.aliases[clean].append(rule)

    def predict(self, description):
        clean = normalize(description)
        if not clean or clean in GENERIC:
            return None
        hits = self.aliases.get(clean, [])
        if len({r['category'] for r in hits}) != 1:
            return None
        rule = hits[0]
        return {'category': rule['category'], 'rule_id': rule['id'], 'source': rule['source'],
                'scope': rule['scope'], 'confidence': rule['confidence'], 'reviewable': rule['reviewable']}


class LocalRetriever:
    """Word TF-IDF cosine; accepts only two independent confirmed families agreeing."""
    def __init__(self, corrections):
        self.rows = list(corrections)
        self.df = collections.Counter()
        for row in self.rows:
            self.df.update(tokens(row['normalized']))
        self.n = len(self.rows)
        self.idf = {term: math.log((1 + self.n)/(1 + df)) + 1 for term, df in self.df.items()}
        self.vectors = [self._vector(row['normalized']) for row in self.rows]

    def _vector(self, text):
        vector = {term: self.idf[term] for term in tokens(text) if term in self.idf}
        norm = math.sqrt(sum(value * value for value in vector.values()))
        return {term: value / norm for term, value in vector.items()} if norm else {}

    def predict(self, description):
        clean = normalize(description)
        if not clean or clean in GENERIC or not self.rows:
            return None
        query = self._vector(clean)
        if not query:
            return None
        scored = []
        for row, vector in zip(self.rows, self.vectors):
            shared = set(query) & set(vector)
            if len(shared) < 2:
                continue
            score = sum(query[t] * vector[t] for t in shared)
            scored.append((score, row['category'], row['family_id']))
        if not scored:
            return None
        best = max(scored, key=lambda item: item[0])
        supporters = {family for score, category, family in scored if category == best[1] and score >= 0.35}
        competitor = max((score for score, category, _ in scored if category != best[1]), default=0)
        if best[0] < 0.35 or len(supporters) < 2 or best[0] - competitor < 0.15:
            return None
        return {'category': best[1], 'similarity': best[0], 'support_families': len(supporters),
                'source': 'local_human_confirmed_corrections'}


class HybridExpenseClassifier:
    def __init__(self, store=None, rules=None, baseline=None):
        self.store = store or CorrectionStore()
        self.rules = rules or RuleEngine()
        self.baseline = baseline or BankExpenseClassifier()

    def predict(self, description):
        clean = normalize(description)
        empty = {'categoria': None, 'nome_categoria': None, 'confianca': None,
                 'requer_revisao': True, 'motivo_revisao': 'evidencia_insuficiente', 'evidencias': []}
        if not clean or clean in GENERIC or PII.search(str(description)):
            return empty
        corrections = self.store.list()
        exact = {row['category'] for row in corrections if clean in (row['normalized'], row['alias'])}
        if len(exact) > 1:
            return {**empty, 'motivo_revisao': 'correcoes_conflitantes'}
        rule = self.rules.predict(description)
        retrieved = LocalRetriever(corrections).predict(description)
        base = self.baseline.predict(description)
        evidence = []
        if exact: evidence.append({'component': 'confirmed_exact', 'category': next(iter(exact))})
        if rule: evidence.append({'component': 'rule', 'category': rule['category'], 'rule_id': rule['rule_id']})
        if retrieved: evidence.append({'component': 'retrieval', 'category': retrieved['category'], 'support_families': retrieved['support_families']})
        if base['categoria'] is not None: evidence.append({'component': 'baseline', 'category': base['categoria']})
        selected = next(iter(exact)) if exact else rule['category'] if rule else retrieved['category'] if retrieved else base['categoria']
        if selected is None:
            return {**empty, 'evidencias': evidence}
        disagreement = any(item['category'] != selected for item in evidence)
        reason = 'componentes_discordam' if disagreement else 'sugestao_experimental'
        return {'categoria': selected, 'nome_categoria': CATEGORIES[selected], 'confianca': None,
                'requer_revisao': True, 'motivo_revisao': reason, 'evidencias': evidence}
