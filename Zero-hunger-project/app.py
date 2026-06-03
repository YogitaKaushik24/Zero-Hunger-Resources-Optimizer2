from flask import Flask, render_template, request, redirect, session, g
import sqlite3
import random
import string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "zero_hunger_secret"
DATABASE = "database.db"

# ---------------- DB CONNECTION ----------------
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# ---------------- DB INIT ----------------
def init_db():
    db = get_db()
    cur = db.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        name TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS donations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        food TEXT,
        quantity TEXT,
        location TEXT,
        time TEXT,
        quality TEXT,
        status TEXT,
        donor_id INTEGER
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS coupons(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT,
        value INTEGER,
        user_id INTEGER,
        donation_id INTEGER,
        status TEXT
    )
    """)

    db.commit()

# ---------------- ROUTES ----------------

@app.route("/")
def home():
    return render_template("home.html")

# -------- SIGNUP --------
@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])
        name = request.form["name"]

        db = get_db()
        try:
            db.execute("INSERT INTO users(username,password,name) VALUES(?,?,?)",
                       (username,password,name))
            db.commit()
        except:
            return render_template("signup.html", error="Username already exists")

        return redirect("/login")

    return render_template("signup.html")

# -------- LOGIN --------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=?",
                          (username,)).fetchone()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect("/donate")

        return render_template("login.html", error="Invalid Login")

    return render_template("login.html")

# -------- DONATE --------
@app.route("/donate", methods=["GET","POST"])
def donate():

    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        food = request.form["food"]
        quantity = request.form["quantity"]
        location = request.form["location"]
        time = request.form["time"]
        quality = request.form["quality"]

        db = get_db()
        cur = db.cursor()

        cur.execute("""
        INSERT INTO donations(food,quantity,location,time,quality,status,donor_id)
        VALUES(?,?,?,?,?,?,?)
        """,(food,quantity,location,time,quality,"Available",session["user_id"]))

        donation_id = cur.lastrowid

        # Coupon logic
        values = {"Best":100,"Good":50,"Average":25}
        coupon_value = values.get(quality,10)

        coupon_code = "ZH" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

        cur.execute("""
        INSERT INTO coupons(code,value,user_id,donation_id,status)
        VALUES(?,?,?,?,?)
        """,(coupon_code,coupon_value,session["user_id"],donation_id,"Active"))

        db.commit()

        return redirect("/success")

    return render_template("donate.html", name=session["name"])

# -------- SUCCESS --------
@app.route("/success")
def success():
    if "user_id" not in session:
        return redirect("/login")

    db = get_db()

    coupon = db.execute("""
        SELECT code, value FROM coupons 
        WHERE user_id=? 
        ORDER BY id DESC LIMIT 1
    """,(session["user_id"],)).fetchone()

    return render_template("success.html", name=session.get("name"), coupon=coupon)

# -------- COUPONS --------
@app.route("/coupons")
def coupons():
    if "user_id" not in session:
        return redirect("/login")

    db = get_db()

    user_coupons = db.execute("""
        SELECT * FROM coupons WHERE user_id=?
    """, (session["user_id"],)).fetchall()

    return render_template("coupons.html", coupons=user_coupons, name=session["name"])

# -------- NGO DASHBOARD --------
@app.route("/ngo")
def ngo():
    db = get_db()
    donations = db.execute("SELECT * FROM donations").fetchall()
    return render_template("ngos.html", donations=donations)

@app.route("/ngos")
def ngos():
    return redirect("/ngo")

# -------- CONFIRM --------
@app.route("/confirm/<int:id>")
def confirm(id):
    db = get_db()
    db.execute("UPDATE donations SET status='Confirmed' WHERE id=?",(id,))
    db.commit()
    return redirect("/ngo")

# -------- RECEIVE --------
@app.route("/receive/<int:id>")
def receive(id):
    db = get_db()
    db.execute("UPDATE donations SET status='Received' WHERE id=?",(id,))
    db.commit()
    return redirect("/ngo")

# -------- MAP --------
@app.route("/map/<location>")
def map(location):
    return redirect(f"https://www.google.com/maps/search/{location}")

# -------- LOGOUT --------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------- RUN ----------------
if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)