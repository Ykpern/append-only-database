import json
import tempfile
import unittest
from pathlib import Path
from log_database import Database
from database_replay import run


class JournalTests(unittest.TestCase):
    def test_transaction_and_legacy_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal'
            path.write_text(json.dumps({'type':'put','key':'legacy','value':1})+'\n',encoding='utf-8')
            db=Database(path)
            db.transaction([{'type':'put','key':'a','value':2},{'type':'delete','key':'legacy'}])
            self.assertEqual(Database(path).index,{'a':2})
            before=path.read_bytes()
            with self.assertRaises(ValueError): db.transaction([{'type':'put','key':'b','value':3},{'type':'unknown','key':'a'}])
            self.assertEqual(path.read_bytes(),before)
            self.assertIsNone(db.get('b'))

    def test_explicit_torn_tail_recovery_and_checksum_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal'; db=Database(path); db.put('a',1)
            good=path.read_bytes()
            with path.open('ab') as f: f.write(b'{"body":')
            with self.assertRaisesRegex(ValueError,'Incomplete'): Database(path)
            recovered=Database(path,recover_tail=True)
            self.assertEqual(recovered.recovered_bytes,8)
            self.assertEqual(path.read_bytes(),good)
            path.write_bytes(good.replace(b'"value":1',b'"value":9'))
            with self.assertRaisesRegex(ValueError,'checksum'): Database(path,recover_tail=True)
            self.assertNotEqual(path.read_bytes(),good)

    def test_compaction_preserves_state_and_allows_subsequent_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal'; db=Database(path)
            db.put('a',1); db.put('a',2); db.delete('b')
            self.assertEqual(db.compact(),{'before_frames':3,'after_frames':1,'verified':True})
            db.put('c',{'nested':True})
            self.assertEqual(Database(path).index,{'a':2,'c':{'nested':True}})

    def test_batch_report(self):
        report=run({'operations':[{'type':'batch','operations':[{'type':'put','key':'x','value':1},{'type':'put','key':'y','value':2}]},{'type':'delete','key':'y'}],'compact_in_place':True})
        self.assertEqual(report['state'],{'x':1})
        self.assertTrue(report['durable_compaction']['verified'])
        self.assertTrue(report['engineering_analysis']['equivalent'])


if __name__=='__main__':unittest.main()
