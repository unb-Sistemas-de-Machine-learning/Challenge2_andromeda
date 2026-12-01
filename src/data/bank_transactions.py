"""Read the supplied XLSX inside its ZIP with the Python standard library."""
from collections import Counter
from io import BytesIO
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'Bank Transactions Dataset.zip'
INNER = 'Bank Transactions Dataset/laramee26openBankTransactionData.xlsx'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

# The source's second worksheet defines these categories. Blank/ambiguous labels
# and labels for income, savings, insurance, etc. are deliberately excluded.
LABEL_MAP = {
    'Groceries': 1, 'Dine Out': 1,
    'Travel': 2,
    'Bills': 3, 'Mortgage': 3, 'Rent': 3,
    'Health': 4,
    'Clothes': 5, 'Entertainment': 5, 'Other Shopping': 5,
}


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text or '').casefold().split())


def group_key(text):
    """A conservative prefix groups card suffixes and similar merchant variants."""
    letters = re.sub(r'[^a-z0-9]', '', normalize(text))
    letters = re.sub(r'\d', '', letters)
    return letters[:8] or 'empty'


def read_sheets():
    with ZipFile(SOURCE) as outer:
        with ZipFile(BytesIO(outer.read(INNER))) as book:
            shared = ET.fromstring(book.read('xl/sharedStrings.xml'))
            strings = [''.join(t.text or '' for t in si.iter(NS+'t')) for si in shared]
            result=[]
            for number, width in ((1,10),(2,2)):
                root=ET.fromstring(book.read(f'xl/worksheets/sheet{number}.xml'))
                rows=[]
                for row in root.iter(NS+'row'):
                    values=['']*width
                    for cell in row.findall(NS+'c'):
                        col=re.match('[A-Z]+',cell.attrib['r']).group()
                        index=0
                        for letter in col: index=index*26+ord(letter)-64
                        if index>width: continue
                        value=cell.find(NS+'v')
                        text=value.text if value is not None else ''
                        if cell.attrib.get('t')=='s' and text: text=strings[int(text)]
                        values[index-1]=text or ''
                    rows.append(values)
                result.append(rows)
    return result


def records():
    rows,_=read_sheets()
    header=rows[0]
    for values in rows[1:]:
        if any(values): yield dict(zip(header,values))


def eligible_records():
    seen=set()
    for row in records():
        label=row['Category'].strip()
        description=row['Transaction Description']
        if label not in LABEL_MAP or not normalize(description): continue
        # Identical transaction facts are duplicates; recurring merchant names are not.
        fingerprint=(row['Transaction Date'],row['Transaction Type'],normalize(description),
                     row['Debit Amount'],row['Credit Amount'],label)
        if fingerprint in seen: continue
        seen.add(fingerprint)
        yield {'description':description, 'normalized':normalize(description),
               'group':group_key(description), 'original_label':label,
               'category':LABEL_MAP[label]}
