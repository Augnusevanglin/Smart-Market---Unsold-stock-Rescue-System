from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
import os
from datetime import datetime

from recommendation import recommend_discount, calculate_price

app = Flask(__name__)
app.secret_key = "smart-market-development-key"

DATABASE = "smart_market.db"


# DATABASE CONNECTION

def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# CREATE DATABASE TABLES

def initialize_database():

    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS vendors (
            vendor_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            location TEXT
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS stock (
            stock_id INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor_id INTEGER NOT NULL,
            vegetable_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            original_price REAL NOT NULL,
            discounted_price REAL NOT NULL,
            discount REAL NOT NULL,
            freshness TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor_id INTEGER NOT NULL,
            stock_id INTEGER NOT NULL,
            vegetable_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            price_per_kg REAL NOT NULL,
            total_amount REAL NOT NULL,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            status TEXT DEFAULT 'Placed',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            vegetable_name TEXT NOT NULL,
            rating INTEGER NOT NULL,
            feedback TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        INSERT OR IGNORE INTO vendors
        (vendor_id, name, phone, location)
        VALUES (1, 'Demo Vendor', '9999999999', 'Hyderabad')
    """)

    connection.commit()
    connection.close()


# HOMEPAGE

@app.route("/")
def home():
    return render_template("index.html")


# VENDOR DASHBOARD

@app.route("/vendor")
def vendor_dashboard():

    connection = get_db()

    stock = connection.execute("""
        SELECT * FROM stock
        WHERE vendor_id = 1
        ORDER BY stock_id DESC
    """).fetchall()

    total_quantity = connection.execute("""
        SELECT COALESCE(SUM(quantity), 0)
        FROM stock
        WHERE vendor_id = 1
    """).fetchone()[0]

    total_orders = connection.execute("""
        SELECT COUNT(*)
        FROM orders
        WHERE vendor_id = 1
    """).fetchone()[0]

    rating = connection.execute("""
        SELECT COUNT(*), COALESCE(AVG(rating), 0)
        FROM feedback
    """).fetchone()

    connection.close()

    return render_template(
        "vendor_dashboard.html",
        stock=stock,
        total_quantity=round(total_quantity, 2),
        total_orders=total_orders,
        total_reviews=rating[0],
        average_rating=round(rating[1], 1)
    )


# ADD VEGETABLE STOCK

@app.route("/add-stock", methods=["GET", "POST"])
def add_stock():

    if request.method == "POST":

        vegetable = request.form.get(
            "vegetable_name", ""
        ).strip()

        freshness = request.form.get("freshness", "")

        try:
            quantity = float(request.form.get("quantity", 0))
            original_price = float(
                request.form.get("original_price", 0)
            )
        except ValueError:
            flash("Enter valid quantity and price.")
            return redirect(url_for("add_stock"))

        if not vegetable or quantity <= 0 or original_price <= 0:
            flash("Enter valid stock details.")
            return redirect(url_for("add_stock"))

        if freshness not in ["high", "medium", "low"]:
            flash("Select valid freshness.")
            return redirect(url_for("add_stock"))

        discount = recommend_discount(
            quantity,
            datetime.now().hour,
            freshness
        )

        discounted_price = calculate_price(
            original_price,
            discount
        )

        connection = get_db()

        connection.execute("""
            INSERT INTO stock (
                vendor_id,
                vegetable_name,
                quantity,
                original_price,
                discounted_price,
                discount,
                freshness
            )
            VALUES (1, ?, ?, ?, ?, ?, ?)
        """, (
            vegetable,
            quantity,
            original_price,
            discounted_price,
            discount,
            freshness
        ))

        connection.commit()
        connection.close()

        flash("Stock added successfully!")

        return redirect(url_for("vendor_dashboard"))

    return render_template("add_stock.html")

# EDIT VEGETABLE STOCK

@app.route("/edit-stock/<int:stock_id>", methods=["GET", "POST"])
def edit_stock(stock_id):

    connection = get_db()

    vegetable = connection.execute("""
        SELECT * FROM stock
        WHERE stock_id = ? AND vendor_id = 1
    """, (stock_id,)).fetchone()

    if vegetable is None:
        connection.close()
        flash("Vegetable not found.")
        return redirect(url_for("vendor_dashboard"))

    if request.method == "POST":

        try:
            quantity = float(request.form.get("quantity", 0))
            original_price = float(
                request.form.get("original_price", 0)
            )
        except ValueError:
            connection.close()
            flash("Enter valid values.")
            return redirect(url_for("edit_stock", stock_id=stock_id))

        freshness = request.form.get("freshness", "")

        if quantity < 0 or original_price <= 0:
            connection.close()
            flash("Enter valid quantity and price.")
            return redirect(url_for("edit_stock", stock_id=stock_id))

        if freshness not in ["high", "medium", "low"]:
            connection.close()
            flash("Select valid freshness.")
            return redirect(url_for("edit_stock", stock_id=stock_id))

        discount = recommend_discount(
            quantity, datetime.now().hour, freshness
        )

        discounted_price = calculate_price(
            original_price, discount
        )

        connection.execute("""
            UPDATE stock
            SET quantity = ?,
                original_price = ?,
                discounted_price = ?,
                discount = ?,
                freshness = ?
            WHERE stock_id = ? AND vendor_id = 1
        """, (
            quantity,
            original_price,
            discounted_price,
            discount,
            freshness,
            stock_id
        ))

        connection.commit()
        connection.close()

        flash("Stock updated successfully!")
        return redirect(url_for("vendor_dashboard"))

    connection.close()

    return render_template(
        "edit_stock.html",
        vegetable=vegetable
    )


# DELETE VEGETABLE STOCK

@app.route("/delete-stock/<int:stock_id>", methods=["POST"])
def delete_stock(stock_id):

    connection = get_db()

    connection.execute("""
        DELETE FROM stock
        WHERE stock_id = ? AND vendor_id = 1
    """, (stock_id,))

    connection.commit()
    connection.close()

    flash("Vegetable deleted successfully!")

    return redirect(url_for("vendor_dashboard"))


# VEGETABLE MARKETPLACE

@app.route("/marketplace")
def marketplace():

    search = request.args.get("search", "").strip()
    max_price = request.args.get("max_price", "").strip()
    min_discount = request.args.get("min_discount", "").strip()
    sort = request.args.get("sort", "newest")

    query = """
        SELECT stock.*,
               vendors.name AS vendor_name,
               vendors.location AS vendor_location
        FROM stock
        JOIN vendors
        ON stock.vendor_id = vendors.vendor_id
        WHERE stock.quantity > 0
    """

    parameters = []

    if search:
        query += " AND stock.vegetable_name LIKE ?"
        parameters.append("%" + search + "%")

    if max_price:
        try:
            price = float(max_price)

            if price < 0:
                raise ValueError

            query += " AND stock.discounted_price <= ?"
            parameters.append(price)

        except ValueError:
            flash("Enter a valid maximum price.")

    if min_discount:
        try:
            discount = float(min_discount)

            if not 0 <= discount <= 100:
                raise ValueError

            query += " AND stock.discount >= ?"
            parameters.append(discount)

        except ValueError:
            flash("Enter a valid discount.")

    if sort == "price_low":
        query += " ORDER BY stock.discounted_price ASC"

    elif sort == "price_high":
        query += " ORDER BY stock.discounted_price DESC"

    elif sort == "discount":
        query += " ORDER BY stock.discount DESC"

    else:
        query += " ORDER BY stock.stock_id DESC"

    connection = get_db()

    vegetables = connection.execute(
        query, parameters
    ).fetchall()

    connection.close()

    return render_template(
        "marketplace.html",
        vegetables=vegetables,
        search=search,
        max_price=max_price,
        min_discount=min_discount,
        sort=sort
    )


# ADD TO CART

@app.route("/add-to-cart/<int:stock_id>", methods=["POST"])
def add_to_cart(stock_id):

    try:
        quantity = float(request.form.get("quantity", 0))
    except ValueError:
        flash("Enter a valid quantity.")
        return redirect(url_for("marketplace"))

    if quantity <= 0:
        flash("Quantity must be greater than zero.")
        return redirect(url_for("marketplace"))

    connection = get_db()

    vegetable = connection.execute("""
        SELECT * FROM stock WHERE stock_id = ?
    """, (stock_id,)).fetchone()

    connection.close()

    if vegetable is None:
        flash("Vegetable not found.")
        return redirect(url_for("marketplace"))

    cart = session.get("cart", {})

    new_quantity = float(
        cart.get(str(stock_id), 0)
    ) + quantity

    if new_quantity > vegetable["quantity"]:
        flash("Requested quantity exceeds available stock.")
        return redirect(url_for("marketplace"))

    cart[str(stock_id)] = new_quantity

    session["cart"] = cart
    session.modified = True

    flash("Vegetable added to cart!")

    return redirect(url_for("marketplace"))


# REMOVE FROM CART

@app.route("/remove-from-cart/<int:stock_id>", methods=["POST"])
def remove_from_cart(stock_id):

    cart = session.get("cart", {})

    cart.pop(str(stock_id), None)

    session["cart"] = cart
    session.modified = True

    flash("Item removed from cart.")

    return redirect(url_for("view_cart"))


# VIEW SHOPPING CART

@app.route("/cart")
def view_cart():

    cart = session.get("cart", {})
    cart_items = []
    grand_total = 0

    connection = get_db()

    for stock_id, quantity in cart.items():

        vegetable = connection.execute("""
            SELECT * FROM stock WHERE stock_id = ?
        """, (int(stock_id),)).fetchone()

        quantity = float(quantity)

        if vegetable and quantity > 0 and vegetable["quantity"] >= quantity:

            subtotal = vegetable["discounted_price"] * quantity

            cart_items.append({
                "stock_id": vegetable["stock_id"],
                "vegetable_name": vegetable["vegetable_name"],
                "quantity": quantity,
                "price": vegetable["discounted_price"],
                "subtotal": round(subtotal, 2)
            })

            grand_total += subtotal

    connection.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        grand_total=round(grand_total, 2)
    )
# PLACE CUSTOMER ORDER

@app.route("/place-order", methods=["POST"])
def place_order():

    customer_name = request.form.get(
        "customer_name", ""
    ).strip()

    customer_phone = request.form.get(
        "customer_phone", ""
    ).strip()

    cart = session.get("cart", {})

    if not customer_name or not customer_phone:
        flash("Enter customer details.")
        return redirect(url_for("view_cart"))

    if not customer_phone.isdigit() or len(customer_phone) != 10:
        flash("Enter a valid 10-digit phone number.")
        return redirect(url_for("view_cart"))

    if not cart:
        flash("Your cart is empty.")
        return redirect(url_for("marketplace"))

    connection = get_db()

    try:
        connection.execute("BEGIN IMMEDIATE")

        order_items = []

        for stock_id, quantity in cart.items():

            quantity = float(quantity)

            vegetable = connection.execute("""
                SELECT * FROM stock
                WHERE stock_id = ?
            """, (int(stock_id),)).fetchone()

            if vegetable is None or quantity <= 0:
                raise ValueError("Invalid cart item.")

            if vegetable["quantity"] < quantity:
                raise ValueError("Insufficient stock available.")

            order_items.append((vegetable, quantity))

        for vegetable, quantity in order_items:

            price = vegetable["discounted_price"]

            connection.execute("""
                INSERT INTO orders (
                    vendor_id,
                    stock_id,
                    vegetable_name,
                    quantity,
                    price_per_kg,
                    total_amount,
                    customer_name,
                    customer_phone
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                vegetable["vendor_id"],
                vegetable["stock_id"],
                vegetable["vegetable_name"],
                quantity,
                price,
                round(price * quantity, 2),
                customer_name,
                customer_phone
            ))

            connection.execute("""
                UPDATE stock
                SET quantity = quantity - ?
                WHERE stock_id = ?
            """, (
                quantity,
                vegetable["stock_id"]
            ))

        connection.commit()

        session["cart"] = {}

        flash("Order placed successfully!")

    except (ValueError, sqlite3.Error) as error:

        connection.rollback()
        flash(str(error))

    finally:
        connection.close()

    return redirect(url_for("customer_orders"))


# CUSTOMER ORDER HISTORY

@app.route("/customer-orders")
def customer_orders():

    connection = get_db()

    orders = connection.execute("""
        SELECT * FROM orders
        ORDER BY order_id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "customer_orders.html",
        orders=orders,
        vendor_view=False
    )


# VENDOR ORDER MANAGEMENT

@app.route("/vendor-orders")
def vendor_orders():

    connection = get_db()

    orders = connection.execute("""
        SELECT * FROM orders
        WHERE vendor_id = 1
        ORDER BY order_id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "vendor_orders.html",
        orders=orders
    )


# UPDATE ORDER STATUS

@app.route("/update-order/<int:order_id>", methods=["POST"])
def update_order(order_id):

    status = request.form.get("status", "")

    allowed_statuses = [
        "Placed",
        "Accepted",
        "Ready",
        "Completed",
        "Cancelled"
    ]

    if status not in allowed_statuses:
        flash("Invalid order status.")
        return redirect(url_for("vendor_orders"))

    connection = get_db()

    connection.execute("""
        UPDATE orders
        SET status = ?
        WHERE order_id = ? AND vendor_id = 1
    """, (
        status,
        order_id
    ))

    connection.commit()
    connection.close()

    flash("Order status updated!")

    return redirect(url_for("vendor_orders"))


# CUSTOMER FEEDBACK

@app.route("/feedback", methods=["GET", "POST"])
def customer_feedback():

    if request.method == "POST":

        customer_name = request.form.get(
            "customer_name", ""
        ).strip()

        vegetable_name = request.form.get(
            "vegetable_name", ""
        ).strip()

        feedback_text = request.form.get(
            "feedback", ""
        ).strip()

        try:
            rating = int(request.form.get("rating", 0))
        except ValueError:
            rating = 0

        if not customer_name or not vegetable_name or not feedback_text:
            flash("Complete all feedback fields.")
            return redirect(url_for("customer_feedback"))

        if rating < 1 or rating > 5:
            flash("Rating must be between 1 and 5.")
            return redirect(url_for("customer_feedback"))

        connection = get_db()

        connection.execute("""
            INSERT INTO feedback (
                customer_name,
                vegetable_name,
                rating,
                feedback
            )
            VALUES (?, ?, ?, ?)
        """, (
            customer_name,
            vegetable_name,
            rating,
            feedback_text
        ))

        connection.commit()
        connection.close()

        flash("Feedback submitted successfully!")

        return redirect(url_for("customer_feedback"))

    return render_template("feedback.html")


# VIEW ALL FEEDBACK

@app.route("/all-feedback")
def all_feedback():

    connection = get_db()

    feedback_list = connection.execute("""
        SELECT * FROM feedback
        ORDER BY feedback_id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "all_feedback.html",
        feedback_list=feedback_list
    )


# VENDOR RATINGS

@app.route("/vendor-rating")
def vendor_rating():

    connection = get_db()

    feedback_list = connection.execute("""
        SELECT * FROM feedback
        ORDER BY feedback_id DESC
    """).fetchall()

    result = connection.execute("""
        SELECT COUNT(*) AS total_reviews,
        COALESCE(AVG(rating), 0) AS average_rating
        FROM feedback
    """).fetchone()

    connection.close()

    return render_template(
        "vendor_rating.html",
        feedback_list=feedback_list,
        total_reviews=result["total_reviews"],
        average_rating=round(result["average_rating"], 1)
    )
    # NEARBY VENDORS

@app.route("/nearby-vendors")
def nearby_vendors():

    connection = get_db()

    rows = connection.execute("""
        SELECT
            vendors.vendor_id,
            vendors.name,
            vendors.location,
            stock.vegetable_name,
            stock.quantity,
            stock.discounted_price,
            stock.discount

        FROM vendors

        LEFT JOIN stock
        ON vendors.vendor_id = stock.vendor_id
        AND stock.quantity > 0

        ORDER BY vendors.name
    """).fetchall()

    connection.close()

    vendors = {}

    for row in rows:

        vendor_id = row["vendor_id"]

        if vendor_id not in vendors:

            vendors[vendor_id] = {
                "name": row["name"],
                "location": row["location"],
                "vegetables": []
            }

        if row["vegetable_name"]:

            vendors[vendor_id]["vegetables"].append({

                "vegetable_name": row["vegetable_name"],

                "quantity": row["quantity"],

                "discounted_price": row["discounted_price"],

                "discount": row["discount"]

            })

    return render_template(
        "nearby_vendors.html",
        vendors=list(vendors.values())
    )


# APPLICATION STARTUP

initialize_database()


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)