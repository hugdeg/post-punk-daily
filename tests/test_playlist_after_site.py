import os
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
from playlist_after_site import select_target,verified_target
ARTIST="fixture-city"
HTML='<link rel="canonical" href="https://post-punk-daily.deghorain.com/artistes/fixture-city/"><meta property="og:title" content="Fixture — PPD">'
CAT=[{"id":ARTIST,"name":"Fixture"}]

class PlaylistTarget(unittest.TestCase):
    def test_connector_push(self):
        fetch=Mock(return_value=HTML)
        self.assertEqual(verified_target("push",ARTIST,"",CAT,fetch),ARTIST)
        fetch.assert_called_once_with(ARTIST)
    def test_mobile_explicit(self):
        self.assertEqual(verified_target("workflow_dispatch","",ARTIST,CAT,Mock(return_value=HTML)),ARTIST)
    def test_technical_or_scheduled_no_network(self):
        fetch=Mock()
        for event,verified,explicit in [("push","",ARTIST),("schedule",ARTIST,ARTIST),("workflow_dispatch",ARTIST,"")]:
            self.assertEqual(verified_target(event,verified,explicit,CAT,fetch),"")
        fetch.assert_not_called()
    def test_reject_invalid(self):
        with self.assertRaises(ValueError):select_target("push","../untrusted","")
    def test_wrong_live_page_blocks_dispatch(self):
        with self.assertRaises(ValueError):verified_target("push",ARTIST,"",CAT,Mock(return_value="<html>bad</html>"),attempts=1)
    def test_not_in_catalogue_blocks_dispatch(self):
        with self.assertRaises(ValueError):verified_target("workflow_dispatch","",ARTIST,[],Mock(return_value=HTML),attempts=1)
    def test_delayed_deployment_retries(self):
        self.assertEqual(verified_target("push",ARTIST,"",CAT,Mock(side_effect=[OSError(),HTML]),attempts=2,pause=lambda _:None),ARTIST)

if __name__=="__main__":unittest.main()
