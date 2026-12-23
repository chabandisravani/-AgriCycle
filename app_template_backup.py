import os
import firebase_admin
from firebase_admin import credentials, firestore
from flask import Flask, render_template, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
cred_path = os.path.join(BASE_DIR, "firebase_credentials.json")

if not firebase_admin._apps:
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

print("AgriCycle Firebase Connected Successfully!")


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Farmer and Company Registration
@app.route("/register")
def register():
    return render_template("signup.html")


# Login page
@app.route("/login")
def login():
    return render_template("login.html")

@app.route("/farmer-dashboard")
def farmer_dashboard():
    return render_template("1.farmer_dashboard.html")


@app.route("/company-dashboard")
def company_dashboard():
    return render_template("company_dashboard.html")


# Contact Form
@app.route("/contact", methods=["POST"])
def contact():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    if not all([name, email, subject, message]):
        return render_template(
            "index.html",
            contact_status="Please fill in all fields."
        )

    if (len(name) > 100 or len(email) > 254
            or len(subject) > 150 or len(message) > 3000):
        return render_template(
            "index.html",
            contact_status="Your message is too long."
        )

    try:
        db.collection("contact_messages").add({
            "name": name,
            "email": email,
            "subject": subject,
            "message": message,
            "status": "unread"
        })

        return render_template(
            "index.html",
            contact_status="Message submitted successfully!"
        )

    except Exception as e:
        print("Contact form error:", e)
        return render_template(
            "index.html",
            contact_status="Unable to submit your message."
        )


if __name__ == "__main__":
    app.run(debug=True)
