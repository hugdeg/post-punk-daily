from unittest import TestCase
from unittest.mock import Mock
from scripts.monitor_photo import verify_photo_retry, record_photo_result

class PhotoRetryTest(TestCase):
    def setUp(self):
        self.page = Mock()
        self.report = Mock()
        self.inspect = Mock()
        self.data = {"url":"https://example.test/artist.jpg", "w":640, "h":480}
    def test_no_retry_if_no_failures(self):
        verify_photo_retry(self.page, [], self.report, self.inspect)
        self.page.reload.assert_not_called()
        self.report.assert_not_called()
    def test_one_reload_for_multiple_photos(self):
        self.inspect.return_value = self.data
        verify_photo_retry(self.page, ["one","two"], self.report, self.inspect)
        self.page.reload.assert_called_once()
        self.assertEqual(self.inspect.call_count, 2)
        self.assertEqual(self.report.call_count, 2)
        self.assertEqual([x.args[2] for x in self.report.call_args_list], ["ok","ok"])
        self.assertTrue(all("recovered" in x.args[3] for x in self.report.call_args_list))
    def test_persistent_failure_is_not_pass(self):
        self.inspect.side_effect = TimeoutError("image unavailable")
        verify_photo_retry(self.page, ["one"], self.report, self.inspect)
        self.report.assert_called_once()
        self.assertEqual(self.report.call_args.args[2], "fail")
        self.page.reload.assert_called_once()
    def test_navigation_failure_is_failure_for_all(self):
        self.page.reload.side_effect = TimeoutError("page unavailable")
        verify_photo_retry(self.page, ["one","two"], self.report, self.inspect)
        self.assertEqual(self.report.call_count,2)
        self.assertTrue(all(x.args[2]=="fail" for x in self.report.call_args_list))
        self.inspect.assert_not_called()
    def test_first_pass_image(self):
        record_photo_result(self.report,"one",self.data)
        self.assertEqual(self.report.call_args.args[:3],("photo","one","ok"))
        self.assertNotIn("recovered",self.report.call_args.args[3])
