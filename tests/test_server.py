import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

from app.server import create_server, shutdown_gracefully


class ServerTestCase(unittest.TestCase):
    def setUp(self):
        self.server = create_server("127.0.0.1", 0)  # port 0 = any free port
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.05})
        self.thread.start()
        self.stopped = False

    def tearDown(self):
        if not self.stopped:
            shutdown_gracefully(self.server)
        self.thread.join(timeout=3)

    def call(self, path, method="GET"):
        request = urllib.request.Request(self.base + path, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read()), response.headers
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read()), error.headers


class HealthTests(ServerTestCase):
    def test_health_ok(self):
        status, body, _ = self.call("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertIn("uptime_s", body)

    def test_health_reports_draining_as_503(self):
        self.server.draining.set()
        status, body, _ = self.call("/healthz")
        self.assertEqual((status, body["status"]), (503, "draining"))


class GreetTests(ServerTestCase):
    def test_default_name(self):
        self.assertEqual(self.call("/api/greet")[1], {"message": "Hello, world!"})

    def test_custom_name_with_spaces(self):
        name = urllib.parse.quote("Ada Lovelace")
        self.assertEqual(self.call(f"/api/greet?name={name}")[1],
                         {"message": "Hello, Ada Lovelace!"})

    def test_rejects_too_long_name(self):
        self.assertEqual(self.call("/api/greet?name=" + "x" * 51)[0], 400)

    def test_rejects_blank_name(self):
        self.assertEqual(self.call("/api/greet?name=%20")[0], 400)

    def test_rejects_bad_delay(self):
        self.assertEqual(self.call("/api/greet?delay_ms=abc")[0], 400)
        self.assertEqual(self.call("/api/greet?delay_ms=5000")[0], 400)


class RoutingTests(ServerTestCase):
    def test_unknown_path_is_404(self):
        self.assertEqual(self.call("/nope")[0], 404)

    def test_other_methods_are_405_with_allow_header(self):
        status, _, headers = self.call("/healthz", method="POST")
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "GET")


class ShutdownTests(ServerTestCase):
    def test_inflight_request_finishes_then_port_closes(self):
        result = {}

        def slow_request():
            result["response"] = self.call("/api/greet?name=slow&delay_ms=500")

        client = threading.Thread(target=slow_request)
        client.start()
        threading.Event().wait(0.15)      # let the request reach the server
        shutdown_gracefully(self.server)  # must wait for it, not cut it off
        self.stopped = True
        client.join(timeout=5)

        status, body, _ = result["response"]
        self.assertEqual((status, body["message"]), (200, "Hello, slow!"))
        with self.assertRaises(urllib.error.URLError):  # nothing listens any more
            urllib.request.urlopen(self.base + "/healthz", timeout=1)


if __name__ == "__main__":
    unittest.main()
