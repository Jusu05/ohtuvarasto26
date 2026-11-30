"""Tests for the warehouse manager and its web API."""

from http.server import ThreadingHTTPServer
import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import WarehouseManager, create_handler


class TestWarehouseManager(unittest.TestCase):
    def setUp(self):
        self.manager = WarehouseManager()

    def test_create_warehouse_starts_empty(self):
        warehouse = self.manager.create_warehouse("Päävarasto", 10)

        self.assertEqual(warehouse["name"], "Päävarasto")
        self.assertEqual(warehouse["capacity"], 10)
        self.assertEqual(warehouse["saldo"], 0)
        self.assertEqual(warehouse["available"], 10)

    def test_create_multiple_warehouses(self):
        self.manager.create_warehouse("A", 10)
        self.manager.create_warehouse("B", 20)

        names = [item["name"] for item in self.manager.list_warehouses()]
        self.assertEqual(names, ["A", "B"])

    def test_add_and_remove_inventory(self):
        warehouse = self.manager.create_warehouse("Päävarasto", 10)

        updated = self.manager.change_inventory(warehouse["id"], 7, add=True)
        self.assertEqual(updated["saldo"], 7)
        self.assertEqual(updated["available"], 3)

        updated = self.manager.change_inventory(warehouse["id"], 4, add=False)
        self.assertEqual(updated["saldo"], 3)

    def test_reject_invalid_warehouse_details(self):
        for name, capacity in ((" ", 10), ("A", 0), ("A", -1), ("A", float("inf"))):
            with self.subTest(name=name, capacity=capacity):
                with self.assertRaises(ValueError):
                    self.manager.create_warehouse(name, capacity)

    def test_reject_invalid_inventory_amount(self):
        warehouse = self.manager.create_warehouse("Päävarasto", 10)

        for amount in (0, -1, float("nan"), "one", True):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    self.manager.change_inventory(warehouse["id"], amount, add=True)

    def test_unknown_warehouse_is_not_changed(self):
        with self.assertRaises(KeyError):
            self.manager.change_inventory("missing", 1, add=True)


class TestWarehouseAPI(unittest.TestCase):
    def setUp(self):
        self.manager = WarehouseManager()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(self.manager))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, path, data=None):
        body = None if data is None else json.dumps(data).encode("utf-8")
        request = Request(self.base_url + path, data=body)
        if body is not None:
            request.add_header("Content-Type", "application/json")
        with urlopen(request) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_create_and_update_warehouse_over_http(self):
        status, warehouse = self.request(
            "/api/warehouses", {"name": "Juomavarasto", "capacity": 15}
        )
        self.assertEqual(status, 201)

        status, warehouse = self.request(
            f"/api/warehouses/{warehouse['id']}/add", {"amount": 5}
        )
        self.assertEqual(status, 200)
        self.assertEqual(warehouse["saldo"], 5)

        status, warehouses = self.request("/api/warehouses")
        self.assertEqual(status, 200)
        self.assertEqual(len(warehouses), 1)
        self.assertEqual(warehouses[0]["available"], 10)

    def test_invalid_request_returns_bad_request(self):
        with self.assertRaises(HTTPError) as error:
            self.request("/api/warehouses", {"name": "", "capacity": 10})

        self.assertEqual(error.exception.code, 400)

    def test_home_page_is_served(self):
        with urlopen(self.base_url + "/") as response:
            page = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn("Varastotilanne", page)


if __name__ == "__main__":
    unittest.main()
