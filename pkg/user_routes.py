import os
import sqlite3
from datetime import datetime
from flask import Flask, jsonify, request
import requests
from bs4 import BeautifulSoup
from flask import (
    render_template, request, redirect, flash, url_for, session
)
from flask import jsonify
import random, string
from flask_mail import Message
from werkzeug.utils import secure_filename
from flask_mail import Mail
from flask_bcrypt import Bcrypt
from pkg import app
from instance import config
from werkzeug.security import generate_password_hash, check_password_hash
from pkg.model import db, Users,Shipment, State,Lga,RiderLocationLog,ContactMessage


# -------------------- CONFIG --------------------
bcrypt = Bcrypt(app)

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'oluwaseunoyediran641@gmail.com'
app.config['MAIL_PASSWORD'] = 'nkwv dobw chlz bgvl'
app.config['ADMIN_EMAIL'] = config.ADMIN_EMAIL
DATABASE_NAME = 'logistics_db'

mail = Mail(app)


# -------------------- ERROR HANDLERS --------------------
@app.after_request
def after_request(response):
    response.headers["Cache-Control"] = "no-cache,no-store, must-revalidate"
    return response

@app.errorhandler(404)
def page_not_found(e):
    return render_template('User/404error.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    app.logger.error(f"Internal Server Error: {e}")
    return render_template('User/500.html'), 500

@app.errorhandler(503)
def service_unavailable(e):
    return render_template('User/503.html'), 503


# -------------------- DB CONNECTION --------------------
def get_db_connection():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn



# -------------------- ROUTES --------------------
@app.route('/')
def index():
    return render_template('User/index.html', title='Home')

@app.route('/about/')
def about():
    return render_template('User/about.html', title='About Us')

@app.route('/services/')
def services():
    return render_template('User/services.html', title='Our Services')


# -------------------- AUTH --------------------
@app.route("/auth/")
def auth():
    return render_template("User/auth.html")  # login/register combined page
@app.route("/register/", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        fullname = request.form.get("fullname")
        email = request.form.get("email")
        phone = request.form.get("phone")
        address = request.form.get("address")
        password = request.form.get("password")

        # ✅ Check if user already exists
        if Users.query.filter_by(email=email).first():
            flash("❌ Email already exists! Please login.", "danger")
            return redirect(url_for("auth"))

        # ✅ Hash password
        hashed_pw = bcrypt.generate_password_hash(password).decode("utf-8")

        # ✅ Create new user (default role = sender)
        new_user = Users(
            fullname=fullname,
            email=email,
            phone=phone,
            address=address,
            password=hashed_pw,
            role="sender"
        )
        db.session.add(new_user)
        db.session.commit()

        flash("✅ Registration successful! Please login.", "success")
        return redirect(url_for("auth"))  # send them to login

    # GET request → show registration form
    return render_template("User/auth.html")


@app.route("/login/", methods=["POST"])
def login():
    email = request.form['email']
    password = request.form['password']

    user = Users.query.filter_by(email=email).first()
    if user and bcrypt.check_password_hash(user.password, password):
        session['user_id'] = user.id
        session['fullname'] = user.fullname
        flash("Login successful!", "success")
    

        # Send Welcome Email on first login
        try:
            msg = Message(
                subject="🎉 Welcome back to Omak Logistics!",
                sender=app.config['MAIL_USERNAME'],
                recipients=[email]
            )
            msg.html = render_template(
                "email/welcome.html",
                fullname=user.fullname,
                year=datetime.now().year
            )
            mail.send(msg)
        except Exception as e:
            app.logger.error(f"Email sending failed: {e}")

        if user.role == "admin":
         return redirect(url_for("admin_dashboard"))
        elif user.role == "rider":
            return redirect(url_for("rider_dashboard"))
        else:
            return redirect(url_for("dashboard"))

    else:
        flash("Invalid email or password! OR You don't have an account with us please register", "danger")
        return redirect(url_for("auth"))    

@app.route("/preview-email/")
def preview_email():
    return render_template(
        "email/welcome.html",
        fullname="Test User",
        year=datetime.now().year
    )


@app.route("/dashboard/")
def dashboard():
    if "user_id" not in session:
        flash("Please login first!", "warning")
        return redirect(url_for("auth"))

    # fetch logged-in user object
    user = Users.query.get(session["user_id"])
    shipments = Shipment.query.order_by(Shipment.created_at.desc()).all()

    # fetch last 5 shipments for logged-in user
    recent_shipments = Shipment.query.filter_by(user_id=user.id)\
                                     .order_by(Shipment.created_at.desc())\
                                     .limit(5).all()

    return render_template("User/dashboard.html", shipments=shipments,recent_shipments=recent_shipments, user=user)



# Generate tracking number
def generate_tracking_number():
    prefix = "OMK"
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"{prefix}-{random_str}"



@app.route("/book-shipment/", methods=["GET", "POST"])
def book_shipment():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("auth"))
    

    user = Users.query.get(session["user_id"])   # ✅ Fetch logged-in user
    states = State.query.order_by(State.state_name).all()

    states = State.query.order_by(State.state_name).all()

    if request.method == "POST":
        try:
            user_id = session["user_id"]

            # Sender info
            sender_name = request.form.get("sender_name")
            sender_phone = request.form.get("sender_phone")
            sender_email = request.form.get("sender_email")
            sender_address = request.form.get("sender_address")
            sender_state = request.form.get("sender_state")
            sender_lga = request.form.get("sender_lga")

            # Receiver info
            receiver_name = request.form.get("receiver_name")
            receiver_phone = request.form.get("receiver_phone")
            receiver_email = request.form.get("receiver_email")
            receiver_address = request.form.get("receiver_address")
            receiver_state = request.form.get("receiver_state")
            receiver_lga = request.form.get("receiver_lga")

            # Package details
            package_type = request.form.get("package_type")
            weight = request.form.get("weight")
            description = request.form.get("description")
            pickup_date = request.form.get("pickup_date")

            if not pickup_date:
                flash("❌ Pickup date is required!", "danger")
                return redirect(url_for("book_shipment"))

            pickup_date = datetime.strptime(pickup_date, "%Y-%m-%d").date()

            # Generate tracking number
            tracking_no = generate_tracking_number()

            # Optional image upload
            image_file = request.files.get("package_image")
            image_filename = None
            if image_file and image_file.filename.strip() != "":
                filename = secure_filename(image_file.filename)
                image_filename = f"{tracking_no}_{filename}"
                upload_path = os.path.join("static/uploads/packages", image_filename)
                os.makedirs(os.path.dirname(upload_path), exist_ok=True)
                image_file.save(upload_path)

            # Create shipment
            new_shipment = Shipment(
                user_id=user_id,
                sender_name=sender_name,
                sender_phone=sender_phone,
                sender_email=sender_email,
                sender_address=sender_address,
                sender_state=sender_state,
                sender_lga=sender_lga,
                receiver_name=receiver_name,
                receiver_phone=receiver_phone,
                receiver_email=receiver_email,
                receiver_address=receiver_address,
                receiver_state=receiver_state,
                receiver_lga=receiver_lga,
                package_type=package_type,
                weight=weight,
                notes=description,
                pickup_date=pickup_date,
                current_status="Pending",  # 🚨 still pending until package is dropped & payment made
                tracking_no=tracking_no,
                package_image=image_filename
            )

            db.session.add(new_shipment)
            db.session.commit()

            # ✅ Pending Confirmation Email
            msg = Message(
                "📦 Shipment Booking Confirmation (Pending)",
                sender=app.config['MAIL_USERNAME'],
                recipients=[sender_email]
            )
            msg.html = f"""
            <html>
              <body style="font-family: Arial, sans-serif; background:#f9f9f9; padding:20px;">
                <div style="max-width:600px; margin:auto; background:#fff; padding:20px; 
                            border-radius:8px; border:1px solid #ddd;">
                  <h2 style="color:#e74c3c;">Shipment Booking Confirmation</h2>
                  <p>Hello <b>{sender_name}</b>,</p>
                  <p>Thank you for booking with <b>OMAK MULTI CONCEPT LTD (Logistics)</b>.</p>
                  <p>Your shipment request has been received, but it is <b>not yet registered</b>. 
                  Please note that payment and package drop-off must be completed at our office before 
                  your shipment will be officially processed.</p>

                  <div style="background:#fff3cd; padding:15px; margin:20px 0; 
                              border-left:4px solid #ffc107;">
                    <p><b>Tracking Number:</b> {tracking_no}</p>
                    <p><b>Status:</b> Pending (awaiting payment & package drop-off)</p>
                    <p><b>Receiver:</b> {receiver_name}</p>
                    
                  </div>

                  <p>👉 Bring your package and payment to our office to finalize registration.</p>
                  <p><b>Expected  Date  for package to be at the office:</b> {pickup_date.strftime("%d %B %Y")}</p>
                  <p>Once confirmed, you will receive an <b>official receipt</b> 
                  and your shipment will move into processing.</p>

                  <p style="margin-top:20px;">Thank you,<br>
                     <b>OMAK MULTI CONCEPT LTD (Logistics)</b></p>
                </div>
              </body>
            </html>
            """
            mail.send(msg)

            flash(f"""
<div class="alert-content">
  <h5 class="mb-2 text-success">
    <i class="fas fa-check-circle"></i> Shipment Booking Successful!
  </h5>
  <p>Thank you for booking with <b>OMAK MULTI CONCEPT LTD (Logistics)</b>.</p>
  <p>Please check your email (<b>{sender_email}</b>) for full details of your booking.</p>
  <p class="text-warning">
    ⚠️ Note: Your shipment will remain <b>Pending</b> until payment is confirmed and the package is dropped off at our office.
  </p>
</div>
""", "success")

            return redirect(url_for("dashboard"))

        except Exception as e:
            db.session.rollback()
            flash(f"❌ Error: {str(e)}", "danger")
            return redirect(url_for("book_shipment"))

    # User flow
    return render_template("User/shipment.html", states=states, user=user, form_action=url_for("book_shipment"))

#
from flask import send_file, render_template
import pdfkit
from io import BytesIO

# path to wkhtmltopdf.exe
PDFKIT_CONFIG = pdfkit.configuration(
    wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
)

@app.route("/receipt/<int:shipment_id>/")
def receipt(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)

    # absolute paths to static files
    logo_path = os.path.abspath("pkg/static/images/oma.jpeg")

    # render HTML with all vars
    html = render_template(
        "receipt.html",
        shipment=shipment,
        logo_path=logo_path
    )

    # generate PDF from rendered HTML
    pdf_bytes = pdfkit.from_string(
        html,
        False,
        configuration=PDFKIT_CONFIG,
        options={"enable-local-file-access": ""}
    )

    return send_file(
        BytesIO(pdf_bytes),
        as_attachment=True,
        download_name=f"Receipt_{shipment.tracking_no}.pdf",
        mimetype="application/pdf"
    )


# AJAX route to get LGAs by state
@app.route('/get_lgas/', methods=['POST'])
def get_lgas():
    state_id = request.form.get('state_id')
    if not state_id:
        return jsonify([])
    lgas = Lga.query.filter_by(state_id=state_id).order_by(Lga.lga_name).all()
    lga_list = [{'id': lga.lga_id, 'name': lga.lga_name} for lga in lgas]
    return jsonify(lga_list)


from geopy.geocoders import Nominatim

geolocator = Nominatim(user_agent="omak_logistics_app")

def get_location_from_coords(lat, lng):
    try:
        location = geolocator.reverse((lat, lng), language='en')
        if location:
            # Return city, state, country if available
            parts = []
            for key in ["city", "town", "village", "state", "country"]:
                if key in location.raw['address']:
                    parts.append(location.raw['address'][key])
            return ", ".join(parts) if parts else "Unknown location"
        return "Unknown location"
    except Exception as e:
        print("Reverse geocoding error:", e)
        return "Unknown location"




@app.route("/track/", methods=["GET", "POST"])
def track_page():
    shipment = None
    searched = False
    map_link = "#"  # Default value so it's always defined

    if request.method == "POST":
        tracking_no = request.form.get("tracking_no").strip()
        searched = True
        shipment = Shipment.query.filter_by(tracking_no=tracking_no).first()

        if shipment:
            # Get rider info
            if shipment.rider_id:
                rider = Users.query.get(shipment.rider_id)
                shipment.rider_name = rider.fullname
                shipment.rider_phone = rider.phone
            else:
                shipment.rider_name = None
                shipment.rider_phone = None

            # Get latest rider GPS
            latest_location = RiderLocationLog.query.filter_by(shipment_id=shipment.id)\
                                .order_by(RiderLocationLog.timestamp.desc()).first()
            if latest_location:
                shipment.rider_location = get_location_from_coords(
                    latest_location.latitude, latest_location.longitude
                )
                map_link = f"https://www.google.com/maps?q={latest_location.latitude},{latest_location.longitude}"
            else:
                shipment.rider_location = None

    return render_template(
        "User/track.html",
        shipment=shipment,
        searched=searched,
        map_link=map_link
    )






@app.route("/contact/", methods=["POST", "GET"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        # ✅ Basic validation
        if not name or not email or not subject or not message:
            flash("⚠️ All fields are required.", "danger")
            return redirect(url_for("support_page"))

        # 1. Store in database
        new_message = ContactMessage(
            name=name,
            email=email,
            subject=subject,
            message=message
        )
        db.session.add(new_message)
        db.session.commit()

        # 2. Send emails
        try:
            support_email = "info@omaklogistics.com"

            # Notify support
            msg = Message(
                subject=f"[Support] {subject}",
                sender=email,
                recipients=[support_email],
                body=f"Message from {name} ({email}):\n\n{message}"
            )
            mail.send(msg)

            # Auto-reply to user
            auto_reply = Message(
                subject="📩 We received your message - OMAK Logistics",
                recipients=[email]
            )
            auto_reply.body = f"""
            Dear {name},

            Thank you for contacting OMAK Support.
            Your message has been received and our team will respond shortly.

            Regards,  
            OMAK Logistics Team
            """
            mail.send(auto_reply)

        except Exception as e:
            print(">>> Contact form error:", e)
            flash("⚠️ Something went wrong. Please try again later.", "danger")
            return redirect(url_for("support_page"))

        flash("✅ Your message has been sent successfully!", "success")
        return redirect(url_for("index"))

    # GET request just shows page
    return render_template("User/contact.html")



@app.route("/logout/")
def logout():
    session.clear()
    flash("You have been logged out!", "info")
    return redirect(url_for("auth"))



