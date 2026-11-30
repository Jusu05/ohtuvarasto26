"""Tests for the warehouse manager."""

import unittest

from warehouse_manager import WarehouseManager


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


if __name__ == "__main__":
    unittest.main()
