import json
import hashlib
import os
import tempfile
from pathlib import Path

MAX_FRAME_BYTES = 4 * 1024 * 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def validate_operations(operations):
    if not isinstance(operations, list) or not operations:
        raise ValueError('Nonempty transaction required')
    for op in operations:
        if not isinstance(op, dict) or op.get('type') not in ('put','delete') or not isinstance(op.get('key'),str) or not op['key']:
            raise ValueError('Invalid journal operation')
        if op['type']=='put' and 'value' not in op:
            raise ValueError('Missing put value')
    return json.loads(canonical(operations))


def frame(sequence, operations):
    body = {'version':1,'sequence':sequence,'operations':operations}
    record = canonical({'body':body,'sha256':hashlib.sha256(canonical(body)).hexdigest()}) + b'\n'
    if len(record) > MAX_FRAME_BYTES:
        raise ValueError('Transaction exceeds journal frame limit')
    return record


class Database:

    def __init__(self, path, recover_tail=False):
        self.path = Path(path)
        self.index = {}
        self.sequence = 0
        self.recovered_bytes = 0
        if self.path.exists():
            mode = 'r+b' if recover_tail else 'rb'
            with self.path.open(mode) as f:
                while True:
                    offset=f.tell()
                    line=f.readline(MAX_FRAME_BYTES+1)
                    if not line: break
                    if len(line)>MAX_FRAME_BYTES:
                        raise ValueError(f'Oversized journal frame at byte {offset}')
                    if not line.endswith(b'\n'):
                        if not recover_tail:
                            raise ValueError(f'Incomplete journal tail at byte {offset}')
                        self.recovered_bytes=len(line)
                        f.seek(offset); f.truncate(); f.flush(); os.fsync(f.fileno())
                        break
                    try:
                        row=json.loads(line)
                        if 'body' in row:
                            body=row['body']
                            if body['version']!=1 or body['sequence']!=self.sequence+1:
                                raise ValueError('Invalid journal sequence')
                            if hashlib.sha256(canonical(body)).hexdigest()!=row['sha256']:
                                raise ValueError('Journal checksum mismatch')
                            operations=validate_operations(body['operations'])
                        else:
                            # Original EP journal format: one operation per JSON line.
                            operations=validate_operations([row])
                    except (ValueError,TypeError,KeyError) as exc:
                        raise ValueError(f'Invalid complete journal frame at byte {offset}: {exc}') from exc
                    for op in operations: self.apply(op)
                    self.sequence+=1

    def apply(self, op):
        if op['type'] == 'put':
            self.index[op['key']] = op['value']
        elif op['type'] == 'delete':
            self.index.pop(op['key'], None)
        else:
            raise ValueError('Unknown operation')

    def write(self, op):
        self.transaction([op])

    def transaction(self, operations):
        """Validate all mutations, persist one checksummed frame, then apply in memory."""
        operations=validate_operations(operations)
        record=frame(self.sequence+1,operations)
        with self.path.open('ab') as f:
            f.write(record); f.flush(); os.fsync(f.fileno())
        for op in operations: self.apply(op)
        self.sequence+=1

    def compact(self):
        """Replace the journal with a verified live-state snapshot (single writer)."""
        temp=None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix='.journal-', delete=False) as f:
                temp=Path(f.name)
                for sequence,(key,value) in enumerate(sorted(self.index.items()),1):
                    f.write(frame(sequence,[{'type':'put','key':key,'value':value}]))
                f.flush(); os.fsync(f.fileno())
            reopened=Database(temp)
            if reopened.index!=self.index:
                raise ValueError('Compaction verification failed')
            before=self.sequence
            os.replace(temp,self.path)
            self.sequence=reopened.sequence
            return {'before_frames':before,'after_frames':self.sequence,'verified':True}
        finally:
            if temp is not None: temp.unlink(missing_ok=True)

    def put(self, key, value):
        self.write({'type': 'put', 'key': key, 'value': value})

    def delete(self, key):
        self.write({'type': 'delete', 'key': key})

    def get(self, key):
        return self.index.get(key)
if __name__ == '__main__':
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as d:
        db = Database(Path(d) / 'demo.jsonl')
        db.put('hello', 'world')
        print(db.get('hello'))
