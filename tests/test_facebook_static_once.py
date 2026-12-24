import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/social'))
from unittest import TestCase
from unittest.mock import Mock
from facebook_static_caravan_once import run,PAGE
from publish import Outcome
A={"url":"https://post-punk-daily.deghorain.com/artistes/static-caravan-leeds/","name":"Static Caravan"}
POST={"id":PAGE+"_123","message":"Static Caravan "+A["url"],"permalink_url":"https://www.facebook.com/"+PAGE+"/posts/123"}
class TestOnce(TestCase):
 def test_success_and_readback(self):
    q=Mock(side_effect=[{"id":PAGE},{"data":[]},POST])
    send=Mock(return_value=POST["id"])
    x=run(A,"fake",q,send,lambda _:None)
    self.assertEqual(x["state"],"published");self.assertEqual(x["remote_id"],POST["id"]);send.assert_called_once_with(A)
 def test_already_exists_no_send(self):
    q=Mock(side_effect=[{"id":PAGE},{"data":[POST]}]); send=Mock()
    self.assertEqual(run(A,"fake",q,send)["code"],"verified_existing");send.assert_not_called()
 def test_bad_identity(self):
    send=Mock()
    self.assertEqual(run(A,"fake",Mock(return_value={"id":"999"}),send)["state"],"blocked");send.assert_not_called()
 def test_ambiguous_never_retry(self):
    q=Mock(side_effect=[{"id":PAGE},{"data":[]}])
    send=Mock(side_effect=Outcome("uncertain","publish_not_confirmed"))
    self.assertEqual(run(A,"fake",q,send,lambda _:None)["state"],"uncertain");send.assert_called_once()
 def test_unverified_send(self):
    q=Mock(side_effect=[{"id":PAGE},{"data":[]}]+[{"data":[]}]*10)
    send=Mock(return_value=POST["id"])
    r=run(A,"fake",q,send,lambda _:None)
    self.assertEqual(r["state"],"uncertain");send.assert_called_once()
 def test_possible_existing(self):
    q=Mock(side_effect=[{"id":PAGE},{"data":[{"message":"Static Caravan","id":"123"}]}]); send=Mock()
    self.assertEqual(run(A,"fake",q,send)["state"],"uncertain");send.assert_not_called()

 def test_fallback_read(self):
    q=Mock(side_effect=[{"id":PAGE},ValueError("posts rejected"),{"data":[]},POST])
    send=Mock(return_value=POST["id"])
    self.assertEqual(run(A,"fake",q,send,lambda _:None)["state"],"published");send.assert_called_once()
 def test_all_reads_failed(self):
    q=Mock(side_effect=[{"id":PAGE},ValueError(),ValueError(),ValueError()])
    send=Mock()
    self.assertEqual(run(A,"fake",q,send)["code"],"all_page_posts_reads_failed");send.assert_not_called()
