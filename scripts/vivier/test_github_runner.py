import sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
import github_runner as g
import vivier as v
class RunnerTests(unittest.TestCase):
    def test_checkpoint_roundtrip_keeps_outbox_and_observation(self):
        client=Mock();state={}
        def operation(o):
            if o["action"]=="checkpoint-save":state["payload"]=o["payload"];return {"ok":True}
            return state
        client.operation.side_effect=operation
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.sqlite";c=v.db(p)
            c.execute("INSERT INTO ppd_outbox_v3 VALUES (?,?,?)",("https://example.com/","{}",1));c.commit()
            g.checkpoint(client,c,p);c.close()
            restored=Path(d)/"b.sqlite";g.restore(client,restored)
            with sqlite3.connect(restored) as c:
                self.assertEqual(c.execute("select count(*) from ppd_outbox_v3").fetchone()[0],1)
    def test_checkpoint_failure_never_confirmed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.sqlite";c=v.db(p)
            try:
                client=Mock();client.operation.return_value={"ok":False}
                with self.assertRaises(RuntimeError):g.checkpoint(client,c,p)
            finally:c.close()
