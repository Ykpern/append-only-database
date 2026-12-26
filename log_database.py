import json
from pathlib import Path

class Database:

    def __init__(self, path):
        self.path = Path(path)
        self.index = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                self.apply(json.loads(line))

    def apply(self, op):
        if op['type'] == 'put':
            self.index[op['key']] = op['value']
        else:
            self.index.pop(op['key'], None)

    def write(self, op):
        with self.path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(op) + '\n')
        self.apply(op)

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
