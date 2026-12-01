"""Offline, opt-in CSV/OFX import. Outputs remain private and unverified until holder review."""
import argparse
import collections
import csv
import hashlib
import hmac
import html
import json
import re
import secrets
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['record_id', 'source_id', 'bank_id', 'source_version', 'consent_ref', 'usage_scope',
          'source_kind', 'source_label',
          'description_original', 'description_normalized', 'family_id', 'group_id',
          'category', 'label_kind', 'quality_flag', 'training_eligible']
GENERIC = {'pix', 'pagamento', 'compra', 'debito', 'credito', 'transferencia',
           'transf', 'ted', 'doc', 'cartao', 'lancamento'}
SENSITIVE = [re.compile(p, re.I) for p in (
    r'[\w.+-]+@[\w.-]+\.[a-z]{2,}',
    r'(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)',
    r'(?<!\d)\d{2}[. ]?\d{3}[. ]?\d{3}[/ ]?\d{4}[- ]?\d{2}(?!\d)',
    r'(?<!\d)(?:\d[ -]?){13,19}(?!\d)',
    r'(?<!\d)\d{6,}(?!\d)',
    r'(?<!\d)(?:\+?55[ -]?)?(?:\(?\d{2}\)?[ -]?)?9\d{4}[ -]?\d{4}(?!\d)',
    r'\b(?:cpf|cnpj|conta|agencia|agência|chave pix|telefone|celular)\s*[:#-]?\s*[\w@.+/-]+'
)]


def normalized(text):
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def digest(key, *parts):
    return hmac.new(key, '\x1f'.join(map(str, parts)).encode('utf-8'), hashlib.sha256).hexdigest()[:24]


def load_consent(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    required = ('consent_id', 'source_id', 'bank_id', 'source_version')
    if any(not data.get(k) for k in required) or data.get('status') != 'granted' or not data.get('consent_evidence_attested'):
        raise ValueError('consent manifest is incomplete or not granted')
    if data.get('purpose') != 'research_expense_classifier' or not (data.get('allow_training') or data.get('allow_independent_evaluation')):
        raise ValueError('consent scope does not cover this project')
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]{3,80}', data[field]) for field in ('source_id', 'bank_id')):
        raise ValueError('source and bank identifiers must be nonpersonal codes')
    return data


def csv_rows(path, mapping):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or mapping.get('description') not in reader.fieldnames:
            raise ValueError('description column missing')
        for name, column in mapping.items():
            if column and column not in reader.fieldnames:
                raise ValueError(f'mapped column missing: {name}')
        for row in reader:
            yield {k: row.get(column, '') if column else '' for k, column in mapping.items()}


def ofx_rows(path):
    raw = Path(path).read_bytes()
    try:
        content = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        content = raw.decode('cp1252')
    blocks = re.findall(r'<STMTTRN\b[^>]*>(.*?)(?:</STMTTRN>|(?=<STMTTRN\b)|\Z)', content, flags=re.I | re.S)
    if not blocks:
        raise ValueError('no OFX statement transactions found')
    for block in blocks:
        def field(tag):
            match = re.search(r'<' + tag + r'\s*>\s*([^<\r\n]*)', block, re.I)
            return html.unescape(match.group(1).strip()) if match else ''
        yield {'description': field('NAME') or field('MEMO'), 'transaction_id': field('FITID'),
               'date': field('DTPOSTED'), 'amount': field('TRNAMT'), 'source_category': ''}


def read_review(path):
    if not path:
        return {}
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not {'record_id', 'category', 'reviewer_confirmation'} <= set(reader.fieldnames or []):
            raise ValueError('review columns missing')
        result = {}
        for row in reader:
            record_id = row['record_id']
            if record_id in result:
                raise ValueError('duplicate review record_id')
            if row['category'] not in {'1', '2', '3', '4', '5', ''}:
                raise ValueError('invalid reviewed category')
            if row['category'] and row['reviewer_confirmation'] != 'holder_confirmed':
                raise ValueError('holder confirmation missing')
            result[record_id] = row['category']
    return result


def build(source_rows, consent, key, kind, review=None):
    review = review or {}
    usage_scope = ('both' if consent.get('allow_training') and consent.get('allow_independent_evaluation')
                   else 'training' if consent.get('allow_training') else 'evaluation')
    rows, counts, seen = [], collections.Counter(), set()
    for line_no, raw in enumerate(source_rows, 1):
        description = str(raw.get('description') or '').strip()
        if not description:
            counts['missing_description'] += 1; continue
        if any(pattern.search(description) for pattern in SENSITIVE):
            counts['privacy_rejected'] += 1; continue
        clean = normalized(description)
        if not clean:
            counts['missing_description'] += 1; continue
        identity = raw.get('transaction_id') or f"{raw.get('date', '')}|{raw.get('amount', '')}|{clean}"
        record_id = digest(key, consent['source_id'], identity)
        if record_id in seen:
            counts['duplicate'] += 1; continue
        seen.add(record_id)
        family = digest(key, 'family', clean)
        category = review.get(record_id, '')
        if category == '4' and not consent.get('allow_health_category'):
            raise ValueError('health category requires separate consent scope')
        quality = 'generic' if clean in GENERIC or len(clean) < 5 else 'specific'
        source_label = str(raw.get('source_category') or '')[:100]
        if any(pattern.search(source_label) for pattern in SENSITIVE):
            source_label = ''
        rows.append({
            'record_id': record_id, 'source_id': consent['source_id'], 'bank_id': consent['bank_id'],
            'source_version': consent['source_version'],
            'consent_ref': digest(key, 'consent', consent['consent_id']),
            'usage_scope': usage_scope, 'source_kind': kind,
            'source_label': source_label,
            'description_original': description if consent.get('allow_original_description') else '',
            'description_normalized': clean, 'family_id': family,
            'group_id': digest(key, 'group', consent['source_id'], family),
            'category': category, 'label_kind': 'human_confirmed' if category else 'unverified_import',
            'quality_flag': quality, 'training_eligible': 'false'
        })
        counts['imported'] += 1
    unknown_reviews = set(review) - seen
    if unknown_reviews:
        raise ValueError('review contains unknown or rejected record_id')
    by_description = collections.defaultdict(set)
    for row in rows:
        if row['category']:
            by_description[row['description_normalized']].add(row['category'])
    for row in rows:
        conflict = len(by_description[row['description_normalized']]) > 1
        if conflict:
            counts['category_conflict'] += 1
        row['training_eligible'] = str(bool(row['category']) and not conflict and row['quality_flag'] == 'specific'
                                       and usage_scope in {'training', 'both'}).lower()
    counts['human_confirmed'] = sum(r['label_kind'] == 'human_confirmed' for r in rows)
    counts['training_eligible'] = sum(r['training_eligible'] == 'true' for r in rows)
    return rows, dict(sorted(counts.items()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init-key', type=Path, help='create local private HMAC key and exit')
    parser.add_argument('--input', type=Path)
    parser.add_argument('--map', type=Path, help='CSV field map JSON; not needed for OFX')
    parser.add_argument('--consent', type=Path)
    parser.add_argument('--key', type=Path)
    parser.add_argument('--review', type=Path, help='holder reviewed CSV; omit to make pending-review dataset')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    if args.init_key:
        if args.init_key.exists():
            parser.error('key path already exists')
        args.init_key.parent.mkdir(parents=True, exist_ok=True)
        args.init_key.write_bytes(secrets.token_bytes(32))
        print('local key created')
        return 0
    if not all((args.input, args.consent, args.key, args.output)):
        parser.error('--input, --consent, --key and --output are required')
    if args.output.exists() or args.output.resolve() == args.input.resolve():
        parser.error('output already exists or overlaps input')
    if args.input.stat().st_size > 20_000_000:
        parser.error('input exceeds 20 MB limit')
    key = args.key.read_bytes()
    if len(key) < 32:
        parser.error('key must contain at least 32 bytes')
    consent = load_consent(args.consent)
    review = read_review(args.review)
    kind = 'voluntary_ofx' if args.input.suffix.lower() == '.ofx' else 'voluntary_csv'
    if kind == 'voluntary_csv':
        if not args.map:
            parser.error('--map is required for CSV')
        mapping = json.loads(args.map.read_text(encoding='utf-8'))
        source_rows = csv_rows(args.input, mapping)
    else:
        source_rows = ofx_rows(args.input)
    rows, counts = build(source_rows, consent, key, kind, review)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    print(json.dumps({'source_kind': kind, 'counts': counts}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, UnicodeError, json.JSONDecodeError) as error:
        # Exception messages can contain paths or untrusted column names.
        print(f'import failed: {type(error).__name__}; check schema, consent and input locally', file=sys.stderr)
        sys.exit(1)
