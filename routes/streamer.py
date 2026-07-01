from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models.database_models import db, Streamer, Order

streamer_bp = Blueprint('streamer', __name__, url_prefix='/streamer')

@streamer_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('streamer.dashboard'))
        
    if request.method == 'POST':
        name = request.form.get('name')
        username = request.form.get('username')
        password = request.form.get('password')
        description = request.form.get('description')
        regular_price = request.form.get('regular_price', type=float, default=0.0)
        fast_track_price = request.form.get('fast_track_price', type=float, default=0.0)
        
        # Validasi input
        if not name or not username or not password:
            flash('Name, Username, dan Password wajib diisi!', 'danger')
            return render_template('register.html')
            
        # Periksa apakah username sudah terdaftar
        existing_streamer = Streamer.query.filter_by(username=username).first()
        if existing_streamer:
            flash('Username sudah digunakan. Silakan gunakan username lain.', 'danger')
            return render_template('register.html')
            
        # Hash password dan simpan ke database
        hashed_password = generate_password_hash(password)
        new_streamer = Streamer(
            name=name,
            username=username,
            password_hash=hashed_password,
            description=description,
            regular_price=regular_price,
            fast_track_price=fast_track_price
        )
        db.session.add(new_streamer)
        db.session.commit()
        
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('streamer.login'))
        
    return render_template('register.html')


@streamer_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('streamer.dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        streamer = Streamer.query.filter_by(username=username).first()
        if streamer and check_password_hash(streamer.password_hash, password):
            login_user(streamer)
            flash('Login berhasil!', 'success')
            return redirect(url_for('streamer.dashboard'))
        else:
            flash('Username atau password salah.', 'danger')
            
    return render_template('login.html')


@streamer_bp.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    # Mengambil antrean aktif milik streamer (status waiting, ready_check, playing, paused)
    # Diurutkan berdasarkan prioritas terkecil (Fast Track = 1, Regular = 2) dan FIFO (queue_time)
    orders = Order.query.filter_by(streamer_id=current_user.id).filter(
        Order.status.in_(['waiting', 'ready_check', 'playing', 'paused'])
    ).order_by(Order.priority.asc(), Order.queue_time.asc()).all()
    
    return render_template('dashboard.html', streamer=current_user, orders=orders)


@streamer_bp.route('/logout', methods=['GET'])
@login_required
def logout():
    logout_user()
    flash('Berhasil logout.', 'info')
    return redirect(url_for('index'))


@streamer_bp.route('/next-match', methods=['POST'])
@login_required
def next_match():
    from algorithms.queue_engine import complete_current_match
    complete_current_match(current_user.id)
    flash('Antrean berhasil diputar ke sesi berikutnya!', 'success')
    return redirect(url_for('streamer.dashboard'))


@streamer_bp.route('/skip/<int:order_id>', methods=['POST'])
@login_required
def skip(order_id):
    from algorithms.queue_engine import skip_order
    order = skip_order(order_id)
    if order:
        if order.status == 'paused':
            flash(f'Pelanggan {order.customer_name} telah dilewati 2 kali dan statusnya otomatis di-pause.', 'warning')
        else:
            flash(f'Pelanggan {order.customer_name} telah dilewati dan dikembalikan ke antrean belakang.', 'info')
    else:
        flash('Pelanggan tidak ditemukan atau statusnya bukan Ready Check.', 'danger')
    return redirect(url_for('streamer.dashboard'))


@streamer_bp.route('/update-prices', methods=['POST'])
@login_required
def update_prices():
    regular_price = request.form.get('regular_price', type=int)
    fast_track_price = request.form.get('fast_track_price', type=int)
    
    if regular_price is None or fast_track_price is None:
        flash('Harga harus berupa angka!', 'danger')
        return redirect(url_for('streamer.dashboard'))
        
    if regular_price < 0 or fast_track_price < 0:
        flash('Harga tidak boleh negatif!', 'danger')
        return redirect(url_for('streamer.dashboard'))
        
    current_user.regular_price = regular_price
    current_user.fast_track_price = fast_track_price
    db.session.commit()
    
    flash('Harga layanan berhasil diperbarui!', 'success')
    return redirect(url_for('streamer.dashboard'))
