from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

from datetime import datetime


class Users(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    fullname = db.Column(db.String(150), nullable=False)

    # login & contact
    email = db.Column(db.String(150), unique=True, nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=True)
    username = db.Column(db.String(100), unique=True, nullable=True)  # auto-generated for riders
    password = db.Column(db.String(200), nullable=False)

    # optional fields
    address = db.Column(db.String(255), nullable=True)   # now nullable (riders don’t need it)
    profile_pic = db.Column(db.String(255), nullable=True)

    # roles & status
    role = db.Column(
        db.Enum('admin', 'rider', 'sender', name='user_roles'),
        default='sender',
        nullable=False
    )
    is_active = db.Column(db.Boolean, default=True)

    # timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"<User {self.fullname} ({self.role})>"



class Shipment(db.Model):
    __tablename__ = 'shipments'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Sender Info
    sender_name = db.Column(db.String(150), nullable=False)
    sender_phone = db.Column(db.String(20), nullable=False)
    sender_email = db.Column(db.String(150), nullable=False)
    sender_address = db.Column(db.String(255), nullable=False)
    sender_state = db.Column(db.Integer, db.ForeignKey('state.state_id'))
    sender_lga = db.Column(db.Integer, db.ForeignKey('lga.lga_id'))

    # Receiver Info
    receiver_name = db.Column(db.String(150), nullable=False)
    receiver_phone = db.Column(db.String(20), nullable=False)
    receiver_email = db.Column(db.String(150))
    receiver_address = db.Column(db.String(255), nullable=False)
    receiver_state = db.Column(db.Integer, db.ForeignKey('state.state_id'))
    receiver_lga = db.Column(db.Integer, db.ForeignKey('lga.lga_id'))

    # Package Info
    package_type = db.Column(db.String(50), nullable=False)
    weight = db.Column(db.Float, nullable=False)
    pickup_date = db.Column(db.Date, nullable=False)
    delivery_date = db.Column(db.Date)  # optional for future use
    notes = db.Column(db.Text)  # ✅ description
    package_image = db.Column(db.String(255), nullable=True)

    # Shipment Tracking & Status
    tracking_no = db.Column(db.String(50), unique=True, nullable=True)  # 🚨 now nullable until registered
    
    current_status = db.Column(
        db.Enum('Draft', 'Pending', 'Registered', 'Assigned', 'Out for Delivery', 'Delivered', name='shipment_status'),
        default='Draft',
        nullable=False
    )
    registered_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime)

    # Rider
    rider_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    # for physical customer
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=True)
    # Meta
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    user = db.relationship("Users", backref="shipments", foreign_keys=[user_id])
    rider = db.relationship("Users", foreign_keys=[rider_id])
    sender_state_rel = db.relationship("State", foreign_keys=[sender_state])
    sender_lga_rel = db.relationship("Lga", foreign_keys=[sender_lga])
    receiver_state_rel = db.relationship("State", foreign_keys=[receiver_state])
    receiver_lga_rel = db.relationship("Lga", foreign_keys=[receiver_lga])
    delivery_confirmation = db.relationship(
        "DeliveryConfirmation",
        backref="shipment",
        uselist=False,   # one-to-one (each shipment has one confirmation entry)
        cascade="all, delete-orphan"
    )

class Customer(db.Model):
    __tablename__ = 'customers'

    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=True)   # optional
    phone = db.Column(db.String(50), nullable=False, unique=True)  # ✅ Added
    address = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship to shipments
    shipments = db.relationship("Shipment", backref="customer", lazy=True)


class State(db.Model):
    state_id = db.Column(db.Integer, primary_key=True)
    state_name = db.Column(db.String(80), nullable=False)


class Lga(db.Model):
    lga_id = db.Column(db.Integer, primary_key=True)
    state_id = db.Column(db.Integer, db.ForeignKey('state.state_id'))
    state = db.relationship('State', backref=db.backref('lgas', lazy=True))
    lga_name = db.Column(db.String(50), nullable=False)




class RiderLocationLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    shipment_id = db.Column(db.Integer, db.ForeignKey('shipments.id'))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class DeliveryConfirmation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey('shipments.id'), nullable=False)
    otp_code = db.Column(db.String(10), nullable=False)
    is_used = db.Column(db.Boolean, default=False)
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    verified_at = db.Column(db.DateTime)

class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

