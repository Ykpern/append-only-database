from log_database import Database
from tempfile import TemporaryDirectory
from pathlib import Path
with TemporaryDirectory() as d:
    p = Path(d) / 'db'
    db = Database(p)
    db.put('a', 1)
    db.put('b', 2)
    db.delete('a')
    reloaded = Database(p)
    assert reloaded.get('a') is None and reloaded.get('b') == 2
print('Journal tests passed')
