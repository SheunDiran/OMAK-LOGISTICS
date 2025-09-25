import os
import random, string
import sqlite3
from datetime import datetime
from flask import (
    render_template, request, redirect, url_for, flash, session, jsonify
)
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_bcrypt import Bcrypt

from pkg import app
from instance import config
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from io import BytesIO
from flask import send_file
from pkg.model import db, Users,Shipment, State,Lga,Customer, RiderLocationLog,DeliveryConfirmation


# -------------------- CONFIG --------------------
bcrypt = Bcrypt(app)

# -------------------- EMAIL CONFIG --------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'oluwaseunoyediran641@gmail.com'
app.config['MAIL_PASSWORD'] = 'nkwv dobw chlz bgvl'   # Gmail App Password
app.config['MAIL_DEFAULT_SENDER'] = app.config['MAIL_USERNAME']  # ✅ Required
DATABASE_NAME = 'logistics_db'

mail = Mail(app)


# -------------------- HELPERS --------------------
def generate_tracking_number():
    prefix = "OMK"
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"{prefix}-{random_str}"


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



from flask import send_file, render_template
import pdfkit
from io import BytesIO

# path to wkhtmltopdf.exe
PDFKIT_CONFIG = pdfkit.configuration(
    wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
)

import random, string
from werkzeug.security import generate_password_hash, check_password_hash
from flask import current_app


## Rider Registration
@app.route("/rider/register/", methods=["GET", "POST"])
def rider_register():
    if request.method == "POST":
        try:
            fullname = request.form.get("fullname", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()

            if not fullname or not email or not phone:
                flash("⚠️ All fields are required!", "warning")
                return redirect(url_for("rider_register"))

            # Check if email already exists
            if Users.query.filter_by(email=email).first():
                flash("⚠️ Email is already registered!", "danger")
                return redirect(url_for("rider_register"))

            # Generate username: rider + firstname (or add counter if clash)
            first_name = fullname.split()[0].lower()
            base_username = f"rider{first_name}"
            username = base_username
            counter = 1
            while Users.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1

            # Generate password: RIDER + 2 random digits
            password_plain = f"RIDER{random.randint(10, 99)}"
            password_hashed = generate_password_hash(password_plain)

            # Save rider in DB
            new_rider = Users(
                fullname=fullname,
                email=email,
                phone=phone,
                username=username,
                password=password_hashed,
                role="rider"
            )
            db.session.add(new_rider)
            db.session.commit()

            # Send email with login details
            try:
                msg = Message(
                    subject="🚴 Welcome to OMAK Logistics (Rider Registration)",
                    recipients=[email]
                )

                # Plain text fallback
                msg.body = f"""
Hello {fullname},

✅ Thank you for registering as a Rider with OMAK Logistics!

Here are your login credentials:

Username: {username}
Password: {password_plain}

🔑 Please keep these details safe. 
You can now log in to your Rider Dashboard.

Regards,  
OMAK Logistics Team
                """

                # HTML version
                msg.html = f"""
                <div style="font-family: Arial, sans-serif; background: #f8f9fa; padding: 20px;">
                    <div style="max-width: 600px; margin: auto; background: #ffffff; border-radius: 10px; 
                                box-shadow: 0 2px 6px rgba(0,0,0,0.1); overflow: hidden;">
                        
                        <div style="background: #007bff; color: white; padding: 15px 20px; text-align: center;">
                            <h2>🚴 Welcome to OMAK Logistics</h2>
                        </div>

                        <div style="padding: 20px; color: #333;">
                            <p>Hello <strong>{fullname}</strong>,</p>
                            <p>✅ Thank you for registering as a Rider with <strong>OMAK Logistics</strong>!</p>

                            <p style="margin-top:20px;">Here are your login credentials:</p>

                            <div style="background: #f1f1f1; padding: 15px; border-radius: 8px; margin: 15px 0;">
                                <p><b>Username:</b> {username}</p>
                                <p><b>Password:</b> {password_plain}</p>
                            </div>

                            <p>🔑 Please keep these details safe.<br>
                            You can now log in to your <a href="{url_for('rider_login', _external=True)}" 
                            style="color: #007bff; text-decoration: none;">Rider Dashboard</a>.</p>

                            <p style="margin-top:30px;">Regards,<br>
                            <strong>OMAK Logistics Team</strong></p>
                        </div>
                    </div>
                </div>
                """

                mail.send(msg)

            except Exception as e:
                current_app.logger.error(f"Email sending failed: {e}")
                flash("✅ Rider registered, but email could not be sent. Contact admin.", "warning")
                return redirect(url_for("rider_login"))

            flash("🎉 Rider registered successfully! Login credentials have been sent to their email.", "success")
            return redirect(url_for("rider_login"))

        except Exception as e:
            current_app.logger.error(f"Rider registration error: {e}")
            flash("❌ An error occurred while registering the rider. Please try again.", "danger")
            return redirect(url_for("rider_register"))

    return render_template("Admin/rider_auth.html")

# Rider Dashboard
@app.route("/rider/dashboard/")
def rider_dashboard():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("rider_login"))

    user = Users.query.get(session["user_id"])

    # Only riders can access this dashboard
    if user.role != "rider":
        flash("❌ Unauthorized access!", "danger")
        return redirect(url_for("auth"))

    # Fetch only deliveries assigned to this rider
    deliveries = Shipment.query.filter_by(rider_id=user.id).all()

    return render_template("Admin/rider.html", user=user, deliveries=deliveries)
from flask import url_for

def send_assignment_email(rider, shipment):
    try:
        # URL for rider to log in
        dashboard_url = url_for('rider_dashboard', _external=True)
        
        subject = f"🚴 New Delivery Assigned - Shipment #{shipment.id}"
        
        # Plain text fallback
        body = f"""
Hi {rider.fullname} ({rider.username}),

You have been assigned a new delivery for OMAK Logistics.

📦 Package: {shipment.package_type}
📍 Pickup Address: {shipment.sender_address}
📍 Delivery Address: {shipment.receiver_address}

Please log in to your dashboard at {dashboard_url} to accept or reject this delivery.

Stay safe and deliver responsibly!

— OMAK Logistics Team
        """
        
        # HTML email
        html_body = f"""
        <div style="font-family: Arial, sans-serif; background: #f8f9fa; padding: 20px;">
            <div style="max-width: 600px; margin: auto; background: #ffffff; border-radius: 10px; box-shadow: 0 2px 6px rgba(0,0,0,0.1); overflow: hidden;">
                
                <div style="background: #007bff; color: white; padding: 15px 20px; text-align: center;">
                    <h2>🚴New Delivery Assigned(OMAK LOGISTICS) </h2>
                </div>

                <div style="padding: 20px; color: #333;">
                    <p>Hi <strong>{rider.fullname}</strong> (<em>{rider.username}</em>),</p>
                    <p>You have been assigned a new delivery for <strong>OMAK Logistics</strong>:</p>

                    <div style="background: #f1f1f1; padding: 15px; border-radius: 8px; margin: 15px 0;">
                        <p><b>Package:</b> {shipment.package_type}</p>
                        <p><b>Pickup Address:</b> {shipment.sender_address}</p>
                        <p><b>Delivery Address:</b> {shipment.receiver_address}</p>
                    </div>

                    <p>Please log in to your <a href="{dashboard_url}" style="color: #007bff;">Rider Dashboard</a> to choose availability for this delivery.</p>

                    <p>Stay safe and deliver responsibly!</p>

                    <p style="margin-top:30px;">— <strong>OMAK Logistics Team</strong></p>
                </div>
            </div>
        </div>
        """
        
        msg = Message(
            subject=subject,
            recipients=[rider.email],
            body=body,
            html=html_body
        )
        mail.send(msg)
        print(f">>> Assignment email sent to {rider.email}")
    
    except Exception as e:
        print(f">>> Error sending assignment email to {rider.email}: {e}")




@app.route("/rider/login/", methods=["GET", "POST"])
def rider_login():
    if request.method == "POST":
        username = request.form.get("username").strip().lower()
        password = request.form.get("password")

        rider = Users.query.filter_by(username=username, role="rider").first()
        if rider and check_password_hash(rider.password, password):
            session["user_id"] = rider.id
            session["role"] = "rider"
            rider.last_login = datetime.utcnow()
            db.session.commit()
            flash("✅ Welcome back!", "success")
            return redirect(url_for("rider_dashboard"))
        else:
            flash("❌ Invalid login details!", "danger")
            return redirect(url_for("rider_login"))

    return render_template("Admin/rider_auth.html")


@app.route("/rider/logout/")
def rider_logout():
    session.clear()
    flash("You have been logged out!", "info")
    return redirect(url_for("rider_login"))


@app.route("/receipt/<int:shipment_id>/")
def generate_receipt(shipment_id):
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



# -------------------- ADMIN / FRONTDESK --------------------

@app.route("/rider/accept/<int:shipment_id>", methods=["POST"])
def rider_accept_delivery(shipment_id):
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user = Users.query.get(session["user_id"])
    shipment = Shipment.query.get_or_404(shipment_id)

    if shipment.rider_id != user.id:
        return jsonify({"error": "You are not assigned to this shipment!"}), 403

    if shipment.current_status != "Assigned":
        return jsonify({"error": "Shipment cannot be accepted at this stage."}), 400

    # Update status
    shipment.current_status = "Out for Delivery"

    # Generate OTP
    otp_code = ''.join(random.choices(string.digits, k=6))
    shipment.otp_code = otp_code

    # Create delivery confirmation record
    delivery_conf = DeliveryConfirmation(
        shipment_id=shipment.id,
        otp_code=otp_code,
        generated_at=datetime.utcnow(),
        is_used=False
    )
    db.session.add(delivery_conf)
    db.session.commit()

    # Optional: send email to receiver
    if shipment.receiver_email:
        latest_location = RiderLocationLog.query.filter_by(rider_id=user.id)\
                            .order_by(RiderLocationLog.timestamp.desc()).first()
        if latest_location:
            location_str = f"{latest_location.latitude}, {latest_location.longitude}"
            map_link = f"https://www.google.com/maps?q={latest_location.latitude},{latest_location.longitude}"
        else:
            location_str = "Not Available"
            map_link = "#"

        try:
            msg = Message(
                subject=f"🚚 Your Package is Out for Delivery - {shipment.tracking_no}",
                recipients=[shipment.receiver_email]
            )
             
            msg.html = f"""
               
                <div style="font-family: Arial, sans-serif; background-color: #f4f4f7; padding: 20px;">
                    <div style="max-width: 600px; margin: auto; background-color: #ffffff; border-radius: 10px;
                                box-shadow: 0 2px 6px rgba(0,0,0,0.1); overflow: hidden;">

                        <!-- Header -->
                        <div style="background-color: #007bff; color: white; padding: 25px; text-align: center; border-top-left-radius:10px; border-top-right-radius:10px;">
                            <h1 style="margin:0;">🚚 OMAK LOGISTICS - Your Package is On Its Way!</h1>
                        </div>

                        <!-- Body -->
                        <div style="padding: 25px; color: #333; line-height: 1.6;">
                            <p>Dear <strong>{shipment.receiver_name}</strong>,</p>

                            <p>Good news! Your package with tracking number <strong>{shipment.tracking_no}</strong> from <strong>{shipment.sender_name}</strong> is now <strong>Out for Delivery</strong>.</p>

                            <h3 style="color: #007bff; margin-top: 25px;">Delivery Details</h3>
                            <table style="width:100%; border-collapse: collapse; margin-top:10px;">
                                <tr>
                                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Delivery Confirmation Code:</strong></td>
                                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>{otp_code}</strong></td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Rider Name:</strong></td>
                                    <td style="padding: 10px; border: 1px solid #ddd;">{user.fullname}</td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Rider Phone:</strong></td>
                                    <td style="padding: 10px; border: 1px solid #ddd;">{user.phone}</td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Current Location:</strong></td>
                                    <td style="padding: 10px; border: 1px solid #ddd;">
                                        {location_str} <br>
                                        <a href="{map_link}" style="color:#007bff;">Track Live</a>
                                    </td>
                                </tr>
                            </table>

                            <p style="margin-top: 20px; color: #d9534f;"><strong>⚠️ Important:</strong> Do <strong>not share this code</strong> with anyone until you have received your package.</p>

                            <p>Thank you for choosing <strong>OMAK Logistics</strong>. We appreciate your trust in us!</p>
                        </div>

                        <!-- Footer -->
                        <div style="background-color: #f4f4f7; color: #888; text-align:center; padding: 15px; font-size: 12px; border-bottom-left-radius:10px; border-bottom-right-radius:10px;">
                            This is an automated message. Please do not reply.
                        </div>
                    </div>
                </div>
                """

                
                
            mail.send(msg)
        except Exception as e:
            print(f">>> Email error: {e}")

    return jsonify({"status": "success", "message": "Delivery accepted and receiver notified.", "otp_code": otp_code})


# GPS Location update
@app.route("/rider/location/", methods=["POST"])
def rider_location():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    shipment_id = data.get("shipment_id")

    if latitude is None or longitude is None:
        return jsonify({"error": "Invalid location"}), 400

    rider_log = RiderLocationLog(
        rider_id=user_id,
        shipment_id=shipment_id,
        latitude=latitude,
        longitude=longitude,
        timestamp=datetime.utcnow()
    )
    db.session.add(rider_log)
    db.session.commit()

    return jsonify({"status": "ok"})




@app.route("/frontdesk/dashboard/")
def frontdesk_dashboard():
    if not session.get("frontdesk_logged_in"):
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("frontdesk_login"))

    user = Users.query.get(session["user_id"])

    shipments = Shipment.query.order_by(Shipment.created_at.desc()).all()
    riders = Users.query.filter_by(role="rider").all()

    return render_template(
        "Admin/dashboard.html",
        shipments=shipments,
        riders=riders,
        user=user
    )




@app.route("/shipment/<int:shipment_id>/assign_rider/", methods=["POST"])
def assign_rider(shipment_id):
    if "user_id" not in session:
        flash("⚠️ Please log in first!", "warning")
        return redirect(url_for("frontdesk_login"))

    shipment = Shipment.query.get_or_404(shipment_id)
    rider_id = request.form.get("rider_id")
    rider = Users.query.filter_by(id=rider_id, role="rider").first()

    if not rider:
        flash("⚠️ Rider not found!", "danger")
        return redirect(url_for("frontdesk_dashboard"))

    shipment.rider_id = rider.id
    shipment.current_status = "Assigned"
    db.session.commit()

    # Send email notification to rider
    send_assignment_email(rider, shipment)

    flash(f"✅ Rider {rider.fullname} assigned and notified via email.", "success")
    return redirect(url_for("frontdesk_dashboard"))


@app.route("/frontdesk/create-customer/", methods=["POST", "GET"])
def frontdesk_create_customer():
    fullname = request.form.get("fullname")
    email = request.form.get("email")
    phone = request.form.get("phone")
    address = request.form.get("address")

    if not fullname or not phone:
        flash("⚠️ Full name and phone are required!", "warning")
        return redirect(url_for("frontdesk_dashboard"))

    # check for duplicates by phone
    existing = Customer.query.filter_by(phone=phone).first()
    if existing:
        flash("⚠️ Customer already exists!", "warning")
        return redirect(request.referrer)

    new_customer = Customer(
        fullname=fullname,
        email=email,
        phone=phone,
        address=address,
        created_at=datetime.utcnow()
    )
    db.session.add(new_customer)
    db.session.commit()

    flash("✅ Customer created successfully!", "success")
    return redirect(url_for("frontdesk_dashboard"))

@app.route("/frontdesk/senders/")
def frontdesk_senders():
    if not session.get("frontdesk_logged_in"):
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("frontdesk_login"))

    # fetch all online registered users
    users = Users.query.all()

    # fetch all walk-in customers
    customers = Customer.query.all()

    return render_template("Admin/senders.html", 
                           users=users, customers=customers)




# -------------------- EMAIL HELPER --------------------
def send_email(to, subject, body):
    try:
        msg = Message(
            subject=subject,
            recipients=[to],
            body=body
        )
        mail.send(msg)
        print(f">>> Email sent to {to}")
    except Exception as e:
        print(">>> Email error:", str(e))


# -------------------- REGISTER SHIPMENT --------------------
@app.route("/register-shipment/<int:shipment_id>", methods=["POST"])
def register_shipment(shipment_id):
    shipment = Shipment.query.get_or_404(shipment_id)

    # ✅ Only allow registration if still pending
    if shipment.current_status != "Pending":
        flash("⚠️ This shipment cannot be registered again.", "warning")
        return redirect(url_for("frontdesk_dashboard"))

    # Update status
    shipment.current_status = "Registered"
    db.session.commit()

    # ✅ Send email notification
    if shipment.sender_email:
        print(">>> Preparing to send email to:", shipment.sender_email)

        subject = "Your OMAK LOGISTICS Shipment is Now Registered 🚚"
        body = f"""
Dear {shipment.sender_name},

Your shipment with tracking number {shipment.tracking_no} 
has been successfully registered.

✅ You can now track your package on our website.
✅ A receipt is available in your dashboard.

Thank you for choosing OMAK Logistics.
        """

        send_email(shipment.sender_email, subject, body)

    else:
        print(f">>> No sender email found for shipment #{shipment.id}")

    flash(f"✅ Shipment #{shipment.id} registered successfully!", "success")
    return redirect(url_for("frontdesk_dashboard"))


@app.route("/frontdesk/book-shipment/", methods=["GET", "POST"])
def frontdesk_book_shipment():
    if not session.get("frontdesk_logged_in"):
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("frontdesk_login"))

    states = State.query.order_by(State.state_name).all()
    
    # 🔎 get all senders (online users + walk-in customers)
    online_senders = Users.query.filter_by(role="sender").all()
    walkin_customers = Customer.query.order_by(Customer.fullname).all()

    if request.method == "POST":
        try:
            # determine sender type
            sender_type = request.form.get("sender_type")   # "user" or "customer"
            sender_id = request.form.get("sender_id")

            # sender details
            sender_name = request.form.get("sender_name")
            sender_phone = request.form.get("sender_phone")
            sender_email = request.form.get("sender_email")
            sender_address = request.form.get("sender_address")
            sender_state = request.form.get("sender_state")
            sender_lga = request.form.get("sender_lga")

            # receiver details
            receiver_name = request.form.get("receiver_name")
            receiver_phone = request.form.get("receiver_phone")
            receiver_email = request.form.get("receiver_email")
            receiver_address = request.form.get("receiver_address")
            receiver_state = request.form.get("receiver_state")
            receiver_lga = request.form.get("receiver_lga")

            # package
            package_type = request.form.get("package_type")
            weight = request.form.get("weight")
            description = request.form.get("description")
            pickup_date = request.form.get("pickup_date")

            if not pickup_date:
                flash("❌ Pickup date is required!", "danger")
                return redirect(url_for("frontdesk_book_shipment"))

            pickup_date = datetime.strptime(pickup_date, "%Y-%m-%d").date()

            tracking_no = generate_tracking_number()

            # 📝 Create shipment
            new_shipment = Shipment(
                user_id=sender_id if sender_type == "user" else None,
                customer_id=sender_id if sender_type == "customer" else None,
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
                current_status="Registered",
                tracking_no=tracking_no
            )

            db.session.add(new_shipment)
            db.session.commit()

            # 📧 send email if available
            if sender_email:
                msg = Message(
                    f"📦 Shipment Registered - {tracking_no}",
                    sender=app.config['MAIL_USERNAME'],
                    recipients=[sender_email]
                )
                msg.html = f"""
                    <h2>OMAK LOGISTICS - Shipment Registered Successfully</h2>
                    <p>Dear {sender_name},</p>
                    <p>Your shipment has been registered.</p>
                    <p><b>Tracking Number:</b> {tracking_no}</p>
                    <p><b>Status:</b> {new_shipment.current_status}</p>
                    <p>You can track your shipment on 
                       <a href="https://www.omaklogistics.com">www.omaklogistics.com</a>
                    </p>
                """
                mail.send(msg)

            flash(f"✅ Shipment registered successfully! Tracking No: {tracking_no}", "success")
            return redirect(url_for("frontdesk_dashboard"))

        except Exception as e:
            db.session.rollback()
            flash(f"❌ Error: {str(e)}", "danger")
            return redirect(url_for("frontdesk_book_shipment"))

    return render_template(
        "Admin/shipment.html",
        states=states,
        online_senders=online_senders,
        walkin_customers=walkin_customers,
        form_action=url_for("frontdesk_book_shipment")
    )


@app.route("/frontdesk/login/", methods=["GET", "POST"])
def frontdesk_login():
    username = ""  # default value

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # ✅ Hardcoded login for now
        if username == "Frontend" and password == "FRONT1234":
            session["frontdesk_logged_in"] = True
            flash("✅ Welcome Frontdesk!", "success")
            return redirect(url_for("frontdesk_dashboard"))
        else:
            flash("❌ Invalid username or password", "danger")

    return render_template("Admin/login.html", username=username)

@app.route("/rider/confirm_delivery/<int:shipment_id>", methods=["POST"])
def rider_confirm_delivery(shipment_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    otp = data.get("otp_code")

    shipment = Shipment.query.get_or_404(shipment_id)
    record = DeliveryConfirmation.query.filter_by(
        shipment_id=shipment_id, otp_code=otp, is_used=False
    ).first()

    if not record:
        return jsonify({"status": "error", "message": "Invalid or already used OTP"})

    # ✅ Mark as delivered
    shipment.current_status = "Delivered"
    record.is_used = True
    record.verified_at = datetime.utcnow()
    db.session.commit()

    # -------------------- SEND EMAILS --------------------
    try:
        support_email = "info@omaklogistics.com"
        support_phone = "+2348000000000"  # replace with your number

        # ✉️ Email to sender
        if shipment.sender_email:
            msg = Message(
                subject=f"📦 Delivery Confirmation - {shipment.tracking_no}",
                recipients=[shipment.sender_email]
            )
            msg.html = f"""
            <div style="font-family: Arial, sans-serif; padding: 20px; background: #f9f9f9;">
                <h2 style="color: #28a745;">✅ Package Delivered -OMAK LOGISTICS</h2>
                <p>Dear <strong>{shipment.sender_name}</strong>,</p>
                <p>Your shipment with tracking number 
                   <strong>{shipment.tracking_no}</strong> 
                   has been successfully delivered to 
                   <strong>{shipment.receiver_name}</strong>.</p>

                <p style="margin-top:20px;">If the package hasn't been received or delivered, please contact our support team:</p>
                <p>📧 {support_email} <br> 📞 {support_phone}</p>

                <p style="margin-top:20px;">Thanks for choosing <b>OMAK Logistics</b>.</p>
            </div>
            """
            mail.send(msg)

        # ✉️ Email to receiver
        if shipment.receiver_email:
            msg = Message(
                subject=f"📦 Delivery Confirmation - {shipment.tracking_no}",
                recipients=[shipment.receiver_email]
            )
            msg.html = f"""
            <div style="font-family: Arial, sans-serif; padding: 20px; background: #f9f9f9;">
                <h2 style="color: #28a745;">✅ Package Received- OMAK LOGISTICS</h2>
                <p>Dear <strong>{shipment.receiver_name}</strong>,</p>
                <p>Your package from 
                   <strong>{shipment.sender_name}</strong> 
                   with tracking number 
                   <strong>{shipment.tracking_no}</strong> 
                   has been delivered.</p>

                <p style="margin-top:20px;">If the package hasn't been received or delivered, please contact our support team:</p>
                <p>📧 {support_email} <br> 📞 {support_phone}</p>

                <p style="margin-top:20px;">Thanks for trusting <b>OMAK Logistics</b>.</p>
            </div>
            """
            mail.send(msg)

    except Exception as e:
        print(f">>> Email error after delivery: {e}")

    return jsonify({"status": "success", "message": "Delivery confirmed and notifications sent"})


# FRONTDESK LOGOUT
@app.route("/frontdesk/logout/")
def frontdesk_logout():
    # Clear session data
    session.pop("frontdesk_logged_in", None)
    session.pop("user_id", None)
    session.clear()

    flash("👋 You have been logged out successfully.", "info")
    return redirect(url_for("frontdesk_login"))




