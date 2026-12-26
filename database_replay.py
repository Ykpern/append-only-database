"""Replay a database mutation journal, compact a consistent snapshot into a separate journal and verify reconstructed state."""
from log_database import Database
from tempfile import TemporaryDirectory
from pathlib import Path

def base_run(data):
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
            elif op['type'] == 'batch':
                db.transaction(op['operations'])
            else:
                raise ValueError('Unknown operation')
        restored = Database(source)
        dest = Path(d) / 'compact'
        compact = Database(dest)
        for k, v in sorted(restored.index.items()):
            compact.put(k, v)
        report={'reads': reads, 'state': restored.index, 'journal_entries': restored.sequence, 'compact_entries': len(compact.index), 'verified': Database(dest).index == restored.index}
        if data.get('compact_in_place'):
            report['durable_compaction']=restored.compact()
        return report


from log_compaction import analyze as engineering_analysis

def run(data):
    """Execute core and independent engineering analyses on a shared scenario."""
    report = base_run(data)
    return {**report, "engineering_analysis": engineering_analysis(data)}
