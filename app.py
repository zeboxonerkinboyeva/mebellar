from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os, re
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deploying")
DB_PATH = os.path.join(os.path.dirname(__file__), "mebellar.db")
ADMIN_LOGIN = os.environ.get("ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin123!")

PRODUCTS = [
    {"id": 1, "name": "Zamonaviy yumshoq mebel", "category": "Mebel", "price": 6800000, "image": "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=900&q=85", "desc": "Qulay, zamonaviy va oilaviy dam olish uchun."},
    {"id": 2, "name": "Minimalist kravat", "category": "Kravat", "price": 4200000, "image": "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=900&q=85", "desc": "Yotoqxonangiz uchun nafis dizayn."},
    {"id": 3, "name": "Stol va 4 ta stul", "category": "Stol-stul", "price": 3500000, "image": "https://images.unsplash.com/photo-1617806118233-18e1de247200?auto=format&fit=crop&w=900&q=85", "desc": "Mustahkam, kundalik foydalanish uchun."},
    {"id": 4, "name": "Zamonaviy gilam", "category": "Gilam", "price": 950000, "image": "https://images.unsplash.com/photo-1600166898405-da9535204843?auto=format&fit=crop&w=900&q=85", "desc": "Xonangizga iliqlik va uslub qo‘shadi."},
    {"id": 5, "name": "TV uchun tumba", "category": "Mebel", "price": 1750000, "image": "https://images.unsplash.com/photo-1598300053653-4b6b5f7c8c7c?auto=format&fit=crop&w=900&q=85", "desc": "Sodda ko‘rinish, keng saqlash joyi."},
    {"id": 6, "name": "Yog‘och yozuv stoli", "category": "Stol-stul", "price": 2100000, "image": "https://images.unsplash.com/photo-1499933374294-4584851497cc?auto=format&fit=crop&w=900&q=85", "desc": "Ish va o‘qish uchun qulay."},
]

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, customer_name TEXT NOT NULL,
            phone TEXT NOT NULL, address TEXT NOT NULL, items TEXT NOT NULL, total INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Yangi', admin_message TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Davom etish uchun tizimga kiring.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def common():
    return {"cart_count": sum(session.get("cart", {}).values()), "current_user": session.get("user_name")}

@app.route("/")
def index():
    category = request.args.get("category", "")
    products = [p for p in PRODUCTS if not category or p["category"] == category]
    return render_template("index.html", products=products, categories=sorted(set(p["category"] for p in PRODUCTS)), selected=category)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        if not name or not phone or len(password) < 6:
            flash("Ism, telefon va kamida 6 belgili parol kiriting.", "error")
        else:
            try:
                with db() as con:
                    cur = con.execute("INSERT INTO users(name, phone, password_hash) VALUES(?,?,?)",
                                      (name, phone, generate_password_hash(password)))
                    session.update(user_id=cur.lastrowid, user_name=name, phone=phone)
                    session.setdefault("cart", {})
                return redirect(url_for("index"))
            except sqlite3.IntegrityError:
                flash("Bu telefon raqami ro‘yxatdan o‘tgan. Tizimga kiring.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        phone, password = request.form.get("phone", "").strip(), request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.update(user_id=user["id"], user_name=user["name"], phone=user["phone"])
            session.setdefault("cart", {})
            return redirect(url_for("index"))
        flash("Telefon yoki parol noto‘g‘ri.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/cart")
def cart():
    cart_data = session.get("cart", {})
    items = []
    total = 0
    for p in PRODUCTS:
        qty = int(cart_data.get(str(p["id"]), 0))
        if qty > 0:
            line = p["price"] * qty
            items.append({"product": p, "qty": qty, "line": line})
            total += line
    return render_template("cart.html", items=items, total=total)

@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
    if not any(p["id"] == product_id for p in PRODUCTS):
        return redirect(url_for("index"))
    cart_data = session.setdefault("cart", {})
    cart_data[str(product_id)] = int(cart_data.get(str(product_id), 0)) + 1
    session["cart"] = cart_data
    flash("Mahsulot savatchaga qo‘shildi.", "success")
    return redirect(request.referrer or url_for("index"))

@app.post("/cart/update")
def update_cart():
    cart_data = {}
    for p in PRODUCTS:
        try:
            qty = max(0, min(99, int(request.form.get(str(p["id"]), 0))))
        except ValueError:
            qty = 0
        if qty:
            cart_data[str(p["id"])] = qty
    session["cart"] = cart_data
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_data = session.get("cart", {})
    items = []
    total = 0
    for p in PRODUCTS:
        qty = int(cart_data.get(str(p["id"]), 0))
        if qty:
            items.append((p, qty))
            total += p["price"] * qty
    if not items:
        flash("Savatchangiz bo‘sh.", "warning")
        return redirect(url_for("cart"))
    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        address = request.form.get("address", "").strip()
        card = re.sub(r"\D", "", request.form.get("card_number", ""))
        if not customer_name or not address:
            flash("Yetkazib berish uchun ism va manzilni kiriting.", "error")
        elif len(card) != 16:
            flash("Demo to‘lov uchun karta raqami 16 ta raqamdan iborat bo‘lishi kerak.", "error")
        else:
            # Security: card details are validated for this demo and NEVER stored.
            item_text = "; ".join(f'{p["name"]} x{qty}' for p, qty in items)
            with db() as con:
                con.execute("""INSERT INTO orders(user_id, customer_name, phone, address, items, total)
                               VALUES(?,?,?,?,?,?)""",
                            (session["user_id"], customer_name, session.get("phone", ""), address, item_text, total))
            session["cart"] = {}
            flash("Buyurtmangiz qabul qilindi! Admin tasdiqlagach xabar ko‘rinadi.", "success")
            return redirect(url_for("my_orders"))
    return render_template("checkout.html", items=items, total=total)

@app.route("/my-orders")
@login_required
def my_orders():
    with db() as con:
        orders = con.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
    return render_template("my_orders.html", orders=orders)

@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        if request.form.get("login") == ADMIN_LOGIN and request.form.get("password") == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Admin login yoki parol noto‘g‘ri.", "error")
    return render_template("admin_login.html")

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    with db() as con:
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return render_template("admin_dashboard.html", orders=orders)

@app.post("/admin/order/<int:order_id>")
@admin_required
def update_order(order_id):
    status = request.form.get("status", "Yangi")
    message = request.form.get("message", "").strip()[:500]
    allowed = {"Yangi", "Tasdiqlandi", "Yetkazilmoqda", "Yakunlandi", "Bekor qilindi"}
    if status not in allowed:
        status = "Yangi"
    with db() as con:
        con.execute("UPDATE orders SET status=?, admin_message=? WHERE id=?", (status, message, order_id))
    flash(f"#{order_id} buyurtma yangilandi.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
