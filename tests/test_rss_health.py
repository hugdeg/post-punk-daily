import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_rss_health import check, UTC

class HealthTest(unittest.TestCase):
 def setUp(self):
  self.now=dt.datetime(2026,12,24,5,45,tzinfo=UTC)
  self.report={'generated_at':'2026-12-24T04:20:00+00:00','sources':[{'status':'ok'}],'watch':[],'watch_sources':[{'status':'ok'}]}
 def test_daily_success(self): self.assertTrue(check(self.report,self.now)[0])
 def test_previous_day_stale(self):
  self.report['generated_at']='2026-12-23T22:17:00+00:00'
  self.assertFalse(check(self.report,self.now)[0])
 def test_no_agenda(self):
  self.report['watch_sources']=[{'status':'unavailable'}]
  self.assertFalse(check(self.report,self.now)[0])
 def test_future_and_malformed(self):
  self.report['generated_at']='2026-12-24T09:00:00+00:00'
  self.assertFalse(check(self.report,self.now)[0])
  self.assertFalse(check({},self.now)[0])
if __name__=='__main__': unittest.main()
