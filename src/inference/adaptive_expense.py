"""Conservative experimental v2; no changes to the public baseline contract."""
import contextlib
import re
import sqlite3
import uuid
from pathlib import Path

from .bank_expense import BankExpenseClassifier
from .hybrid_expense import CATEGORIES, CorrectionStore, LocalRetriever, RuleEngine, normalize
from .predict import ROOT


class StoreUnavailable(RuntimeError):
    """A safe local-store error that never includes a path or transaction text."""


class _TimedCorrectionStore(CorrectionStore):
    @contextlib.contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=.25)
        try:
            db.execute('PRAGMA secure_delete=ON')
            with db:
                yield db
        finally:
            db.close()


SENSITIVE = [re.compile(p, re.I) for p in (
    r'[\w.+-]+@[\w.-]+\.[a-z]{2,}',
    r'(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)',
    r'(?<!\d)\d{2}[. ]?\d{3}[. ]?\d{3}[/ ]?\d{4}[- ]?\d{2}(?!\d)',
    r'(?<!\d)(?:\d[ -]?){13,19}(?!\d)',
    r'(?<!\d)\d{6,}(?!\d)',
    r'(?<!\d)(?:\+?55[ -]?)?\(?\d{2}\)?[ -]?9\d{4}[ -]?\d{4}(?!\d)',
    r'\b(?:cpf|cnpj|conta|agencia|agência|telefone|celular)\s*[:#-]?\s*\d[\d./-]{3,}',
    r'\bchave pix\s*[:#-]?\s*[\w@.+/-]{8,}'
)]
UNSAFE_GENERIC = {'pix', 'pagamento', 'compra', 'debito', 'credito', 'transferencia',
                  'transf', 'ted', 'doc', 'cartao', 'servico', 'servicos', 'amazon',
                  'amazon marketplace', 'mercado livre', 'shopee', 'reembolso', 'estorno'}
UNSAFE_PREFIX = ('pix ', 'transferencia ', 'reembolso ', 'estorno ', 'amazon ', 'mercado livre ', 'shopee ')


def risk_reason(description):
    if not isinstance(description, str) or not description.strip():
        return 'entrada_vazia'
    if len(description) > 240:
        return 'entrada_longa'
    if any(pattern.search(description) for pattern in SENSITIVE):
        return 'identificador_sensivel'
    clean = normalize(description)
    if not clean or clean in UNSAFE_GENERIC or clean.startswith(UNSAFE_PREFIX):
        return 'finalidade_ambigua'
    return None


class SafeCorrectionStore:
    """Explicit local CRUD with SQLite revision triggers for cache invalidation."""
    def __init__(self, path=None):
        self.path = Path(path or ROOT / 'data/private/adaptive_corrections_v2.sqlite')
        try:
            self.base = _TimedCorrectionStore(self.path)
            with self.base._connect() as db:
                db.execute('CREATE TABLE IF NOT EXISTS adaptive_meta (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL)')
                db.execute('INSERT OR IGNORE INTO adaptive_meta(id,revision) VALUES (1,0)')
                for action in ('INSERT', 'UPDATE', 'DELETE'):
                    db.execute(f'''CREATE TRIGGER IF NOT EXISTS adaptive_{action.lower()} AFTER {action} ON corrections
                                   BEGIN UPDATE adaptive_meta SET revision=revision+1 WHERE id=1; END''')
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None

    def revision(self):
        try:
            if not self.path.is_file():
                raise StoreUnavailable('local correction storage unavailable')
            with self.base._connect() as db:
                return int(db.execute('SELECT revision FROM adaptive_meta WHERE id=1').fetchone()[0])
        except (sqlite3.Error, OSError, TypeError, IndexError):
            raise StoreUnavailable('local correction storage unavailable') from None

    def list(self):
        try:
            return self.base.list()
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None

    def get(self, record_id):
        try:
            return self.base.get(record_id)
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None

    @staticmethod
    def _validate(description, category, alias, family_id):
        if (risk_reason(description) or alias is not None and risk_reason(alias)
                or family_id is not None and risk_reason(family_id)):
            raise ValueError('description, alias or family is unsafe for local storage')
        if type(category) is not int or category not in CATEGORIES:
            raise ValueError('invalid category')

    @staticmethod
    def _check_conflict(db, clean, category, clean_alias=None, ignore_id=None):
        target_alias = clean_alias or clean
        conflict = db.execute('''SELECT 1 FROM corrections
                                 WHERE category<>? AND id<>?
                                   AND (normalized IN (?,?) OR alias IN (?,?)) LIMIT 1''',
                              (category, ignore_id or '', clean, target_alias, clean, target_alias)).fetchone()
        if conflict:
            raise ValueError('conflicting confirmed correction or alias')

    def add(self, description, category, *, confirmed=False, family_id=None, alias=None, alias_confirmed=False):
        if not confirmed or alias is not None and not alias_confirmed:
            raise ValueError('explicit correction and alias confirmation required')
        self._validate(description, category, alias, family_id)
        clean = normalize(description)
        clean_alias = normalize(alias) if alias else None
        family = normalize(family_id) if family_id else clean
        if not family:
            raise ValueError('family required')
        record_id = uuid.uuid4().hex
        try:
            with self.base._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                self._check_conflict(db, clean, category, clean_alias)
                db.execute('''INSERT INTO corrections(id,description,normalized,category,family_id,alias,confirmed)
                              VALUES (?,?,?,?,?,?,1)''',
                           (record_id, description, clean, category, family, clean_alias))
            return record_id
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None

    def update(self, record_id, description, category, *, confirmed=False, family_id=None, alias=None, alias_confirmed=False):
        if not confirmed or alias is not None and not alias_confirmed:
            raise ValueError('explicit correction and alias confirmation required')
        self._validate(description, category, alias, family_id)
        clean = normalize(description)
        clean_alias = normalize(alias) if alias else None
        family = normalize(family_id) if family_id else clean
        if not family:
            raise ValueError('family required')
        try:
            with self.base._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                self._check_conflict(db, clean, category, clean_alias, ignore_id=record_id)
                cursor = db.execute('''UPDATE corrections SET description=?,normalized=?,category=?,family_id=?,alias=?,updated_at=CURRENT_TIMESTAMP
                                       WHERE id=?''',
                                    (description, clean, category, family, clean_alias, record_id))
                if not cursor.rowcount:
                    raise KeyError('correction not found')
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None

    def delete(self, record_id):
        try:
            return self.base.delete(record_id)
        except (sqlite3.Error, OSError):
            raise StoreUnavailable('local correction storage unavailable') from None


class CachedRetriever:
    def __init__(self, store):
        self.store = store
        self._revision = None
        self._rows = []
        self._retriever = LocalRetriever([])
        self.rebuilds = 0

    def _refresh(self):
        revision = self.store.revision()
        if revision != self._revision:
            rows = self.store.list()
            self._retriever = LocalRetriever(rows)
            self._rows = rows
            self._revision = revision
            self.rebuilds += 1

    def evidence(self, description):
        self._refresh()
        clean = normalize(description)
        exact = {row['category'] for row in self._rows if clean in (row['normalized'], row['alias'])}
        return exact, self._retriever.predict(description)


class AdaptiveExpenseClassifier:
    """Suggestion-only API. All outputs require review; no baseline-only fallback."""
    def __init__(self, store=None, rules=None, baseline=None):
        self.store = store if store is not None else SafeCorrectionStore()
        self.rules = rules if rules is not None else RuleEngine(ROOT / 'config/adaptive_rules_v2.json')
        self.retriever = CachedRetriever(self.store)
        try:
            self.baseline = baseline if baseline is not None else BankExpenseClassifier()
        except (OSError, ValueError, KeyError):
            self.baseline = None

    def predict(self, description):
        result = {'categoria': None, 'nome_categoria': None, 'confianca': None,
                  'requer_revisao': True, 'motivo_revisao': 'evidencia_insuficiente', 'evidencias': []}
        risk = risk_reason(description)
        if risk:
            return {**result, 'motivo_revisao': risk}
        evidence = []
        try:
            exact, retrieved = self.retriever.evidence(description)
        except StoreUnavailable:
            exact, retrieved = set(), None
            evidence.append({'component': 'local_store', 'status': 'unavailable'})
        rule = self.rules.predict(description)
        if len(exact) > 1:
            return {**result, 'motivo_revisao': 'correcoes_conflitantes', 'evidencias': evidence}
        if exact:
            evidence.append({'component': 'confirmed_exact', 'category': next(iter(exact))})
        if rule:
            evidence.append({'component': 'rule', 'category': rule['category'], 'rule_id': rule['rule_id']})
        if retrieved:
            evidence.append({'component': 'retrieval', 'category': retrieved['category'],
                             'support_families': retrieved['support_families']})
        local_labels = {item['category'] for item in evidence if 'category' in item}
        if len(local_labels) > 1:
            return {**result, 'motivo_revisao': 'fontes_locais_discordam', 'evidencias': evidence}
        if self.baseline is not None:
            try:
                base = self.baseline.predict(description)
                if base['categoria'] is not None:
                    evidence.append({'component': 'baseline', 'category': base['categoria']})
            except (OSError, ValueError, KeyError):
                evidence.append({'component': 'baseline', 'status': 'unavailable'})
        if not local_labels:
            return {**result, 'motivo_revisao': 'sem_evidencia_local', 'evidencias': evidence}
        selected = next(iter(local_labels))
        base_disagrees = any(item.get('component') == 'baseline' and item.get('category') != selected
                             for item in evidence if 'category' in item)
        return {'categoria': selected, 'nome_categoria': CATEGORIES[selected], 'confianca': None,
                'requer_revisao': True,
                'motivo_revisao': 'baseline_discorda_revisao' if base_disagrees else 'sugestao_local_revisao',
                'evidencias': evidence}
