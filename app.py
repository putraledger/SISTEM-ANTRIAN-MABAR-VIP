from flask import Flask, render_template, redirect, url_for, flash
from flask_login import LoginManager, login_required, current_user
from config import Config
from models.database_models import (
    db, Streamer, PaymentMethod, StreamerPaymentMethod,
    Order, Payment, Match, MatchPlayer, seed_payment_methods
)

# Initialize Flask application
app = Flask(__name__)

# Load configurations from config.py
app.config.from_object(Config)

# Ensure SQLite database points consistently to instance/mabarqueue.db
if app.config.get('SQLALCHEMY_DATABASE_URI') == 'sqlite:///mabarqueue.db':
    import os
    os.makedirs(app.instance_path, exist_ok=True)
    db_path = os.path.join(app.instance_path, 'mabarqueue.db').replace('\\', '/')
    app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{db_path}"

# Initialize SQLAlchemy database instance with the Flask app
db.init_app(app)

# Initialize Flask-Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'streamer.login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Streamer, int(user_id))

# Import and register Blueprints
from routes.streamer import streamer_bp
from routes.customer import customer_bp

app.register_blueprint(streamer_bp)
app.register_blueprint(customer_bp)

# Create database tables and seed data safely (if not already existing) on startup
with app.app_context():
    db.create_all()
    # Hanya jalankan seeding jika tabel PaymentMethod kosong
    if not PaymentMethod.query.first():
        seed_payment_methods()

# Customer Landing Page
@app.route('/')
def index():
    return render_template('landing.html')

# Streamer queue rotation controller
@app.route('/streamer/next-match', methods=['POST'])
@login_required
def streamer_next_match():
    from algorithms.queue_engine import complete_current_match
    complete_current_match(current_user.id)
    flash('Antrean berhasil diputar ke sesi berikutnya!', 'success')
    return redirect(url_for('streamer.dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
