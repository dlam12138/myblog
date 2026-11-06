import importlib.util
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("preview_reading", SCRIPTS / "preview_reading.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
sys.path.pop(0)


class LocalSettingsTests(unittest.TestCase):
    def setUp(self):
        self.server = preview.ThreadingHTTPServer(("127.0.0.1", 0), preview.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def post(self, fields, origin=None):
        return Request(self.base + "/_local/weread/save", data=urlencode(fields).encode(),
                       headers={"Origin": origin or self.base, "Content-Type": "application/x-www-form-urlencoded"})

    def assert_status(self, status, request):
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, status)

    def test_cross_origin_save_is_rejected(self):
        with patch.object(preview, "save_key") as save:
            self.assert_status(403, self.post({"csrf": preview.TOKEN, "key": "wrk-local-test-only"}, "https://untrusted.example"))
            save.assert_not_called()

    def test_invalid_token_is_rejected(self):
        with patch.object(preview, "save_key") as save:
            self.assert_status(403, self.post({"csrf": "wrong", "key": "wrk-local-test-only"}))
            save.assert_not_called()

    def test_rebinding_host_is_rejected(self):
        request = Request(self.base + "/_local/weread/", headers={"Host": "untrusted.example"})
        self.assert_status(403, request)

    def test_key_is_not_returned_to_browser(self):
        with patch.object(preview, "save_key") as save:
            response = urlopen(self.post({"csrf": preview.TOKEN, "key": "wrk-local-test-only"})).read().decode()
            self.assertNotIn("wrk-local-test-only", response)
            save.assert_called_once_with("wrk-local-test-only")
        with patch.object(preview, "configured", return_value=True):
            state = json.load(urlopen(self.base + "/_local/weread/status"))
            self.assertTrue(state["configured"])
            self.assertNotIn("key", state)

    def test_dot_env_is_not_served(self):
        self.assert_status(404, self.base + "/.env")

    def test_key_save_preserves_other_environment_values(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(preview, "ROOT", Path(folder)), patch.dict(preview.os.environ):
            path = Path(folder) / ".env"
            path.write_text("OTHER=keep\nWEREAD_API_KEY=old\n", encoding="utf-8")
            preview.save_key("wrk-local-test-only")
            self.assertEqual(path.read_text(), "OTHER=keep\nWEREAD_API_KEY=wrk-local-test-only\n")
            with self.assertRaises(ValueError):
                preview.save_key("wrk-test\nOTHER=replace")


if __name__ == "__main__":
    unittest.main()
