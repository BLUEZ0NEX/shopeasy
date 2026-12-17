"""
ShopEasy: a tiny sample online shop for the AWS Project 1 (3-tier web app).

What it does:
  - Home page lists products (images come from S3/CloudFront if IMAGE_BASE_URL is set)
  - Customers place an order with a simple form
  - Orders are saved in PostgreSQL (Amazon RDS)
  - Every page shows WHICH server answered and in WHICH Availability Zone,
    so you can see the load balancer sharing traffic between servers
  - /health is the health check URL for the load balancer

Settings come from environment variables (set by the user data script):
  DB_HOST, DB_NAME, DB_USER, DB_PASSWORD, DB_PORT   (PostgreSQL on RDS)
  IMAGE_BASE_URL                                    (optional, e.g. https://dxxxx.cloudfront.net/images)
If DB_HOST is empty the app uses a local SQLite file, which is only for testing on your laptop.
"""
import os
import socket
import sqlite3
import urllib.request
from datetime import datetime, timezone

from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "")
IMAGE_BASE_URL = os.environ.get("IMAGE_BASE_URL", "").rstrip("/")

PRODUCTS = [
    {"id": 1, "name": "Cotton Kurta", "price": 899, "image": "kurta.jpg", "color": "#F4A261"},
    {"id": 2, "name": "Denim Jacket", "price": 1999, "image": "jacket.jpg", "color": "#457B9D"},
    {"id": 3, "name": "Running Shoes", "price": 2499, "image": "shoes.jpg", "color": "#2A9D8F"},
    {"id": 4, "name": "Silk Saree", "price": 3499, "image": "saree.jpg", "color": "#E76F51"},
    {"id": 5, "name": "Leather Wallet", "price": 599, "image": "wallet.jpg", "color": "#8D6E63"},
    {"id": 6, "name": "Festive Sherwani", "price": 5999, "image": "sherwani.jpg", "color": "#9C6ADE"},
]
PRODUCT_BY_ID = {p["id"]: p for p in PRODUCTS}


# ---------------------------------------------------------------- database
def get_conn():
    """PostgreSQL on RDS in AWS, SQLite on a laptop."""
    if DB_HOST:
        import psycopg2
        return psycopg2.connect(
            host=DB_HOST,
            dbname=os.environ.get("DB_NAME", "shopeasy"),
            user=os.environ.get("DB_USER", "postgres"),
            password=os.environ.get("DB_PASSWORD", ""),
            port=int(os.environ.get("DB_PORT", "5432")),
            connect_timeout=5,
        )
    return sqlite3.connect(os.environ.get("SQLITE_PATH", "shopeasy-local.db"))


PH = "%s" if DB_HOST else "?"  # SQL placeholder differs between PostgreSQL and SQLite


def init_db():
    id_col = "SERIAL PRIMARY KEY" if DB_HOST else "INTEGER PRIMARY KEY AUTOINCREMENT"
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS orders (
            id {id_col},
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            city TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            total_rupees INTEGER NOT NULL,
            served_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
    conn.commit()
    conn.close()


# ---------------------------------------------------------------- server info (EC2 metadata, IMDSv2)
_server_info = None


def server_info():
    """Instance ID and Availability Zone from the EC2 metadata service; hostname when not on EC2."""
    global _server_info
    if _server_info:
        return _server_info
    try:
        req = urllib.request.Request("http://169.254.169.254/latest/api/token", method="PUT",
                                     headers={"X-aws-ec2-metadata-token-ttl-seconds": "300"})
        token = urllib.request.urlopen(req, timeout=1).read().decode()
        h = {"X-aws-ec2-metadata-token": token}

        def md(path):
            r = urllib.request.Request(f"http://169.254.169.254/latest/meta-data/{path}", headers=h)
            return urllib.request.urlopen(r, timeout=1).read().decode()

        _server_info = {"server": md("instance-id"), "zone": md("placement/availability-zone")}
    except Exception:
        _server_info = {"server": socket.gethostname(), "zone": "local (not on AWS)"}
    return _server_info


# ---------------------------------------------------------------- pages
BASE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ShopEasy</title><style>
body{font-family:system-ui,Arial,sans-serif;margin:0;background:#f6f7f9;color:#232F3E}
header{background:#232F3E;color:#fff;padding:14px 24px;display:flex;justify-content:space-between;align-items:center}
header a{color:#FF9900;text-decoration:none;font-weight:700;font-size:22px}
.badge{background:#ED7100;color:#fff;border-radius:6px;padding:6px 10px;font-size:13px}
main{max-width:980px;margin:24px auto;padding:0 16px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}
.card{background:#fff;border-radius:12px;box-shadow:0 1px 4px rgba(0,0,0,.08);overflow:hidden}
.card .img{height:150px;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:20px}
.card .img img{width:100%;height:150px;object-fit:cover}
.card .body{padding:12px 14px}
.price{color:#B12704;font-weight:700;font-size:18px}
.btn{display:inline-block;background:#FF9900;color:#232F3E;border:0;border-radius:8px;padding:9px 14px;font-weight:700;text-decoration:none;cursor:pointer}
form label{display:block;margin:10px 0 4px;font-weight:600}
form input,form select{width:100%;padding:9px;border:1px solid #ccc;border-radius:8px;box-sizing:border-box}
table{width:100%;border-collapse:collapse;background:#fff}th,td{padding:8px;border-bottom:1px solid #eee;text-align:left;font-size:14px}
footer{text-align:center;color:#666;font-size:13px;padding:20px}
</style></head><body>
<header><a href="/">ShopEasy</a><span class="badge">Served by {{ info.server }} in {{ info.zone }}</span></header>
<main>{{ body|safe }}</main>
<footer><a href="/orders">Recent orders</a> &middot; Sample app for an AWS high-availability project</footer>
</body></html>"""


def page(body_tpl, **ctx):
    body = render_template_string(body_tpl, **ctx)
    return render_template_string(BASE, body=body, info=server_info())


@app.route("/")
def home():
    return page("""<h2>Diwali Sale</h2><div class="grid">
    {% for p in products %}<div class="card">
      <div class="img" style="background:{{ p.color }}">
        {% if image_base %}<img src="{{ image_base }}/{{ p.image }}" alt="{{ p.name }}">{% else %}{{ p.name }}{% endif %}
      </div>
      <div class="body"><b>{{ p.name }}</b><div class="price">&#8377;{{ "{:,}".format(p.price) }}</div>
      <p><a class="btn" href="/buy/{{ p.id }}">Buy now</a></p></div></div>{% endfor %}
    </div>""", products=PRODUCTS, image_base=IMAGE_BASE_URL)


@app.route("/buy/<int:pid>", methods=["GET", "POST"])
def buy(pid):
    p = PRODUCT_BY_ID.get(pid)
    if not p:
        return redirect(url_for("home"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:80]
        phone = request.form.get("phone", "").strip()[:20]
        city = request.form.get("city", "").strip()[:60]
        try:
            qty = max(1, min(10, int(request.form.get("qty", "1"))))
        except ValueError:
            qty = 1
        if not (name and phone and city):
            return page("<p>Please fill every field. <a href='/buy/{{pid}}'>Go back</a></p>", pid=pid), 400
        total = p["price"] * qty
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            f"INSERT INTO orders (customer_name, phone, city, product_id, product_name, quantity, total_rupees, served_by, created_at) "
            f"VALUES ({','.join([PH] * 9)})",
            (name, phone, city, p["id"], p["name"], qty, total, server_info()["server"],
             datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")))
        conn.commit()
        conn.close()
        return page("""<h2>Order placed!</h2><p>Thank you {{ name }}. {{ qty }} x {{ p.name }},
        total <b>&#8377;{{ "{:,}".format(total) }}</b>.</p><p><a class="btn" href="/">Continue shopping</a></p>""",
                    name=name, qty=qty, p=p, total=total)
    return page("""<h2>Buy {{ p.name }}</h2><p class="price">&#8377;{{ "{:,}".format(p.price) }} each</p>
    <form method="post" style="max-width:420px">
      <label>Your name</label><input name="name" required>
      <label>Phone</label><input name="phone" required>
      <label>City</label><input name="city" required>
      <label>Quantity</label><select name="qty">{% for i in range(1, 6) %}<option>{{ i }}</option>{% endfor %}</select>
      <p><button class="btn" type="submit">Place order</button></p></form>""", p=p)


@app.route("/orders")
def orders():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, customer_name, city, product_name, quantity, total_rupees, served_by, created_at "
                "FROM orders ORDER BY id DESC LIMIT 20")
    rows = cur.fetchall()
    conn.close()
    return page("""<h2>Last 20 orders</h2><p>The "Server" column shows which EC2 server saved each order.
    Different servers, one shared database: that is the 3-tier design working.</p>
    <table><tr><th>#</th><th>Name</th><th>City</th><th>Product</th><th>Qty</th><th>Total</th><th>Server</th><th>Time</th></tr>
    {% for r in rows %}<tr>{% for c in r %}<td>{{ c }}</td>{% endfor %}</tr>{% endfor %}</table>""", rows=rows)


@app.route("/health")
def health():
    """Load balancer health check: healthy only if the database answers."""
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        conn.close()
        return {"status": "ok", **server_info()}, 200
    except Exception as e:  # noqa: BLE001
        return {"status": "database unreachable", "error": str(e)[:200]}, 503


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
