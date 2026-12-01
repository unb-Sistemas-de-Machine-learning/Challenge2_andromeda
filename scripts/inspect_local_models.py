"""Offline safetensors header inventory; never loads or downloads weights."""
import json
import struct
from pathlib import Path


def inspect(path):
    with path.open('rb') as f:
        n = struct.unpack('<Q', f.read(8))[0]
        if n > 10_000_000:
            raise ValueError('invalid header length')
        tensors = json.loads(f.read(n))
    entries = {k: v for k, v in tensors.items() if k != '__metadata__'}
    payload = path.stat().st_size - n - 8
    return {'path': str(path.resolve()), 'bytes': path.stat().st_size,
            'tensors': len(entries), 'complete': max(v['data_offsets'][1] for v in entries.values()) <= payload,
            'classifier_shape': entries.get('classifier.weight', {}).get('shape'),
            'embedding_shape': next((v['shape'] for k,v in entries.items() if k.endswith('embeddings.word_embeddings.weight')), None)}


if __name__ == '__main__':
    for p in Path('.').glob('*.safetensors*'):
        print(json.dumps(inspect(p), ensure_ascii=False))
