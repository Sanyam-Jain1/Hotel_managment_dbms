from functools import wraps
import os
import sqlite3

from flask import Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "hotel.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "simple-hotel-secret")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()

    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            phone TEXT,
            id_proof TEXT,
            password_hash TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS rooms (
            room_id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_number TEXT UNIQUE NOT NULL,
            room_type TEXT,
            price_per_night REAL NOT NULL,
            capacity INTEGER,
            status TEXT DEFAULT 'available'
        );

        CREATE TABLE IF NOT EXISTS bookings (
            booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            room_id INTEGER,
            check_in DATE NOT NULL,
            check_out DATE NOT NULL,
            booking_status TEXT DEFAULT 'confirmed',
            total_amount REAL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (room_id) REFERENCES rooms(room_id)
        );

        CREATE TABLE IF NOT EXISTS staff (
            staff_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            password_hash TEXT NOT NULL,
            salary REAL
        );
        """
    )

    staff_count = db.execute("SELECT COUNT(*) AS count FROM staff").fetchone()["count"]
    customer_count = db.execute("SELECT COUNT(*) AS count FROM customers").fetchone()["count"]
    room_count = db.execute("SELECT COUNT(*) AS count FROM rooms").fetchone()["count"]
    booking_count = db.execute("SELECT COUNT(*) AS count FROM bookings").fetchone()["count"]

    if staff_count == 0:
        sample_staff = [
            (
                "Admin Manager",
                "manager",
                "admin@hotel.com",
                "9999999999",
                generate_password_hash("admin123"),
                50000,
            ),
            (
                "Riya Sharma",
                "receptionist",
                "riya@hotel.com",
                "9876543210",
                generate_password_hash("staff123"),
                28000,
            ),
            (
                "Aman Verma",
                "housekeeping",
                "aman@hotel.com",
                "9876501234",
                generate_password_hash("staff123"),
                22000,
            ),
        ]
        db.executemany(
            """
            INSERT INTO staff (name, role, email, phone, password_hash, salary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            sample_staff,
        )

    if customer_count == 0:
        sample_customers = [
            (
                "Rahul Mehta",
                "rahul@example.com",
                "9123456780",
                "PAN1234",
                generate_password_hash("customer123"),
            ),
            (
                "Priya Nair",
                "priya@example.com",
                "9988776655",
                "AADHAR5566",
                generate_password_hash("customer123"),
            ),
            (
                "Arjun Singh",
                "arjun@example.com",
                "9012345678",
                "DL7788",
                generate_password_hash("customer123"),
            ),
        ]
        db.executemany(
            """
            INSERT INTO customers (name, email, phone, id_proof, password_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_customers,
        )

    if room_count == 0:
        sample_rooms = [
            ("101", "Standard", 2500, 2, "available"),
            ("102", "Deluxe", 4000, 3, "available"),
            ("103", "Standard", 2600, 2, "available"),
            ("104", "Deluxe", 4200, 3, "occupied"),
            ("105", "Executive", 6800, 4, "available"),
            ("201", "Executive", 6500, 4, "maintenance"),
            ("202", "Standard", 2400, 2, "available"),
        ]
        db.executemany(
            """
            INSERT INTO rooms (room_number, room_type, price_per_night, capacity, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_rooms,
        )

    if booking_count == 0 and customer_count == 0 and room_count == 0:
        db.executemany(
            """
            INSERT INTO bookings (customer_id, room_id, check_in, check_out, booking_status, total_amount)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (1, 4, "2026-04-14", "2026-04-17", "confirmed", 12600),
                (2, 2, "2026-04-20", "2026-04-22", "completed", 8000),
            ],
        )

    db.commit()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if session.get("user_type") not in roles:
                return jsonify({"error": "Unauthorized"}), 403
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


def calculate_total_amount(room_price, check_in, check_out):
    from datetime import datetime

    start = datetime.strptime(check_in, "%Y-%m-%d")
    end = datetime.strptime(check_out, "%Y-%m-%d")
    nights = (end - start).days
    if nights <= 0:
        return None, "Check-out must be after check-in."
    return nights * room_price, None


@app.route("/")
def home():
    rooms = get_db().execute(
        "SELECT * FROM rooms ORDER BY room_number LIMIT 6"
    ).fetchall()
    return render_template("index.html", rooms=rooms)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        id_proof = request.form.get("id_proof", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Name, email and password are required.")
            return redirect(url_for("register"))

        db = get_db()
        existing = db.execute(
            "SELECT customer_id FROM customers WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            flash("Email already registered.")
            return redirect(url_for("register"))

        db.execute(
            """
            INSERT INTO customers (name, email, phone, id_proof, password_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, email, phone, id_proof, generate_password_hash(password)),
        )
        db.commit()
        flash("Registration successful. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user_type = request.form.get("user_type", "customer")
        db = get_db()

        if user_type == "staff":
            user = db.execute("SELECT * FROM staff WHERE email = ?", (email,)).fetchone()
            id_field = "staff_id"
        else:
            user = db.execute(
                "SELECT * FROM customers WHERE email = ?", (email,)
            ).fetchone()
            id_field = "customer_id"

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user[id_field]
            session["user_name"] = user["name"]
            session["user_type"] = user_type
            flash("Login successful.")
            return redirect(url_for("dashboard"))

        flash("Invalid credentials.")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()

    if session.get("user_type") == "staff":
        customers = db.execute(
            "SELECT customer_id, name, email, phone, created_at FROM customers ORDER BY created_at DESC"
        ).fetchall()
        bookings = db.execute(
            """
            SELECT b.booking_id, c.name AS customer_name, r.room_number, b.check_in, b.check_out,
                   b.booking_status, b.total_amount
            FROM bookings b
            JOIN customers c ON b.customer_id = c.customer_id
            JOIN rooms r ON b.room_id = r.room_id
            ORDER BY b.booking_id DESC
            """
        ).fetchall()
        return render_template(
            "dashboard.html",
            customers=customers,
            bookings=bookings,
            is_staff=True,
        )

    bookings = db.execute(
        """
        SELECT b.booking_id, r.room_number, r.room_type, b.check_in, b.check_out,
               b.booking_status, b.total_amount
        FROM bookings b
        JOIN rooms r ON b.room_id = r.room_id
        WHERE b.customer_id = ?
        ORDER BY b.booking_id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("dashboard.html", bookings=bookings, is_staff=False)


@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    db = get_db()

    if request.method == "POST":
        if session.get("user_type") != "staff":
            return jsonify({"error": "Only staff can add rooms."}), 403

        payload = request.get_json(silent=True) or request.form
        room_number = payload.get("room_number", "").strip()
        room_type = payload.get("room_type", "").strip()
        price_per_night = payload.get("price_per_night")
        capacity = payload.get("capacity")
        status = payload.get("status", "available").strip() or "available"

        if not room_number or not price_per_night:
            return jsonify({"error": "room_number and price_per_night are required"}), 400

        try:
            db.execute(
                """
                INSERT INTO rooms (room_number, room_type, price_per_night, capacity, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (room_number, room_type, float(price_per_night), int(capacity or 1), status),
            )
            db.commit()
        except sqlite3.IntegrityError:
            return jsonify({"error": "Room number already exists"}), 400

        if request.is_json:
            return jsonify({"message": "Room added successfully"}), 201

        flash("Room added successfully.")
        return redirect(url_for("rooms"))

    only_available = request.args.get("available") == "true"
    query = "SELECT * FROM rooms"
    params = ()
    if only_available:
        query += " WHERE status = ?"
        params = ("available",)
    query += " ORDER BY room_number"
    room_rows = db.execute(query, params).fetchall()

    if "application/json" in request.headers.get("Accept", ""):
        return jsonify([dict(row) for row in room_rows])

    return render_template("rooms.html", rooms=room_rows)


@app.route("/customers", methods=["GET"])
@login_required
@role_required("staff")
def customers():
    rows = get_db().execute(
        "SELECT customer_id, name, email, phone, id_proof, created_at FROM customers ORDER BY customer_id DESC"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/bookings", methods=["GET", "POST"])
@login_required
def bookings():
    db = get_db()

    if request.method == "POST":
        if session.get("user_type") != "customer":
            return jsonify({"error": "Only customers can book rooms."}), 403

        payload = request.get_json(silent=True) or request.form
        room_id = payload.get("room_id")
        check_in = payload.get("check_in")
        check_out = payload.get("check_out")

        if not room_id or not check_in or not check_out:
            return jsonify({"error": "room_id, check_in and check_out are required"}), 400

        room = db.execute(
            "SELECT * FROM rooms WHERE room_id = ? AND status = 'available'",
            (room_id,),
        ).fetchone()
        if not room:
            return jsonify({"error": "Room is not available"}), 400

        total_amount, error = calculate_total_amount(
            room["price_per_night"], check_in, check_out
        )
        if error:
            return jsonify({"error": error}), 400

        cursor = db.execute(
            """
            INSERT INTO bookings (customer_id, room_id, check_in, check_out, total_amount)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session["user_id"], room_id, check_in, check_out, total_amount),
        )
        db.execute("UPDATE rooms SET status = 'occupied' WHERE room_id = ?", (room_id,))
        db.commit()

        if request.is_json:
            return jsonify(
                {
                    "message": "Booking confirmed",
                    "booking_id": cursor.lastrowid,
                    "total_amount": total_amount,
                }
            ), 201

        flash("Booking confirmed.")
        return redirect(url_for("dashboard"))

    if session.get("user_type") == "staff":
        rows = db.execute(
            """
            SELECT b.booking_id, c.name AS customer_name, r.room_number, b.check_in,
                   b.check_out, b.booking_status, b.total_amount
            FROM bookings b
            JOIN customers c ON b.customer_id = c.customer_id
            JOIN rooms r ON b.room_id = r.room_id
            ORDER BY b.booking_id DESC
            """
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT b.booking_id, r.room_number, b.check_in, b.check_out,
                   b.booking_status, b.total_amount
            FROM bookings b
            JOIN rooms r ON b.room_id = r.room_id
            WHERE b.customer_id = ?
            ORDER BY b.booking_id DESC
            """,
            (session["user_id"],),
        ).fetchall()

    return jsonify([dict(row) for row in rows])


@app.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    db = get_db()

    if session.get("user_type") == "staff":
        booking = db.execute(
            "SELECT booking_id, room_id FROM bookings WHERE booking_id = ?",
            (booking_id,),
        ).fetchone()
    else:
        booking = db.execute(
            """
            SELECT booking_id, room_id FROM bookings
            WHERE booking_id = ? AND customer_id = ?
            """,
            (booking_id, session["user_id"]),
        ).fetchone()

    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    db.execute(
        "UPDATE bookings SET booking_status = 'cancelled' WHERE booking_id = ?",
        (booking_id,),
    )
    db.execute("UPDATE rooms SET status = 'available' WHERE room_id = ?", (booking["room_id"],))
    db.commit()
    return jsonify({"message": "Booking cancelled"})


@app.route("/staff", methods=["GET"])
@login_required
@role_required("staff")
def staff_list():
    rows = get_db().execute(
        "SELECT staff_id, name, role, email, phone, salary FROM staff ORDER BY staff_id DESC"
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=True)
