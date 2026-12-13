
import os
import sqlite3
from functools import wraps

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

# --------------------------------------------------
# FLASK CONFIGURATION
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "taste_trail.db")

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "taste-trail-development-secret-key"
)

ADMIN_EMAIL = os.environ.get(
    "ADMIN_EMAIL",
    "admin@tastetrail.com"
)

ADMIN_PASSWORD = os.environ.get(
    "ADMIN_PASSWORD",
    "ChangeMe123!"
)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# --------------------------------------------------
# CREATE ALL DATABASE TABLES
# --------------------------------------------------

def create_users_table():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            description TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL,
            dish_name TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL,
            dish_name TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT NOT NULL
        )
    """)

    # ADD SAMPLE RESTAURANTS IF THEY DO NOT EXIST

    restaurants = [
        (
            "Pizza Corner",
            "Italian",
            "Cheesy pizzas and delicious sides"
        ),
        (
            "Spice Street",
            "Indian",
            "Authentic Indian flavours"
        ),
        (
            "Sweet Treats",
            "Desserts",
            "Cakes, ice creams and desserts"
        )
    ]

    for restaurant in restaurants:

        conn.execute("""
            INSERT INTO restaurants
            (name, category, description)

            SELECT ?, ?, ?

            WHERE NOT EXISTS (
                SELECT 1
                FROM restaurants
                WHERE name = ?
            )
        """, (
            restaurant[0],
            restaurant[1],
            restaurant[2],
            restaurant[0]
        ))

    conn.commit()
    conn.close()


# IMPORTANT:
# RUN DATABASE INITIALIZATION WHEN RENDER IMPORTS APP

create_users_table()


# --------------------------------------------------
# USER LOGIN PROTECTION
# --------------------------------------------------

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# --------------------------------------------------
# ADMIN LOGIN PROTECTION
# --------------------------------------------------

def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))

        return function(*args, **kwargs)

    return wrapper


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

@app.route("/")
def home():

    return render_template("index.html")


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:

            flash(
                "Enter all details. Password must have at least 8 characters."
            )

            return render_template("register.html")

        conn = get_db()

        try:

            hashed_password = generate_password_hash(password)

            conn.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (name, email, hashed_password))

            conn.commit()
            conn.close()

            flash("Registration successful. Please log in.")

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            conn.close()
            flash("This email is already registered.")

    return render_template("register.html")


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


# --------------------------------------------------
# USER LOGOUT
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    flash("You have logged out.")

    return redirect(url_for("home"))


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if (
            email == ADMIN_EMAIL.lower()
            and password == ADMIN_PASSWORD
        ):

            session.clear()
            session["admin_logged_in"] = True

            return redirect(url_for("admin"))

        flash("Invalid administrator email or password.")

    return render_template("admin_login.html")


# --------------------------------------------------
# ADMIN LOGOUT
# --------------------------------------------------

@app.route("/admin/logout")
@admin_required
def admin_logout():

    session.clear()

    flash("Administrator logged out.")

    return redirect(url_for("home"))


# --------------------------------------------------
# RESTAURANTS WITH SEARCH AND RATINGS
# --------------------------------------------------

@app.route("/restaurants")
def restaurants():

    search = request.args.get("search", "").strip()

    conn = get_db()

    query = """
        SELECT
            restaurants.*,
            ROUND(AVG(reviews.rating), 1) AS average_rating,
            COUNT(reviews.rowid) AS review_count

        FROM restaurants

        LEFT JOIN reviews
        ON restaurants.id = reviews.restaurant_id
    """

    if search:

        query += """
            WHERE restaurants.name LIKE ?
            OR restaurants.category LIKE ?
        """

        places = conn.execute(
            query + """
                GROUP BY restaurants.id
                ORDER BY restaurants.name
            """,
            (f"%{search}%", f"%{search}%")
        ).fetchall()

    else:

        places = conn.execute(
            query + """
                GROUP BY restaurants.id
                ORDER BY restaurants.name
            """
        ).fetchall()

    conn.close()

    return render_template(
        "restaurants.html",
        restaurants=places,
        search=search
    )


# --------------------------------------------------
# RESTAURANT MENU
# --------------------------------------------------

@app.route("/menu/<int:restaurant_id>")
def menu(restaurant_id):

    conn = get_db()

    restaurant = conn.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    if restaurant is None:

        conn.close()
        return "Restaurant not found", 404

    dishes = conn.execute("""
        SELECT
            menu.*,
            ROUND(AVG(reviews.rating), 1) AS average_rating,
            COUNT(reviews.rowid) AS review_count

        FROM menu

        LEFT JOIN reviews
        ON menu.restaurant_id = reviews.restaurant_id
        AND menu.dish_name = reviews.dish_name

        WHERE menu.restaurant_id = ?

        GROUP BY menu.id
        ORDER BY menu.id
    """, (restaurant_id,)).fetchall()

    conn.close()

    return render_template(
        "menu.html",
        restaurant=restaurant,
        dishes=dishes
    )


# --------------------------------------------------
# SUBMIT REVIEW
# --------------------------------------------------

@app.route(
    "/review/<int:restaurant_id>/<int:dish_id>",
    methods=["GET", "POST"]
)
@login_required
def review(restaurant_id, dish_id):

    conn = get_db()

    restaurant = conn.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    dish = conn.execute(
        """
        SELECT * FROM menu
        WHERE id = ? AND restaurant_id = ?
        """,
        (dish_id, restaurant_id)
    ).fetchone()

    if restaurant is None or dish is None:

        conn.close()
        return "Dish not found", 404

    if request.method == "POST":

        rating = request.form.get("rating", type=int)
        comment = request.form.get("comment", "").strip()

        if (
            rating is None
            or not 1 <= rating <= 5
            or not comment
        ):

            flash("Please enter a valid rating and comment.")

        else:

            conn.execute("""
                INSERT INTO reviews
                (restaurant_id, dish_name, rating, comment)
                VALUES (?, ?, ?, ?)
            """, (
                restaurant_id,
                dish["dish_name"],
                rating,
                comment
            ))

            conn.commit()
            conn.close()

            return redirect(url_for(
                "show_reviews",
                restaurant_id=restaurant_id,
                dish_id=dish_id
            ))

    conn.close()

    return render_template(
        "review.html",
        restaurant=restaurant,
        dish=dish
    )


# --------------------------------------------------
# DISPLAY REVIEWS
# --------------------------------------------------

@app.route("/reviews/<int:restaurant_id>/<int:dish_id>")
def show_reviews(restaurant_id, dish_id):

    conn = get_db()

    restaurant = conn.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    dish = conn.execute(
        """
        SELECT * FROM menu
        WHERE id = ? AND restaurant_id = ?
        """,
        (dish_id, restaurant_id)
    ).fetchone()

    if restaurant is None or dish is None:

        conn.close()
        return "Dish not found", 404

    reviews = conn.execute("""
        SELECT * FROM reviews
        WHERE restaurant_id = ? AND dish_name = ?
        ORDER BY rowid DESC
    """, (
        restaurant_id,
        dish["dish_name"]
    )).fetchall()

    average_rating = conn.execute("""
        SELECT ROUND(AVG(rating), 1)
        FROM reviews
        WHERE restaurant_id = ? AND dish_name = ?
    """, (
        restaurant_id,
        dish["dish_name"]
    )).fetchone()[0]

    conn.close()

    return render_template(
        "reviews.html",
        restaurant=restaurant,
        dish=dish,
        reviews=reviews,
        average_rating=average_rating
    )


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.route("/admin")
@admin_required
def admin():

    return render_template("admin.html")


# --------------------------------------------------
# MANAGE RESTAURANTS
# --------------------------------------------------

@app.route("/admin/restaurants", methods=["GET", "POST"])
@admin_required
def admin_restaurants():

    conn = get_db()

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()

        if name and category and description:

            conn.execute("""
                INSERT INTO restaurants
                (name, category, description)
                VALUES (?, ?, ?)
            """, (name, category, description))

            conn.commit()
            conn.close()

            return redirect(url_for("admin_restaurants"))

        flash("Please fill in all restaurant details.")

    places = conn.execute(
        "SELECT * FROM restaurants ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "admin_restaurants.html",
        restaurants=places
    )


# --------------------------------------------------
# DELETE RESTAURANT
# --------------------------------------------------

@app.route(
    "/admin/delete-restaurant/<int:restaurant_id>",
    methods=["POST"]
)
@admin_required
def delete_restaurant(restaurant_id):

    conn = get_db()

    conn.execute(
        "DELETE FROM reviews WHERE restaurant_id = ?",
        (restaurant_id,)
    )

    conn.execute(
        "DELETE FROM menu WHERE restaurant_id = ?",
        (restaurant_id,)
    )

    conn.execute(
        "DELETE FROM restaurants WHERE id = ?",
        (restaurant_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin_restaurants"))


# --------------------------------------------------
# MANAGE MENU
# --------------------------------------------------

@app.route("/admin/menu", methods=["GET", "POST"])
@admin_required
def admin_menu():

    conn = get_db()

    if request.method == "POST":

        restaurant_id = request.form.get(
            "restaurant_id",
            type=int
        )

        dish_name = request.form.get(
            "dish_name",
            ""
        ).strip()

        price = request.form.get("price", type=float)

        category = request.form.get(
            "category",
            ""
        ).strip()

        restaurant = conn.execute(
            "SELECT id FROM restaurants WHERE id = ?",
            (restaurant_id,)
        ).fetchone()

        if (
            restaurant
            and dish_name
            and price is not None
            and price >= 0
            and category
        ):

            conn.execute("""
                INSERT INTO menu
                (restaurant_id, dish_name, price, category)
                VALUES (?, ?, ?, ?)
            """, (
                restaurant_id,
                dish_name,
                price,
                category
            ))

            conn.commit()
            conn.close()

            return redirect(url_for("admin_menu"))

        flash("Please enter valid food details.")

    restaurants_list = conn.execute(
        "SELECT * FROM restaurants ORDER BY name"
    ).fetchall()

    dishes = conn.execute("""
        SELECT
            menu.*,
            restaurants.name AS restaurant_name

        FROM menu

        JOIN restaurants
        ON menu.restaurant_id = restaurants.id

        ORDER BY menu.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_menu.html",
        restaurants=restaurants_list,
        dishes=dishes
    )


# --------------------------------------------------
# DELETE MENU ITEM
# --------------------------------------------------

@app.route(
    "/admin/delete-menu/<int:dish_id>",
    methods=["POST"]
)
@admin_required
def delete_menu(dish_id):

    conn = get_db()

    dish = conn.execute(
        "SELECT * FROM menu WHERE id = ?",
        (dish_id,)
    ).fetchone()

    if dish:

        conn.execute("""
            DELETE FROM reviews
            WHERE restaurant_id = ? AND dish_name = ?
        """, (
            dish["restaurant_id"],
            dish["dish_name"]
        ))

        conn.execute(
            "DELETE FROM menu WHERE id = ?",
            (dish_id,)
        )

    conn.commit()
    conn.close()

    return redirect(url_for("admin_menu"))


# --------------------------------------------------
# ADMIN REVIEWS
# --------------------------------------------------

@app.route("/admin/reviews")
@admin_required
def admin_reviews():

    conn = get_db()

    reviews = conn.execute("""
        SELECT
            reviews.*,
            restaurants.name AS restaurant_name

        FROM reviews

        JOIN restaurants
        ON reviews.restaurant_id = restaurants.id

        ORDER BY reviews.rowid DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_reviews.html",
        reviews=reviews
    )


# --------------------------------------------------
# START WEBSITE
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
