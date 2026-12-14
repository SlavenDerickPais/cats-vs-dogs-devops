import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app


class TestCatsVsDogsApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        app.votes["cats"] = 0
        app.votes["dogs"] = 0
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.CatsVsDogsHandler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def test_health_endpoint(self) -> None:
        with urlopen(self._url("/health")) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data["status"], "ok")
        self.assertIn("version", data)
        self.assertIn("pod", data)

    def test_home_page_renders_html(self) -> None:
        with urlopen(self._url("/")) as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8")
        self.assertIn("Cats vs Dogs", body)
        self.assertIn("Vote Cats", body)
        self.assertIn("Vote Dogs", body)

    def test_voting_endpoints(self) -> None:
        req = Request(self._url("/api/vote?choice=cats"), method="POST")
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data["votes"]["cats"], 1)

        bad_req = Request(self._url("/api/vote?choice=birds"), method="POST")
        with self.assertRaises(HTTPError) as ctx:
            urlopen(bad_req)
        self.assertEqual(ctx.exception.code, 400)
        ctx.exception.close()

    def test_config_endpoint_does_not_leak_password(self) -> None:
        os.environ["DB_PASSWORD"] = "SensitiveTestSecret!"
        with urlopen(self._url("/api/config")) as resp:
            self.assertEqual(resp.status, 200)
            raw = resp.read().decode("utf-8")
        self.assertNotIn("SensitiveTestSecret!", raw)

    def test_metrics_endpoint(self) -> None:
        with urlopen(self._url("/metrics")) as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8")
        self.assertIn("cats_vs_dogs_up 1", body)
        self.assertIn("cats_vs_dogs_votes_total", body)
        self.assertIn("cats_vs_dogs_http_requests_total", body)

    def test_background_tasks(self) -> None:
        app.run_task("init")
        app.run_task("cleanup")


if __name__ == "__main__":
    unittest.main()
