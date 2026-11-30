"""HTTP request handler for the warehouse web application."""

import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse


class WarehouseHandler(BaseHTTPRequestHandler):
    """Serve the app page and warehouse API requests."""

    def __init__(self, request, client_address, server, **handler_options):
        self.manager = handler_options["manager"]
        self.page = handler_options["page"]
        super().__init__(request, client_address, server)

    def do_GET(self):  # pylint: disable=invalid-name
        """Serve the page or list warehouses."""
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, self.page, "text/html; charset=utf-8")
        elif path == "/api/warehouses":
            self._send(200, self.manager.list_warehouses())
        else:
            self._send(404, {"error": "Sivua ei löytynyt."})

    def do_POST(self):  # pylint: disable=invalid-name
        """Create a warehouse or update its inventory."""
        path = urlparse(self.path).path
        try:
            self._handle_post(path, self._read_json())
        except KeyError as error:
            self._send(404, {"error": str(error.args[0])})
        except ValueError as error:
            self._send(400, {"error": str(error) or "Virheellinen JSON."})

    def _handle_post(self, path, data):
        if path == "/api/warehouses":
            self._create_warehouse(data)
            return
        self._update_inventory(path, data)

    def _create_warehouse(self, data):
        """Create a warehouse from an API request body."""
        warehouse = self.manager.create_warehouse(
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
        warehouse = self.manager.change_inventory(
            parts[2], data.get("amount"), parts[3] == "add"
        )
        self._send(200, warehouse)

    def _read_json(self):
        length = self._content_length()
        data = self._decode_json(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("Pyynnön sisällön pitää olla JSON-olio.")
        return data

    def _content_length(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Virheellinen pyynnön koko.") from error
        if length <= 0 or length > 10_000:
            raise ValueError("Pyynnön koko on virheellinen.")
        return length

    @staticmethod
    def _decode_json(body):
        try:
            return json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Virheellinen JSON.") from error

    def _send(
        self, status, body,
        content_type="application/json; charset=utf-8"
    ):
        body = self._encode_body(body, content_type)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def _encode_body(body, content_type):
        """Encode a response body according to its content type."""
        if content_type.startswith("application/json"):
            return json.dumps(body, ensure_ascii=False).encode("utf-8")
        return body.encode("utf-8")

    def log_message(self, format, *args):  # pylint: disable=redefined-builtin
        """Suppress default request logging."""
        return
