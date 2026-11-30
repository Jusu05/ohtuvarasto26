"""A small standard-library web application for managing warehouses."""

# pylint: disable=line-too-long

from functools import partial
from http.server import ThreadingHTTPServer

from warehouse_handler import WarehouseHandler
from warehouse_manager import WarehouseManager


def create_handler(manager):
    """Create a request-handler factory connected to a warehouse manager."""
    return partial(WarehouseHandler, manager=manager, page=HTML_PAGE)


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
