from unittest import TestCase
from unittest.mock import Mock, patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/social"))
from preflight import preflight
from publish import Outcome
class PreflightTest(TestCase):
    def setUp(self):
        self.env={"PPD_SOCIAL_NETWORKS":"facebook,instagram,whatsapp","PPD_META_VERSION":"v24.0","PPD_FB_PAGE_ID":"12","PPD_IG_USER_ID":"34","PPD_FB_TOKEN":"test-only-fb","PPD_IG_TOKEN":"test-only-ig"}
        self.query=Mock()
    def test_default_no_request(self):
        with patch.dict("os.environ",self.env,clear=True):
            self.assertEqual(preflight(query=self.query),{"facebook":"configured_not_tested","instagram":"configured_not_tested"})
        self.query.assert_not_called()
    def test_identity_readonly_and_mismatch(self):
        self.query.side_effect=[{"id":"12"},{"id":"56"}]
        with patch.dict("os.environ",self.env,clear=True):
            result=preflight(True,self.query)
        self.assertEqual(result,{"facebook":"identity_verified_permissions_unverified","instagram":"identity_mismatch"})
        self.assertEqual([x.args[0] for x in self.query.call_args_list],["12?fields=id","34?fields=id"])
        self.assertTrue(all(len(x.args)==2 and not x.kwargs for x in self.query.call_args_list))
    def test_validate_all_before_any_request(self):
        self.env["PPD_IG_USER_ID"]="34/photos"
        with patch.dict("os.environ",self.env,clear=True):
            with self.assertRaises(ValueError): preflight(True,self.query)
        self.query.assert_not_called()
    def test_provider_error_not_permissions(self):
        self.query.side_effect=Outcome("blocked","provider_rejected")
        with patch.dict("os.environ",self.env,clear=True):
            self.assertEqual(set(preflight(True,self.query).values()),{"connection_unverified"})
    def test_whatsapp_has_no_probe(self):
        with patch.dict("os.environ",{"PPD_SOCIAL_NETWORKS":"whatsapp"},clear=True):
            self.assertEqual(preflight(True,self.query),{})
        self.query.assert_not_called()
