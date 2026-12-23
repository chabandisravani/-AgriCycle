
import os
import math

import firebase_admin
from firebase_admin import credentials, firestore, auth

from dotenv import load_dotenv

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session, jsonify
)


# ---------------- CONFIGURATION ----------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "change-this-local-development-key"
)


# ---------------- FIREBASE ----------------

cred_path = os.path.join(BASE_DIR, "firebase_credentials.json")

if not firebase_admin._apps:
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

print("AgriCycle Firebase Connected Successfully!")


# ---------------- HOME ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET"])
def register():
    return render_template("signup.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return render_template("login.html")

    data = request.get_json(silent=True) or {}
    id_token = data.get("idToken")

    if not id_token:
        return jsonify({
            "success": False,
            "message": "Firebase login token is missing."
        }), 400

    try:
        decoded_token = auth.verify_id_token(id_token)

        uid = decoded_token["uid"]
        email = decoded_token.get("email", "").lower()

        user_ref = db.collection("users").document(uid)
        user_doc = user_ref.get()

        if not user_doc.exists:
            return jsonify({
                "success": False,
                "message": "User profile not found in Firestore."
            }), 404

        user_data = user_doc.to_dict() or {}

        role = str(user_data.get("role", "")).strip().lower()

        if role not in ["farmer", "company", "buyer"]:
            return jsonify({
                "success": False,
                "message": "Invalid account role."
            }), 403

        if str(user_data.get("email", "")).lower() != email:
            return jsonify({
                "success": False,
                "message": "Account email verification failed."
            }), 403

        session.clear()

        session["user_id"] = uid
        session["user_name"] = user_data.get("name", "")
        session["user_email"] = email
        session["user_role"] = role

        if role == "farmer":
            destination = url_for("farmer_dashboard")
        else:
            destination = url_for("company_dashboard")

        return jsonify({
            "success": True,
            "redirect": destination
        })

    except Exception as error:
        print("FIREBASE LOGIN ERROR:", error)

        return jsonify({
            "success": False,
            "message": "Login verification failed. Please try again."
        }), 401


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- FARMER DASHBOARD ----------------

@app.route("/farmer-dashboard")
def farmer_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "farmer":
        return redirect(url_for("login"))

    try:
        products = db.collection("products").where(
            "farmer_id", "==", session["user_id"]
        ).stream()

        total_products = 0
        available_products = 0

        for product in products:
            product_data = product.to_dict() or {}
            total_products += 1

            if product_data.get("status") == "available":
                available_products += 1

        return render_template(
            "farmer_dashboard.html",
            total_products=total_products,
            available_products=available_products
        )

    except Exception as error:
        print("FARMER DASHBOARD ERROR:", error)
        return "Unable to load farmer dashboard."


# ---------------- COMPANY DASHBOARD ----------------

@app.route("/company-dashboard")
def company_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") not in ["company", "buyer"]:
        return redirect(url_for("login"))

    return render_template("company_dashboard.html")


# ---------------- ADD PRODUCT ----------------

@app.route("/add-product", methods=["GET", "POST"])
def add_product():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "farmer":
        return redirect(url_for("login"))

    if request.method == "POST":

        product_name = request.form.get("product_name", "").strip()
        category = request.form.get("category", "").strip()
        quantity = request.form.get("quantity", "").strip()
        price = request.form.get("price", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()

        if not all([product_name, category, quantity, price, location]):
            flash("Please fill all required fields.", "error")
            return redirect(url_for("add_product"))

        try:
            quantity_value = float(quantity)
            price_value = float(price)

            if (
                not math.isfinite(quantity_value)
                or not math.isfinite(price_value)
                or quantity_value <= 0
                or price_value < 0
            ):
                raise ValueError

        except ValueError:
            flash("Enter valid quantity and price.", "error")
            return redirect(url_for("add_product"))

        try:
            db.collection("products").add({
                "product_name": product_name,
                "category": category,
                "quantity": quantity_value,
                "price": price_value,
                "location": location,
                "description": description,
                "image_url": "",
                "farmer_id": session["user_id"],
                "farmer_name": session.get("user_name", ""),
                "status": "available",
                "created_at": firestore.SERVER_TIMESTAMP
            })

            flash("Product added successfully!", "success")
            return redirect(url_for("my_products"))

        except Exception as error:
            print("ADD PRODUCT ERROR:", error)
            flash("Unable to save product.", "error")
            return redirect(url_for("add_product"))

    return render_template("add_product.html")


# ---------------- MY PRODUCTS ----------------

@app.route("/my-products")
def my_products():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "farmer":
        return redirect(url_for("login"))

    try:
        product_docs = db.collection("products").where(
            "farmer_id", "==", session["user_id"]
        ).stream()

        products = []

        for doc in product_docs:
            product = doc.to_dict() or {}
            product["id"] = doc.id
            products.append(product)

        return render_template(
            "my_products.html",
            products=products
        )

    except Exception as error:
        print("MY PRODUCTS ERROR:", error)
        return "Unable to load products."


# ---------------- FARMER ORDERS ----------------

@app.route("/farmer-orders")
def farmer_orders():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "farmer":
        return redirect(url_for("login"))

    try:
        order_docs = db.collection("orders").where(
            "farmer_id", "==", session["user_id"]
        ).stream()

        orders = []

        for doc in order_docs:
            order = doc.to_dict() or {}
            order["id"] = doc.id
            orders.append(order)

        return render_template(
            "farmer_orders.html",
            orders=orders
        )

    except Exception as error:
        print("FARMER ORDERS ERROR:", error)
        return "Unable to load farmer orders."


# ---------------- UPDATE ORDER STATUS ----------------

@app.route("/update-order-status/<order_id>", methods=["POST"])
def update_order_status(order_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "farmer":
        return redirect(url_for("login"))

    try:
        status = request.form.get("status")

        if status not in ["accepted", "rejected"]:
            return "Invalid order status", 400

        order_ref = db.collection("orders").document(order_id)
        transaction = db.transaction()

        @firestore.transactional
        def update_order(transaction):

            order_doc = order_ref.get(transaction=transaction)

            if not order_doc.exists:
                raise ValueError("Order not found")

            order = order_doc.to_dict() or {}

            if order.get("farmer_id") != session["user_id"]:
                raise ValueError("Unauthorized")

            if order.get("status") != "pending":
                raise ValueError("Order already processed")

            if status == "rejected":

                product_id = order.get("product_id")

                if not product_id:
                    raise ValueError("Product ID missing")

                product_ref = db.collection("products").document(product_id)
                product_doc = product_ref.get(transaction=transaction)

                if not product_doc.exists:
                    raise ValueError("Product not found")

                product = product_doc.to_dict() or {}

                new_quantity = (
                    float(product.get("quantity", 0))
                    + float(order.get("quantity", 0))
                )

                transaction.update(product_ref, {
                    "quantity": new_quantity,
                    "status": "available"
                })

            transaction.update(order_ref, {
                "status": status
            })

        update_order(transaction)

        return redirect(url_for("farmer_orders"))

    except Exception as error:
        print("UPDATE ORDER ERROR:", error)
        return "Unable to update order: " + str(error), 500


# ---------------- COMPANY ORDERS ----------------

@app.route("/company-orders")
def company_orders():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") not in ["company", "buyer"]:
        return redirect(url_for("login"))

    try:
        buyer_id = session["user_id"]

        order_docs = db.collection("orders").where(
            "buyer_id", "==", buyer_id
        ).stream()

        orders = []

        for doc in order_docs:
            order = doc.to_dict() or {}
            order["id"] = doc.id

            farmer_id = order.get("farmer_id")

            if farmer_id:
                farmer_doc = db.collection("users").document(
                    farmer_id
                ).get()

                if farmer_doc.exists:
                    farmer = farmer_doc.to_dict() or {}

                    order["farmer_phone"] = farmer.get(
                        "phone", "Not provided"
                    )

                    order["farmer_email"] = farmer.get(
                        "email", "Not provided"
                    )
                else:
                    order["farmer_phone"] = "Farmer profile not found"
                    order["farmer_email"] = "Farmer profile not found"
            else:
                order["farmer_phone"] = "Farmer ID missing"
                order["farmer_email"] = "Farmer ID missing"

            orders.append(order)

        return render_template(
            "company_orders.html",
            orders=orders
        )

    except Exception as error:
        print("COMPANY ORDERS ERROR:", error)
        return "Unable to load company orders", 500


# ---------------- BROWSE PRODUCTS ----------------

@app.route("/browse-products")
def browse_products():

    if "user_id" not in session:
        return redirect(url_for("login"))

    try:
        product_docs = db.collection("products").where(
            "status", "==", "available"
        ).stream()

        products = []

        for doc in product_docs:
            product = doc.to_dict() or {}
            product["id"] = doc.id
            products.append(product)

        return render_template(
            "browse_products.html",
            products=products
        )

    except Exception as error:
        print("BROWSE PRODUCTS ERROR:", error)
        return "Unable to load products."


# ---------------- PLACE ORDER ----------------

@app.route("/place-order", methods=["POST"])
def place_order():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") not in ["company", "buyer"]:
        flash("Only company accounts can place orders.", "error")
        return redirect(url_for("browse_products"))

    product_id = request.form.get("product_id", "").strip()
    quantity = request.form.get("quantity", "").strip()

    if not product_id or not quantity:
        flash("Product and quantity are required.", "error")
        return redirect(url_for("browse_products"))

    try:
        order_quantity = float(quantity)

        if not math.isfinite(order_quantity) or order_quantity <= 0:
            raise ValueError

    except ValueError:
        flash("Please enter a valid quantity.", "error")
        return redirect(url_for("browse_products"))

    try:
        product_ref = db.collection("products").document(product_id)
        order_ref = db.collection("orders").document()

        transaction = db.transaction()

        @firestore.transactional
        def create_order(transaction):

            product_doc = product_ref.get(transaction=transaction)

            if not product_doc.exists:
                raise ValueError("Product not found.")

            product = product_doc.to_dict() or {}

            if product.get("status") != "available":
                raise ValueError("This product is no longer available.")

            if product.get("farmer_id") == session["user_id"]:
                raise ValueError("You cannot order your own product.")

            available_quantity = float(product.get("quantity", 0))
            price = float(product.get("price", 0))

            if (
                not math.isfinite(available_quantity)
                or not math.isfinite(price)
                or available_quantity <= 0
                or price < 0
            ):
                raise ValueError("Invalid product information.")

            if order_quantity > available_quantity:
                raise ValueError(
                    f"Only {available_quantity} kg is available."
                )

            remaining_quantity = available_quantity - order_quantity

            order_data = {
                "product_id": product_id,
                "product_name": product.get("product_name", ""),
                "farmer_id": product.get("farmer_id", ""),
                "farmer_name": product.get("farmer_name", ""),
                "buyer_id": session["user_id"],
                "buyer_name": session.get("user_name", ""),
                "buyer_email": session.get("user_email", ""),
                "quantity": order_quantity,
                "price_per_kg": price,
                "total_price": round(order_quantity * price, 2),
                "status": "pending",
                "created_at": firestore.SERVER_TIMESTAMP
            }

            transaction.set(order_ref, order_data)

            transaction.update(product_ref, {
                "quantity": remaining_quantity,
                "status": (
                    "available" if remaining_quantity > 0 else "sold"
                )
            })

        create_order(transaction)

        flash("Order placed successfully!", "success")
        return redirect(url_for("browse_products"))

    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("browse_products"))

    except Exception as error:
        print("PLACE ORDER ERROR:", error)
        flash("Unable to place order. Please try again.", "error")
        return redirect(url_for("browse_products"))


# ---------------- CONTACT ----------------

@app.route("/contact", methods=["GET", "POST"])
def contact():

    if request.method == "POST":

        try:
            db.collection("contact_messages").add({
                "name": request.form.get("name", "").strip(),
                "email": request.form.get("email", "").strip(),
                "message": request.form.get("message", "").strip(),
                "created_at": firestore.SERVER_TIMESTAMP
            })

            flash("Message submitted successfully!", "success")

        except Exception as error:
            print("CONTACT ERROR:", error)
            flash("Unable to submit message.", "error")

        return redirect(url_for("home"))

    return redirect(url_for("home"))


# ---------------- MESSAGES ----------------

@app.route("/messages/<receiver_id>")
def messages(receiver_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    current_user_id = session["user_id"]

    if receiver_id == current_user_id:
        return "You cannot message yourself", 400

    try:
        receiver_doc = db.collection("users").document(
            receiver_id
        ).get()

        if not receiver_doc.exists:
            return "User not found", 404

        receiver = receiver_doc.to_dict() or {}

        message_docs = db.collection("messages").where(
            "participants", "array_contains", current_user_id
        ).stream()

        conversation = []

        for doc in message_docs:
            data = doc.to_dict() or {}

            participants = data.get("participants", [])

            if set(participants) == {current_user_id, receiver_id}:
                data["id"] = doc.id
                conversation.append(data)

        conversation.sort(
            key=lambda x: (
                x["created_at"].timestamp()
                if x.get("created_at") else 0
            )
        )

        return render_template(
            "messages.html",
            messages=conversation,
            receiver=receiver,
            receiver_id=receiver_id
        )

    except Exception as error:
        print("MESSAGES ERROR:", error)
        return "Unable to load messages", 500


# ---------------- SEND MESSAGE ----------------

@app.route("/send-message/<receiver_id>", methods=["POST"])
def send_message(receiver_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    sender_id = session["user_id"]
    message_text = request.form.get("message", "").strip()

    if sender_id == receiver_id:
        return "You cannot message yourself", 400

    if not message_text:
        return redirect(url_for(
            "messages", receiver_id=receiver_id
        ))

    if len(message_text) > 2000:
        return "Message is too long", 400

    try:
        receiver_doc = db.collection("users").document(
            receiver_id
        ).get()

        if not receiver_doc.exists:
            return "User not found", 404

        sender_doc = db.collection("users").document(
            sender_id
        ).get()

        sender = sender_doc.to_dict() or {}

        db.collection("messages").add({
            "sender_id": sender_id,
            "sender_name": sender.get("name", "User"),
            "receiver_id": receiver_id,
            "text": message_text,
            "participants": [sender_id, receiver_id],
            "created_at": firestore.SERVER_TIMESTAMP
        })

        return redirect(url_for(
            "messages", receiver_id=receiver_id
        ))

    except Exception as error:
        print("SEND MESSAGE ERROR:", error)
        return "Unable to send message", 500


# ---------------- RUN ----------------

if __name__ == "__main__":
    app.run(debug=True)
