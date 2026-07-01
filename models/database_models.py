from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

class Streamer(db.Model, UserMixin):
    __tablename__ = 'streamers'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    photo = db.Column(db.String(255), nullable=True)
    regular_price = db.Column(db.Float, nullable=False, default=0.0)
    fast_track_price = db.Column(db.Float, nullable=False, default=0.0)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    payment_methods = db.relationship('StreamerPaymentMethod', backref='streamer', cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='streamer', lazy=True)
    matches = db.relationship('Match', backref='streamer', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Streamer {self.username}>"


class PaymentMethod(db.Model):
    __tablename__ = 'payment_methods'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # 'qris', 'ewallet', 'bank'
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    
    # Relationships
    streamer_links = db.relationship('StreamerPaymentMethod', backref='payment_method', cascade='all, delete-orphan')
    payments = db.relationship('Payment', backref='payment_method', lazy=True)

    def __repr__(self):
        return f"<PaymentMethod {self.name} ({self.type})>"


class StreamerPaymentMethod(db.Model):
    __tablename__ = 'streamer_payment_methods'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    streamer_id = db.Column(db.Integer, db.ForeignKey('streamers.id', ondelete='CASCADE'), nullable=False)
    payment_method_id = db.Column(db.Integer, db.ForeignKey('payment_methods.id', ondelete='CASCADE'), nullable=False)
    account_name = db.Column(db.String(100), nullable=True)
    account_number = db.Column(db.String(50), nullable=True)
    is_enabled = db.Column(db.Boolean, default=True, nullable=False)

    def __repr__(self):
        return f"<StreamerPaymentMethod Streamer:{self.streamer_id} Method:{self.payment_method_id}>"


class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    streamer_id = db.Column(db.Integer, db.ForeignKey('streamers.id'), nullable=False)
    booking_code = db.Column(db.String(50), unique=True, nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    game_id = db.Column(db.String(50), nullable=False)
    nickname_game = db.Column(db.String(100), nullable=False)
    service_type = db.Column(db.String(20), nullable=False)  # 'regular', 'fast_track'
    priority = db.Column(db.Integer, nullable=False)  # 1 for fast_track, 2 for regular
    total_match = db.Column(db.Integer, nullable=False, default=1)
    remaining_match = db.Column(db.Integer, nullable=False, default=1)
    price_per_match = db.Column(db.Float, nullable=False, default=0.0)
    total_price = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(30), nullable=False)  # 'pending_payment', 'waiting', 'ready_check', 'playing', 'paused', 'skipped', 'finished', 'cancelled', 'expired'
    skip_count = db.Column(db.Integer, nullable=False, default=0)
    queue_time = db.Column(db.DateTime, nullable=True)
    ready_check_at = db.Column(db.DateTime, nullable=True)
    paused_at = db.Column(db.DateTime, nullable=True)
    resumed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    payments = db.relationship('Payment', backref='order', cascade='all, delete-orphan')
    match_players = db.relationship('MatchPlayer', backref='order', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Order {self.booking_code} - {self.customer_name}>"


class Payment(db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False)
    payment_method_id = db.Column(db.Integer, db.ForeignKey('payment_methods.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'pending', 'success', 'failed'
    paid_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"<Payment {self.id} for Order:{self.order_id}>"


class Match(db.Model):
    __tablename__ = 'matches'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    streamer_id = db.Column(db.Integer, db.ForeignKey('streamers.id', ondelete='CASCADE'), nullable=False)
    match_number = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'ongoing', 'completed', 'cancelled'
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    players = db.relationship('MatchPlayer', backref='match', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Match {self.match_number} by Streamer:{self.streamer_id}>"


class MatchPlayer(db.Model):
    __tablename__ = 'match_players'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    match_id = db.Column(db.Integer, db.ForeignKey('matches.id', ondelete='CASCADE'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False)
    slot_number = db.Column(db.Integer, nullable=False)  # 1 to 4

    def __repr__(self):
        return f"<MatchPlayer Match:{self.match_id} Slot:{self.slot_number}>"


def seed_payment_methods():
    initial_methods = [
        {"name": "QRIS", "type": "qris"},
        {"name": "Dana", "type": "ewallet"},
        {"name": "OVO", "type": "ewallet"},
        {"name": "GoPay", "type": "ewallet"},
        {"name": "ShopeePay", "type": "ewallet"},
        {"name": "BCA", "type": "bank"},
        {"name": "BRI", "type": "bank"},
        {"name": "Mandiri", "type": "bank"}
    ]
    for method in initial_methods:
        existing = PaymentMethod.query.filter_by(name=method["name"]).first()
        if not existing:
            new_method = PaymentMethod(
                name=method["name"],
                type=method["type"],
                is_active=True
            )
            db.session.add(new_method)
    db.session.commit()
