"""Stream a local ZIP without expanding or exposing personal columns."""
import collections
import csv
import io
import json
import zipfile


def inspect(path='archive.zip'):
    counts = collections.Counter(); countries = collections.Counter(); merchants = set()
    with zipfile.ZipFile(path) as z:
        name = z.namelist()[0]
        rows = csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig', newline=''))
        for row in rows:
            counts[row['merchant_category']] += 1
            countries[row['country']] += 1
            merchants.add(row['merchant'])
    return {'rows': sum(counts.values()), 'categories': counts, 'countries': countries,
            'unique_merchants': len(merchants)}


if __name__ == '__main__':
    print(json.dumps(inspect(), ensure_ascii=False, indent=2))
