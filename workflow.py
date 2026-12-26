"""Replay a database mutation journal, compact a consistent snapshot into a separate journal and verify reconstructed state."""
from app import Database
from tempfile import TemporaryDirectory
from pathlib import Path

def run(data):
    with TemporaryDirectory() as d:
        source = Path(d) / 'journal'
        db = Database(source)
        reads = []
        for op in data['operations']:
            if op['type'] == 'put':
                db.put(op['key'], op['value'])
            elif op['type'] == 'delete':
                db.delete(op['key'])
            elif op['type'] == 'get':
                reads.append({'key': op['key'], 'value': db.get(op['key'])})
            else:
                raise ValueError('Unknown operation')
        restored = Database(source)
        dest = Path(d) / 'compact'
        compact = Database(dest)
        for k, v in sorted(restored.index.items()):
            compact.put(k, v)
        return {'reads': reads, 'state': restored.index, 'journal_entries': len(source.read_text().splitlines()) if source.exists() else 0, 'compact_entries': len(compact.index), 'verified': Database(dest).index == restored.index}
