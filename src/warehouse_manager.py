"""In-memory management of warehouses."""

import math
from threading import Lock
from uuid import uuid4

from varasto import Varasto


class WarehouseManager:
    """Keeps the warehouses managed by this running application."""

    def __init__(self):
        """Start with no warehouses."""
        self._warehouses = {}
        self._lock = Lock()

    def list_warehouses(self):
        """Return a serializable summary of every warehouse."""
        with self._lock:
            return [
                self._as_dict(warehouse_id, warehouse)
                for warehouse_id, warehouse in self._warehouses.items()
            ]

    def create_warehouse(self, name, capacity):
        """Create an empty warehouse and return its summary."""
        self._validate_name(name)
        capacity = self._positive_number(capacity, "Tilavuuden")

        warehouse = {"name": name.strip(), "inventory": Varasto(capacity)}
        warehouse_id = str(uuid4())
        with self._lock:
            self._warehouses[warehouse_id] = warehouse
            return self._as_dict(warehouse_id, warehouse)

    @staticmethod
    def _validate_name(name):
        """Reject empty or non-string warehouse names."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Varaston nimi ei voi olla tyhjä.")

    def change_inventory(self, warehouse_id, amount, add):
        """Add to or remove from a warehouse, returning its updated summary."""
        amount = self._positive_number(amount, "Määrän")
        with self._lock:
            warehouse = self._warehouses.get(warehouse_id)
            if warehouse is None:
                raise KeyError("Varastoa ei löytynyt.")

            inventory = warehouse["inventory"]
            self._apply_change(inventory, amount, add)
            return self._as_dict(warehouse_id, warehouse)

    @staticmethod
    def _apply_change(inventory, amount, add):
        """Apply an addition or removal to inventory."""
        if add:
            inventory.lisaa_varastoon(amount)
        else:
            inventory.ota_varastosta(amount)

    @staticmethod
    def _positive_number(value, label):
        """Validate and normalize a finite positive number."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} pitää olla numero.")
        try:
            value = float(value)
        except OverflowError as error:
            message = f"{label} pitää olla äärellinen numero."
            raise ValueError(message) from error
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{label} pitää olla nollaa suurempi.")
        return value

    @staticmethod
    def _as_dict(warehouse_id, warehouse):
        """Convert an internal warehouse to its public representation."""
        inventory = warehouse["inventory"]
        return {
            "id": warehouse_id,
            "name": warehouse["name"],
            "capacity": inventory.tilavuus,
            "saldo": inventory.saldo,
            "available": inventory.paljonko_mahtuu(),
        }
