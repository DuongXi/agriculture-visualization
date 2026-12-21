"""HTTP contract checks for the local warehouse dashboard."""

from http.server import ThreadingHTTPServer
import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
import unittest

from src.main import make_handler


class WarehouseServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = []

        def query(statement, params=()):
            cls.calls.append((statement, params))
            if "FROM gold.releases" in statement:
                return []
            if "FROM gold.region_summary" in statement:
                return []
            if "FROM gold.gold_data_quality" in statement and not params:
                return [{"records": 0, "observed_seasons": 0}]
            return []

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(query))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def get(self, path):
        return urlopen(f"http://127.0.0.1:{self.server.server_port}{path}")

    def test_dashboard_and_empty_release(self):
        self.assertIn(b"Agricultural Data Warehouse", self.get("/").read())
        data = json.load(self.get("/api/summary"))
        self.assertIsNone(data["release"])
        self.assertEqual(data["regions"], [])

    def test_bounded_production_query(self):
        self.assertEqual(json.load(self.get("/api/production?limit=12")), {"rows": []})
        self.assertIn((12,), [params for _, params in self.calls])
        with self.assertRaises(HTTPError) as error:
            self.get("/api/production?limit=501")
        self.assertEqual(error.exception.code, 400)

    def test_unknown_endpoint(self):
        with self.assertRaises(HTTPError) as error:
            self.get("/api/not-a-table")
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
