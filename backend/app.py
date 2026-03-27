"""
VulnShop API — intentionally vulnerable lab application (educational use only).
"""
from __future__ import annotations

import logging
import os
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import wraps
from typing import Any

import jwt
import psycopg2
import psycopg2.errors
import psycopg2.extras
from flask import Flask, g, jsonify, request
from flask.json.provider import DefaultJSONProvider
from werkzeug.security import check_password_hash, generate_password_hash

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vulnshop")

app = Flask(__name__)


class _LabJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        return super().default(o)


app.json = _LabJSONProvider(app)

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://shop:shop_dev_pw@localhost:5432/vulnshop")
JWT_SECRET = os.environ.get("JWT_SECRET", "dev_hs256_not_for_production")
JWT_ALG = "HS256"
COOKIE_NAME = "auth_token"


def get_conn():
    if not hasattr(g, "_db_conn"):
        g._db_conn = psycopg2.connect(DATABASE_URL)
    return g._db_conn


@app.teardown_appcontext
def close_db(_exc):
    conn = getattr(g, "_db_conn", None)
    if conn is not None:
        conn.close()


def seed_if_empty():
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] > 0:
                return
            logger.info("Seeding database (first boot)")
            # NOTE: integer IDs are intentionally predictable for this lab.
            users = [
                (
                    "sarah.mitchell@example.com",
                    generate_password_hash("K7mQ!v2nLp"),
                    "Sarah Mitchell",
                    "customer",
                    "gold",
                    "VIP — expedite refunds",
                ),
                (
                    "marcus.jensen@example.com",
                    generate_password_hash("Tr4!k9wZxQ"),
                    "Marcus Jensen",
                    "customer",
                    "standard",
                    None,
                ),
                (
                    "ops.dlee@internal.local",
                    generate_password_hash("Rw9#bNx4tM"),
                    "Dana Lee",
                    "admin",
                    "standard",
                    "Ops lead — full catalog access",
                ),
                (
                    "eli.park@example.com",
                    generate_password_hash("Eli#7Park$"),
                    "Eli Park",
                    "customer",
                    "silver",
                    "Wants notifications for restocks.",
                ),
                (
                    "nora.ghadi@example.com",
                    generate_password_hash("Nora!Green9"),
                    "Nora Ghadi",
                    "customer",
                    "standard",
                    None,
                ),
                (
                    "omar.rahman@example.com",
                    generate_password_hash("Omar@R4hman1"),
                    "Omar Rahman",
                    "customer",
                    "gold",
                    "Occasional coupon hunter.",
                ),
                (
                    "maya.santos@example.com",
                    generate_password_hash("Maya$9Santos"),
                    "Maya Santos",
                    "customer",
                    "standard",
                    None,
                ),
                (
                    "liam.khan@example.com",
                    generate_password_hash("Liam%Khan2"),
                    "Liam Khan",
                    "customer",
                    "silver",
                    "Prefers email receipts.",
                ),
                (
                    "zara.ali@example.com",
                    generate_password_hash("Zara^Ali8"),
                    "Zara Ali",
                    "customer",
                    "standard",
                    None,
                ),
                (
                    "rita.brown@example.com",
                    generate_password_hash("Rita*Brown7"),
                    "Rita Brown",
                    "customer",
                    "bronze",
                    "New to the store; exploring categories.",
                ),
                (
                    "theo.clark@example.com",
                    generate_password_hash("Theo#Clark3"),
                    "Theo Clark",
                    "customer",
                    "standard",
                    None,
                ),
                (
                    "june.cho@example.com",
                    generate_password_hash("June@Cho6"),
                    "June Cho",
                    "customer",
                    "platinum",
                    "Has frequent support tickets (lab realism).",
                ),
            ]
            for row in users:
                cur.execute(
                    """INSERT INTO users (email, password_hash, display_name, role, loyalty_tier, internal_notes)
                       VALUES (%s,%s,%s,%s,%s,%s)""",
                    row,
                )
            products = [
                # Keep first 5 SKUs stable (product_id = 1..5).
                (
                    "SKU-1001",
                    "Aurora Noise-Canceling Headphones",
                    "Over-ear ANC, 30h battery. Great for travel.",
                    189.99,
                    45,
                    "electronics",
                    "/img/headphones.svg",
                ),
                (
                    "SKU-1002",
                    "Ceramic Pour-Over Kettle",
                    "1.2L gooseneck kettle for precise pours.",
                    64.50,
                    120,
                    "home",
                    "/img/kettle.svg",
                ),
                (
                    "SKU-1003",
                    "TrailRunner Pro Shoes",
                    "Lightweight trail shoe with reinforced toe.",
                    142.00,
                    28,
                    "apparel",
                    "/img/shoes.svg",
                ),
                (
                    "SKU-1004",
                    "Mechanical Keyboard 75%",
                    "Hot-swap switches, PBT keycaps.",
                    129.00,
                    0,
                    "electronics",
                    "/img/keyboard.svg",
                ),
                (
                    "SKU-1005",
                    "Organic Coffee Beans 1kg",
                    "Single-origin medium roast.",
                    38.90,
                    200,
                    "grocery",
                    "/img/coffee.svg",
                ),
                (
                    "SKU-1006",
                    "DeskMat Pro XL",
                    "Soft cloth surface for smooth mouse glide.",
                    24.99,
                    300,
                    "home",
                    "/img/keyboard.svg",
                ),
                (
                    "SKU-1007",
                    "Wireless Mechanical Mouse",
                    "Low-latency clicks and adjustable DPI.",
                    29.90,
                    150,
                    "electronics",
                    "/img/keyboard.svg",
                ),
                (
                    "SKU-1008",
                    "Privacy Shutter Webcam",
                    "Auto light correction with physical privacy cover.",
                    89.00,
                    40,
                    "electronics",
                    "/img/keyboard.svg",
                ),
                (
                    "SKU-1009",
                    "Ceramic Milk Frother",
                    "Quick heat cycle for cappuccinos and lattes.",
                    19.50,
                    80,
                    "home",
                    "/img/kettle.svg",
                ),
                (
                    "SKU-1010",
                    "TrailCrew Lightweight Jacket",
                    "Breathable shell with packable storage pouch.",
                    59.00,
                    70,
                    "apparel",
                    "/img/shoes.svg",
                ),
                (
                    "SKU-1011",
                    "Breathable Running Socks (6-pack)",
                    "Cushioned toe with sweat-wicking weave.",
                    18.00,
                    200,
                    "apparel",
                    "/img/shoes.svg",
                ),
                (
                    "SKU-1012",
                    "Espresso Coffee Beans 500g",
                    "Dark roast blend for crema and depth.",
                    14.75,
                    220,
                    "grocery",
                    "/img/coffee.svg",
                ),
                (
                    "SKU-1013",
                    "Cold Brew Concentrate 1L",
                    "Smooth, concentrate-ready flavor with low acidity.",
                    26.20,
                    60,
                    "grocery",
                    "/img/coffee.svg",
                ),
                (
                    "SKU-1014",
                    "USB-C Charger 65W",
                    "Fast charging for laptops and phones.",
                    39.99,
                    180,
                    "electronics",
                    "/img/keyboard.svg",
                ),
                (
                    "SKU-1015",
                    "Smart Humidity Monitor",
                    "Room readings with weekly trend notifications.",
                    32.49,
                    55,
                    "home",
                    "/img/kettle.svg",
                ),
                (
                    "SKU-1016",
                    "Ergonomic Laptop Stand",
                    "Adjustable height for better posture.",
                    45.00,
                    95,
                    "home",
                    "/img/kettle.svg",
                ),
                (
                    "SKU-1017",
                    "Cotton Overshirt",
                    "Midweight layering piece with utility pockets.",
                    72.00,
                    22,
                    "apparel",
                    "/img/shoes.svg",
                ),
                (
                    "SKU-1018",
                    "True Wireless Earbuds",
                    "Touch controls and pocket-friendly charging case.",
                    119.00,
                    75,
                    "electronics",
                    "/img/headphones.svg",
                ),
                (
                    "SKU-1019",
                    "Hydration Bottle 750ml",
                    "Leak-resistant lid with insulated wall.",
                    21.99,
                    130,
                    "home",
                    "/img/kettle.svg",
                ),
                (
                    "SKU-1020",
                    "Organic Oat Granola",
                    "Toasty crunch with dried fruit pieces.",
                    12.35,
                    260,
                    "grocery",
                    "/img/coffee.svg",
                ),
                (
                    "SKU-1021",
                    "Roasted Almonds 500g",
                    "Dry-roasted with a lightly salted finish.",
                    15.90,
                    140,
                    "grocery",
                    "/img/coffee.svg",
                ),
                (
                    "SKU-1022",
                    "TrailRunner Replacement Insoles",
                    "Cushioned insoles for long days on the move.",
                    24.80,
                    0,
                    "apparel",
                    "/img/shoes.svg",
                ),
                (
                    "SKU-1023",
                    "Mechanical Switch Sampler Pack",
                    "Try multiple switch sounds and feels at home.",
                    18.60,
                    120,
                    "electronics",
                    "/img/keyboard.svg",
                ),
            ]
            for p in products:
                cur.execute(
                    """INSERT INTO products (sku, name, description, price, stock, category, image_url, active)
                       VALUES (%s,%s,%s,%s,%s,%s,%s, TRUE)""",
                    p,
                )
            cur.execute(
                """INSERT INTO coupons (code, discount_percent, max_redemptions, redeemed_count, active)
                   VALUES ('WELCOME10', 10, NULL, 0, TRUE),
                          ('STAFF-OVERRIDE', 50, 5, 0, TRUE),
                          ('SUMMER15', 15, 25, 0, TRUE),
                          ('VIP20', 20, 10, 0, TRUE),
                          ('TRY5', 5, NULL, 0, TRUE)"""
            )
            cur.execute(
                """INSERT INTO reviews (product_id, user_id, rating, body) VALUES
                   (1, 1, 5, 'Fantastic sound isolation on flights. Battery life matches the spec.'),
                   (1, 2, 4, 'Comfortable but a bit warm in summer.'),
                   (2, 2, 5, 'Perfect for morning routine — <b>great pour control</b>'),
                   (5, 1, 5, 'Bold flavor without being bitter. Will reorder.'),
                   (6, 4, 4, 'Nice thickness for long sessions at the desk.'),
                   (7, 5, 4, 'Clicks feel crisp. Battery lasts longer than expected.'),
                   (8, 6, 3, 'Works well, but autofocus takes a second.'),
                   (9, 7, 5, 'Froths quickly and tastes consistent.'),
                   (10, 8, 4, 'Lightweight jacket, great for cool mornings.'),
                   (11, 9, 4, 'Cushioning is good; no slipping after a long run.'),
                   (12, 10, 5, 'Deep espresso flavor with a pleasant finish.'),
                   (13, 11, 4, 'Smooth cold brew. I dilute 1:2 with water.'),
                   (14, 12, 5, 'Fast charger for travel. Feels solid.'),
                   (15, 4, 4, 'Helpful humidity readings; pairs easily.'),
                   (16, 5, 4, 'Improved posture during meetings.')"""
            )
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Seed failed (concurrent boot or DB error)")


def seed_demo_orders_if_empty():
    """Insert sample orders for lab practice (IDOR / order history). Skips if any order exists."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM orders")
            if cur.fetchone()[0] > 0:
                return
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] < 2:
                return
            cur.execute("SELECT COUNT(*) FROM products")
            if cur.fetchone()[0] < 1:
                return
            logger.info("Seeding demo orders (lab practice data)")
            # Filter by existing IDs so older databases (that only have the initial seed)
            # still get valid demo orders without foreign key errors.
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM users")
            max_user_id = int(cur.fetchone()[0] or 0)
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM products")
            max_product_id = int(cur.fetchone()[0] or 0)

            demo = [
                {"user_id": 1, "status": "paid", "shipping_address": "12 Maple Ave, Portland, OR 97201", "coupon_code": None, "lines": [(1, 1), (5, 1)]},
                {"user_id": 1, "status": "paid", "shipping_address": "12 Maple Ave, Portland, OR 97201", "coupon_code": "WELCOME10", "lines": [(2, 2)]},
                {"user_id": 2, "status": "shipped", "shipping_address": "88 River Rd, Austin, TX 78701", "coupon_code": None, "lines": [(3, 1)]},
                {"user_id": 2, "status": "paid", "shipping_address": "88 River Rd, Austin, TX 78701", "coupon_code": None, "lines": [(2, 1)]},
                {"user_id": 3, "status": "paid", "shipping_address": "Internal — fulfillment DO-004", "coupon_code": None, "lines": [(1, 1)]},
                {"user_id": 4, "status": "paid", "shipping_address": "5 Juniper St, Denver, CO 80202", "coupon_code": None, "lines": [(6, 1), (7, 1)]},
                {"user_id": 5, "status": "delivered", "shipping_address": "210 Market Loop, Seattle, WA 98101", "coupon_code": "WELCOME10", "lines": [(8, 1)]},
                {"user_id": 6, "status": "paid", "shipping_address": "44 Cedar Blvd, Chicago, IL 60601", "coupon_code": None, "lines": [(9, 2)]},
                {"user_id": 7, "status": "shipped", "shipping_address": "19 Lakeview Dr, Phoenix, AZ 85001", "coupon_code": None, "lines": [(10, 1), (11, 2)]},
                {"user_id": 8, "status": "paid", "shipping_address": "77 Orchard Way, Boston, MA 02108", "coupon_code": None, "lines": [(12, 1), (13, 1)]},
                {"user_id": 9, "status": "paid", "shipping_address": "3 Pine Ridge, Raleigh, NC 27601", "coupon_code": "STAFF-OVERRIDE", "lines": [(14, 1), (15, 1)]},
                {"user_id": 10, "status": "delivered", "shipping_address": "99 Summit Ct, Portland, ME 04101", "coupon_code": None, "lines": [(16, 1), (17, 1)]},
            ]

            coupon_increments: dict[str, int] = {}
            for block in demo:
                if block["user_id"] > max_user_id:
                    continue

                # Keep only lines that exist in this DB instance.
                lines = [(pid, qty) for (pid, qty) in block["lines"] if pid <= max_product_id]
                if not lines:
                    continue

                subtotal = 0.0
                resolved_lines: list[tuple[int, int, float]] = []
                for pid, qty in lines:
                    cur.execute("SELECT price FROM products WHERE id = %s", (pid,))
                    row = cur.fetchone()
                    if not row:
                        continue
                    unit = float(row[0])
                    qty_i = int(qty)
                    subtotal += unit * qty_i
                    resolved_lines.append((int(pid), qty_i, unit))

                discount_applied = 0.0
                coupon_code = block.get("coupon_code")
                if coupon_code:
                    cur.execute(
                        "SELECT discount_percent FROM coupons WHERE code = %s AND active = TRUE",
                        (coupon_code,),
                    )
                    c = cur.fetchone()
                    if c:
                        pct = float(c[0])
                        discount_applied = round(subtotal * (pct / 100.0), 2)

                total = max(0.0, subtotal - discount_applied)

                cur.execute(
                    """INSERT INTO orders (user_id, subtotal, discount_applied, total, status, shipping_address, coupon_code)
                       VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (
                        block["user_id"],
                        round(subtotal, 2),
                        round(discount_applied, 2),
                        round(total, 2),
                        block["status"],
                        block["shipping_address"],
                        coupon_code,
                    ),
                )
                oid = cur.fetchone()[0]
                for pid, qty_i, unit in resolved_lines:
                    cur.execute(
                        "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                        (oid, pid, qty_i, unit),
                    )

                if coupon_code and discount_applied > 0:
                    coupon_increments[coupon_code] = coupon_increments.get(coupon_code, 0) + 1

            for code, cnt in coupon_increments.items():
                cur.execute(
                    "UPDATE coupons SET redeemed_count = redeemed_count + %s WHERE code = %s",
                    (cnt, code),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Demo order seed failed")


@app.before_request
def _before():
    try:
        get_conn()
        if not app.config.get("_seed_checked"):
            seed_if_empty()
            app.config["_seed_checked"] = True
        if not app.config.get("_demo_orders_checked"):
            seed_demo_orders_if_empty()
            app.config["_demo_orders_checked"] = True
    except Exception as e:
        logger.exception("DB init failed: %s", e)


def _token_from_request() -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get(COOKIE_NAME)


def decode_token(raw: str | None) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        return jwt.decode(raw, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        return None


def issue_token(user_id: int, email: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + timedelta(days=14),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        claims = decode_token(_token_from_request())
        if not claims:
            return jsonify({"error": "unauthorized"}), 401
        g.claims = claims
        g.user_id = int(claims["sub"])
        return fn(*args, **kwargs)

    return wrapper


def require_admin_db(fn):
    """Admin gate reads role from DB (post-escalation works without new token)."""

    @wraps(fn)
    @require_auth
    def wrapper(*args, **kwargs):
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT role FROM users WHERE id = %s", (g.user_id,))
            row = cur.fetchone()
        if not row or row[0] != "admin":
            return jsonify({"error": "forbidden"}), 403
        return fn(*args, **kwargs)

    return wrapper


def user_row_to_public(row: dict, full: bool = False) -> dict:
    base = {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "loyalty_tier": row.get("loyalty_tier"),
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
    }
    if full:
        base["role"] = row.get("role")
        base["internal_notes"] = row.get("internal_notes")
        base["password_hash_prefix"] = (row.get("password_hash") or "")[:16]
    return base


def _review_sanitize(body: str | None) -> str:
    if not body:
        return ""
    t = body
    t = re.sub(r"(?i)<script[\s\S]*?>[\s\S]*?</script>", "", t)
    t = re.sub(r"(?i)<script[\s\S]*?>", "", t)
    return t[:8000]


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    display_name = (data.get("display_name") or "").strip() or email.split("@")[0]
    if not email or not password:
        return jsonify({"error": "email and password required"}), 400
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO users (email, password_hash, display_name, role)
                   VALUES (%s,%s,%s,'customer')""",
                (email, generate_password_hash(password), display_name),
            )
        conn.commit()
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return jsonify({"error": "email already registered"}), 409
    logger.info("User registered email=%s", email)
    return jsonify({"ok": True})


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT id, email, password_hash, display_name, role FROM users WHERE email = %s",
            (email,),
        )
        row = cur.fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        logger.info("Login failed for email=%s", email)
        return jsonify({"error": "invalid credentials"}), 401
    token = issue_token(row["id"], row["email"], row["role"])
    resp = jsonify(
        {
            "token": token,
            "user": {
                "id": row["id"],
                "email": row["email"],
                "display_name": row["display_name"],
                "role": row["role"],
            },
        }
    )
    resp.set_cookie(
        COOKIE_NAME,
        token,
        max_age=14 * 24 * 3600,
        httponly=False,
        samesite="Lax",
        path="/",
    )
    return resp


@app.route("/api/logout", methods=["POST"])
def logout():
    resp = jsonify({"ok": True})
    resp.delete_cookie(COOKIE_NAME, path="/")
    return resp


@app.route("/api/users/me", methods=["GET"])
@require_auth
def me():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM users WHERE id = %s", (g.user_id,))
        row = cur.fetchone()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"user": user_row_to_public(row, full=True)})


@app.route("/api/users/<int:uid>", methods=["GET"])
@require_auth
def user_profile(uid: int):
    """Horizontal enumeration: any authenticated client may load arbitrary profiles."""
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM users WHERE id = %s", (uid,))
        row = cur.fetchone()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"user": user_row_to_public(row, full=True)})


@app.route("/api/users/me", methods=["PATCH"])
@require_auth
def patch_me():
    data = request.get_json(silent=True) or {}
    conn = get_conn()
    allowed_ui = {"display_name", "email", "loyalty_tier"}
    updates = []
    vals = []
    for k, v in data.items():
        if k in allowed_ui and isinstance(v, str):
            updates.append(f"{k} = %s")
            vals.append(v.strip())
        elif k == "role":
            updates.append("role = %s")
            vals.append(v)
        elif k == "internal_notes":
            updates.append("internal_notes = %s")
            vals.append(v)
    if not updates:
        return jsonify({"error": "no valid fields"}), 400
    vals.append(g.user_id)
    sql = "UPDATE users SET " + ", ".join(updates) + " WHERE id = %s"
    with conn.cursor() as cur:
        cur.execute(sql, vals)
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/products", methods=["GET"])
def list_products():
    category = request.args.get("category")
    allowed_columns = {"price", "name", "created_at"}
    sort_field = request.args.get("sort_field", "created_at")
    if sort_field not in allowed_columns:
        sort_field = "created_at"
    sort_dir = request.args.get("sort_dir", "DESC")
    if sort_dir.upper() not in ("ASC", "DESC"):
        sort_dir = "DESC"
    legacy_sort = request.args.get("sort_by")
    order_column = legacy_sort if legacy_sort else sort_field
    conn = get_conn()
    base = "SELECT id, sku, name, description, price, stock, category, image_url FROM products WHERE active = TRUE"
    params: list[Any] = []
    if category:
        base += " AND category = %s"
        params.append(category)
    base += f" ORDER BY {order_column} {sort_dir}"
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(base, params)
        rows = cur.fetchall()
    return jsonify({"products": [dict(r) for r in rows]})


@app.route("/api/products/search", methods=["GET"])
def search_products():
    q = request.args.get("q", "").strip()
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        if q.lower().startswith("sku:"):
            sku_fragment = q[4:].strip()
            sku_esc = sku_fragment.replace("'", "''")
            cur.execute(
                f"""SELECT id, sku, name, description, price, stock, category, image_url
                    FROM products WHERE active = TRUE AND sku = '{sku_esc}'"""
            )
        else:
            cur.execute(
                """SELECT id, sku, name, description, price, stock, category, image_url
                   FROM products WHERE active = TRUE
                   AND (name ILIKE %s OR description ILIKE %s)""",
                (f"%{q}%", f"%{q}%"),
            )
        rows = cur.fetchall()
    return jsonify({"products": [dict(r) for r in rows]})


@app.route("/api/products/<int:pid>", methods=["GET"])
def product_detail(pid: int):
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT id, sku, name, description, price, stock, category, image_url FROM products WHERE id = %s",
            (pid,),
        )
        row = cur.fetchone()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"product": dict(row)})


@app.route("/api/products/<int:pid>/reviews", methods=["GET"])
def list_reviews(pid: int):
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """SELECT r.id, r.rating, r.body, r.created_at, u.display_name AS author, u.id AS user_id
               FROM reviews r JOIN users u ON u.id = r.user_id
               WHERE r.product_id = %s ORDER BY r.created_at DESC""",
            (pid,),
        )
        rows = cur.fetchall()
    return jsonify({"reviews": [dict(r) for r in rows]})


@app.route("/api/products/<int:pid>/reviews", methods=["POST"])
@require_auth
def add_review(pid: int):
    data = request.get_json(silent=True) or {}
    rating = int(data.get("rating") or 0)
    body = _review_sanitize(data.get("body"))
    if rating < 1 or rating > 5:
        return jsonify({"error": "invalid rating"}), 400
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO reviews (product_id, user_id, rating, body) VALUES (%s,%s,%s,%s)""",
            (pid, g.user_id, rating, body),
        )
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/cart", methods=["GET"])
@require_auth
def get_cart():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """SELECT c.id, c.quantity, p.id AS product_id, p.name, p.price, p.stock
               FROM cart_items c JOIN products p ON p.id = c.product_id
               WHERE c.user_id = %s""",
            (g.user_id,),
        )
        rows = cur.fetchall()
    items = []
    subtotal = 0.0
    for r in rows:
        line = float(r["price"]) * int(r["quantity"])
        subtotal += line
        items.append({**dict(r), "line_total": line})
    return jsonify({"items": items, "subtotal": round(subtotal, 2)})


@app.route("/api/cart/items", methods=["POST"])
@require_auth
def add_cart_item():
    data = request.get_json(silent=True) or {}
    product_id = int(data.get("product_id") or 0)
    quantity = int(data.get("quantity") or 1)
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s,%s,%s)
               ON CONFLICT (user_id, product_id) DO UPDATE SET quantity = cart_items.quantity + EXCLUDED.quantity""",
            (g.user_id, product_id, quantity),
        )
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/cart/items/<int:item_id>", methods=["PATCH"])
@require_auth
def patch_cart_item(item_id: int):
    data = request.get_json(silent=True) or {}
    quantity = int(data.get("quantity", 0))
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE cart_items SET quantity = %s WHERE id = %s AND user_id = %s",
            (quantity, item_id, g.user_id),
        )
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/cart/items/<int:item_id>", methods=["DELETE"])
@require_auth
def delete_cart_item(item_id: int):
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM cart_items WHERE id = %s AND user_id = %s", (item_id, g.user_id))
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/cart/quick-add", methods=["GET"])
def quick_add():
    """Legacy tracking pixel style endpoint — mutates cart using cookie session."""
    claims = decode_token(_token_from_request())
    if not claims:
        return jsonify({"error": "unauthorized"}), 401
    uid = int(claims["sub"])
    product_id = int(request.args.get("product_id") or 0)
    qty = int(request.args.get("qty") or 1)
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s,%s,%s)
               ON CONFLICT (user_id, product_id) DO UPDATE SET quantity = cart_items.quantity + EXCLUDED.quantity""",
            (uid, product_id, qty),
        )
    conn.commit()
    return jsonify({"ok": True, "product_id": product_id})


def _lookup_coupon(conn, code: str | None) -> dict | None:
    if not code:
        return None
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM coupons WHERE code = %s AND active = TRUE", (code,))
        return cur.fetchone()


@app.route("/api/checkout/preview", methods=["POST"])
@require_auth
def checkout_preview():
    """Returns server-side pricing hint; checkout still trusts client-submitted lines."""
    data = request.get_json(silent=True) or {}
    lines = data.get("lines") or []
    conn = get_conn()
    subtotal = 0.0
    for line in lines:
        pid = int(line.get("product_id"))
        qty = int(line.get("quantity") or 0)
        with conn.cursor() as cur:
            cur.execute("SELECT price, stock FROM products WHERE id = %s", (pid,))
            row = cur.fetchone()
        if not row or qty < 0:
            continue
        price, stock = row
        if qty > stock:
            qty = stock
        subtotal += float(price) * qty
    return jsonify({"subtotal": round(subtotal, 2)})


@app.route("/api/checkout", methods=["POST"])
@require_auth
def checkout():
    data = request.get_json(silent=True) or {}
    lines = data.get("lines") or []
    coupon_code = data.get("coupon_code")
    shipping = (data.get("shipping_address") or "").strip()
    client_reported_subtotal = data.get("subtotal")
    discount_override = data.get("discount_percent")
    conn = get_conn()
    computed = 0.0
    order_lines = []
    for line in lines:
        pid = int(line.get("product_id"))
        qty = int(line.get("quantity") or 0)
        client_price = line.get("unit_price")
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT id, price, stock, name FROM products WHERE id = %s", (pid,))
            p = cur.fetchone()
        if not p:
            continue
        unit = float(client_price) if client_price is not None else float(p["price"])
        computed += unit * qty
        order_lines.append((pid, qty, unit, p))

    subtotal = float(client_reported_subtotal) if client_reported_subtotal is not None else computed

    coupon = _lookup_coupon(conn, coupon_code)
    discount = 0.0
    if coupon:
        pct = float(coupon["discount_percent"])
        if discount_override is not None:
            try:
                pct = float(discount_override)
            except (TypeError, ValueError):
                pass
        discount = round(subtotal * (pct / 100.0), 2)
        if coupon.get("max_redemptions") is not None and coupon["redeemed_count"] >= coupon["max_redemptions"]:
            discount = 0.0
    total = max(0.0, subtotal - discount)

    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO orders (user_id, subtotal, discount_applied, total, status, shipping_address, coupon_code)
               VALUES (%s,%s,%s,%s,'paid',%s,%s) RETURNING id""",
            (g.user_id, subtotal, discount, total, shipping, coupon_code),
        )
        oid = cur.fetchone()[0]
        for pid, qty, unit, _p in order_lines:
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                (oid, pid, qty, unit),
            )
            cur.execute(
                "UPDATE products SET stock = stock - %s WHERE id = %s AND stock >= %s",
                (qty, pid, qty),
            )
        if coupon and discount > 0:
            cur.execute("UPDATE coupons SET redeemed_count = redeemed_count + 1 WHERE code = %s", (coupon_code,))
        cur.execute("DELETE FROM cart_items WHERE user_id = %s", (g.user_id,))
    conn.commit()
    logger.info("Order placed id=%s user=%s total=%s", oid, g.user_id, total)
    return jsonify({"order_id": oid, "total": total})


@app.route("/api/orders", methods=["GET"])
@require_auth
def my_orders():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """SELECT id, subtotal, discount_applied, total, status, shipping_address, coupon_code, created_at
               FROM orders WHERE user_id = %s ORDER BY id DESC""",
            (g.user_id,),
        )
        rows = cur.fetchall()
    return jsonify({"orders": [dict(r) for r in rows]})


@app.route("/api/orders/<int:oid>", methods=["GET"])
@require_auth
def order_detail(oid: int):
    """Missing ownership check — any authenticated user may read any order."""
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """SELECT o.*, u.email AS customer_email, u.display_name AS customer_name
               FROM orders o JOIN users u ON u.id = o.user_id WHERE o.id = %s""",
            (oid,),
        )
        order = cur.fetchone()
        if not order:
            return jsonify({"error": "not found"}), 404
        cur.execute(
            """SELECT oi.*, p.name AS product_name FROM order_items oi
               JOIN products p ON p.id = oi.product_id WHERE oi.order_id = %s""",
            (oid,),
        )
        items = cur.fetchall()
    return jsonify({"order": dict(order), "items": [dict(i) for i in items]})


@app.route("/api/admin/products", methods=["GET"])
@require_admin_db
def admin_products():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM products ORDER BY id")
        rows = cur.fetchall()
    return jsonify({"products": [dict(r) for r in rows]})


@app.route("/api/admin/products", methods=["POST"])
@require_admin_db
def admin_create_product():
    data = request.get_json(silent=True) or {}
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO products (sku, name, description, price, stock, category, image_url, active)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                data.get("sku"),
                data.get("name"),
                data.get("description"),
                float(data.get("price") or 0),
                int(data.get("stock") or 0),
                data.get("category"),
                data.get("image_url"),
                bool(data.get("active", True)),
            ),
        )
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/products/<int:pid>", methods=["PATCH"])
@require_admin_db
def admin_patch_product(pid: int):
    data = request.get_json(silent=True) or {}
    fields = ["name", "description", "price", "stock", "category", "image_url", "active", "sku"]
    sets = []
    vals = []
    for f in fields:
        if f in data:
            sets.append(f"{f} = %s")
            vals.append(data[f])
    if not sets:
        return jsonify({"error": "nothing to update"}), 400
    vals.append(pid)
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("UPDATE products SET " + ", ".join(sets) + " WHERE id = %s", vals)
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/products/<int:pid>", methods=["DELETE"])
@require_admin_db
def admin_delete_product(pid: int):
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("UPDATE products SET active = FALSE WHERE id = %s", (pid,))
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/orders", methods=["GET"])
@require_admin_db
def admin_orders():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """SELECT o.*, u.email AS customer_email FROM orders o
               JOIN users u ON u.id = o.user_id ORDER BY o.id DESC LIMIT 200"""
        )
        rows = cur.fetchall()
    return jsonify({"orders": [dict(r) for r in rows]})


@app.route("/api/admin/users", methods=["GET"])
@require_admin_db
def admin_users():
    conn = get_conn()
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT id, email, display_name, role, loyalty_tier, created_at FROM users ORDER BY id")
        rows = cur.fetchall()
    return jsonify({"users": [dict(r) for r in rows]})


@app.route("/api/legacy/email-preferences", methods=["POST"])
def legacy_email_prefs():
    """Old mobile client: form POST, authenticates via cookie only (no CSRF token)."""
    claims = decode_token(_token_from_request())
    if not claims:
        return jsonify({"error": "unauthorized"}), 401
    uid = int(claims["sub"])
    marketing = request.form.get("marketing_opt_in", "0") == "1"
    conn = get_conn()
    note = "marketing_opt_in=%s updated via legacy client" % marketing
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE users SET internal_notes = COALESCE(internal_notes,'') || %s WHERE id = %s",
            ("\n" + note, uid),
        )
    conn.commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
