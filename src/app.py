"""A small standard-library web application for managing warehouses."""

# pylint: disable=line-too-long

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from threading import Lock
from urllib.parse import urlparse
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
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Varaston nimi ei voi olla tyhjä.")
        capacity = self._positive_number(capacity, "Tilavuuden")

        warehouse = {"name": name.strip(), "inventory": Varasto(capacity)}
        warehouse_id = str(uuid4())
        with self._lock:
            self._warehouses[warehouse_id] = warehouse
            return self._as_dict(warehouse_id, warehouse)

    def change_inventory(self, warehouse_id, amount, add):
        """Add to or remove from a warehouse, returning its updated summary."""
        amount = self._positive_number(amount, "Määrän")
        with self._lock:
            warehouse = self._warehouses.get(warehouse_id)
            if warehouse is None:
                raise KeyError("Varastoa ei löytynyt.")

            inventory = warehouse["inventory"]
            if add:
                inventory.lisaa_varastoon(amount)
            else:
                inventory.ota_varastosta(amount)
            return self._as_dict(warehouse_id, warehouse)

    @staticmethod
    def _positive_number(value, label):
        """Validate and normalize a finite positive number."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} pitää olla numero.")
        try:
            value = float(value)
        except OverflowError as error:
            raise ValueError(f"{label} pitää olla äärellinen numero.") from error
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


HTML_PAGE = """<!doctype html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Varastot</title>
  <style>
    :root { color-scheme: light; font-family: system-ui, sans-serif; color: #172b3a; background: #f3f6f8; }
    * { box-sizing: border-box; }
    body { max-width: 960px; margin: 0 auto; padding: 2rem 1rem; }
    header { margin-bottom: 2rem; }
    h1 { margin-bottom: .35rem; }
    .muted { color: #526574; }
    .panel, .warehouse { background: white; border: 1px solid #dce4e9; border-radius: 12px; padding: 1.25rem; }
    .panel { margin-bottom: 1.5rem; }
    form { display: flex; flex-wrap: wrap; align-items: end; gap: .75rem; }
    label { display: grid; gap: .3rem; font-size: .9rem; font-weight: 600; }
    input { min-width: 150px; border: 1px solid #aab9c3; border-radius: 6px; padding: .65rem; font: inherit; }
    button { border: 0; border-radius: 6px; padding: .7rem 1rem; color: white; background: #176b54; font: inherit; font-weight: 650; cursor: pointer; }
    button:hover { background: #10533f; }
    .remove { background: #526574; }
    .remove:hover { background: #3d4e5a; }
    #warehouses { display: grid; gap: 1rem; }
    .warehouse h2 { margin: 0 0 .8rem; }
    .stats { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; margin-bottom: 1rem; }
    .stats strong { display: block; font-size: 1.15rem; }
    .actions { border-top: 1px solid #e5eaee; padding-top: 1rem; }
    .actions form { margin-bottom: .65rem; }
    .message { min-height: 1.5rem; color: #a12b2b; }
    .empty { padding: 1rem 0; }
    @media (max-width: 520px) { body { padding: 1rem; } form { align-items: stretch; } form label { width: 100%; } form input { width: 100%; } }
  </style>
</head>
<body>
  <header>
    <h1>Varastot</h1>
    <div class="muted">Luo varastoja ja seuraa niiden saldoa.</div>
  </header>
  <section class="panel" aria-labelledby="new-title">
    <h2 id="new-title">Luo uusi varasto</h2>
    <form id="create-form">
      <label>Varaston nimi<input name="name" required maxlength="100" placeholder="Esim. Päävarasto"></label>
      <label>Tilavuus<input name="capacity" type="number" min="0.01" step="any" required placeholder="100"></label>
      <button type="submit">Luo varasto</button>
    </form>
    <p id="message" class="message" role="status" aria-live="polite"></p>
  </section>
  <section aria-labelledby="list-title">
    <h2 id="list-title">Varastotilanne</h2>
    <div id="warehouses" aria-live="polite"></div>
  </section>
  <script>
    const container = document.querySelector('#warehouses');
    const message = document.querySelector('#message');

    async function request(path, data) {
      const response = await fetch(path, {
        method: data ? 'POST' : 'GET',
        headers: data ? { 'Content-Type': 'application/json' } : {},
        body: data ? JSON.stringify(data) : undefined
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Pyyntö epäonnistui.');
      return result;
    }

    function stat(label, value) {
      const item = document.createElement('div');
      const strong = document.createElement('strong');
      strong.textContent = Number(value).toLocaleString('fi-FI', { maximumFractionDigits: 2 });
      const caption = document.createElement('span');
      caption.textContent = label;
      item.append(strong, caption);
      return item;
    }

    function inventoryForm(warehouse, operation, label, buttonLabel, style = '') {
      const form = document.createElement('form');
      form.dataset.id = warehouse.id;
      form.dataset.operation = operation;
      const field = document.createElement('label');
      field.textContent = label;
      const input = document.createElement('input');
      input.name = 'amount';
      input.type = 'number';
      input.min = '0.01';
      input.step = 'any';
      input.required = true;
      input.placeholder = 'Määrä';
      field.append(input);
      const button = document.createElement('button');
      button.type = 'submit';
      button.textContent = buttonLabel;
      if (style) button.className = style;
      form.append(field, button);
      return form;
    }

    function render(warehouses) {
      container.replaceChildren();
      if (!warehouses.length) {
        const empty = document.createElement('p');
        empty.className = 'empty muted';
        empty.textContent = 'Varastoja ei ole vielä luotu.';
        container.append(empty);
        return;
      }
      for (const warehouse of warehouses) {
        const card = document.createElement('article');
        card.className = 'warehouse';
        const title = document.createElement('h2');
        title.textContent = warehouse.name;
        const stats = document.createElement('div');
        stats.className = 'stats';
        stats.append(
          stat('Saldo', warehouse.saldo),
          stat('Tilavuus', warehouse.capacity),
          stat('Vapaana', warehouse.available)
        );
        const actions = document.createElement('div');
        actions.className = 'actions';
        actions.append(
          inventoryForm(warehouse, 'add', 'Lisää varastoon', 'Lisää'),
          inventoryForm(warehouse, 'remove', 'Ota varastosta', 'Ota', 'remove')
        );
        card.append(title, stats, actions);
        container.append(card);
      }
    }

    async function refresh() {
      render(await request('/api/warehouses'));
    }

    document.querySelector('#create-form').addEventListener('submit', async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);
      try {
        await request('/api/warehouses', { name: data.get('name'), capacity: Number(data.get('capacity')) });
        form.reset();
        message.textContent = '';
        await refresh();
      } catch (error) { message.textContent = error.message; }
    });

    container.addEventListener('submit', async event => {
      const form = event.target.closest('form[data-operation]');
      if (!form) return;
      event.preventDefault();
      try {
        await request(`/api/warehouses/${form.dataset.id}/${form.dataset.operation}`, {
          amount: Number(new FormData(form).get('amount'))
        });
        message.textContent = '';
        await refresh();
      } catch (error) { message.textContent = error.message; }
    });

    refresh().catch(error => { message.textContent = error.message; });
  </script>
</body>
</html>
"""


def create_handler(manager):
    """Build a request handler connected to the given warehouse manager."""

    class WarehouseHandler(BaseHTTPRequestHandler):
        """Serve the app page and warehouse API requests."""

        def do_GET(self):  # pylint: disable=invalid-name
            """Serve the page or list warehouses."""
            path = urlparse(self.path).path
            if path == "/":
                self._send(200, HTML_PAGE, "text/html; charset=utf-8")
            elif path == "/api/warehouses":
                self._send(200, manager.list_warehouses())
            else:
                self._send(404, {"error": "Sivua ei löytynyt."})

        def do_POST(self):  # pylint: disable=invalid-name
            """Create a warehouse or update its inventory."""
            path = urlparse(self.path).path
            try:
                data = self._read_json()
                if path == "/api/warehouses":
                    self._create_warehouse(data)
                    return
                self._update_inventory(path, data)
            except KeyError as error:
                self._send(404, {"error": str(error.args[0])})
            except ValueError as error:
                self._send(400, {"error": str(error) or "Virheellinen JSON."})

        def _create_warehouse(self, data):
            """Create a warehouse from an API request body."""
            warehouse = manager.create_warehouse(
                data.get("name"), data.get("capacity")
            )
            self._send(201, warehouse)

        def _update_inventory(self, path, data):
            """Apply an inventory operation from an API request."""
            parts = path.strip("/").split("/")
            if len(parts) != 4 or parts[:2] != ["api", "warehouses"]:
                self._send(404, {"error": "Sivua ei löytynyt."})
                return
            if parts[3] not in ("add", "remove"):
                self._send(404, {"error": "Toimintoa ei löytynyt."})
                return
            warehouse = manager.change_inventory(
                parts[2], data.get("amount"), parts[3] == "add"
            )
            self._send(200, warehouse)

        def _read_json(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as error:
                raise ValueError("Virheellinen pyynnön koko.") from error
            if length <= 0 or length > 10_000:
                raise ValueError("Pyynnön koko on virheellinen.")
            try:
                data = json.loads(self.rfile.read(length))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("Virheellinen JSON.") from error
            if not isinstance(data, dict):
                raise ValueError("Pyynnön sisällön pitää olla JSON-olio.")
            return data

        def _send(self, status, body, content_type="application/json; charset=utf-8"):
            if content_type.startswith("application/json"):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            else:
                body = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *_args):
            return

    return WarehouseHandler


def run(host="127.0.0.1", port=8000):
    """Start the web app. Warehouse data is kept in memory while it runs."""
    server = ThreadingHTTPServer((host, port), create_handler(WarehouseManager()))
    print(f"Varastosovellus käynnissä: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSovellus suljetaan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
