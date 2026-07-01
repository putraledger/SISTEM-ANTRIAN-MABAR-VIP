import random
import string
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from models.database_models import db, Streamer, Order, PaymentMethod, Payment

customer_bp = Blueprint('customer', __name__)

def generate_booking_code():
    """Membuat booking code unik dengan format MQ-2026-XXXXX"""
    random_suffix = ''.join(random.choices(string.digits, k=5))
    while True:
        code = f"MQ-2026-{random_suffix}"
        existing = Order.query.filter_by(booking_code=code).first()
        if not existing:
            return code
        random_suffix = ''.join(random.choices(string.digits, k=5))


@customer_bp.route('/customer/login', methods=['POST'])
def customer_login():
    game_id = request.form.get('game_id')
    if not game_id:
        flash('Harap masukkan Game ID Anda.', 'danger')
        return redirect(url_for('index'))
        
    # Cari order milik game_id tersebut yang statusnya BUKAN 'finished' atau 'cancelled'
    order = Order.query.filter(
        Order.game_id == game_id,
        Order.status != 'finished',
        Order.status != 'cancelled'
    ).first()
    
    if order:
        return redirect(url_for('customer.tracking', booking_code=order.booking_code))
    else:
        flash('Game ID tidak memiliki antrean aktif saat ini.', 'danger')
        return redirect(url_for('index'))


@customer_bp.route('/search', methods=['GET'])
def search():
    query = request.args.get('q', '')
    if query:
        # Cari berdasarkan nama streamer (case-insensitive search)
        streamers = Streamer.query.filter(Streamer.name.like(f"%{query}%")).all()
    else:
        streamers = Streamer.query.all()
    return render_template('search.html', streamers=streamers, query=query)


@customer_bp.route('/streamer/<int:streamer_id>/order', methods=['GET', 'POST'])
def order(streamer_id):
    streamer = db.session.get(Streamer, streamer_id)
    if not streamer:
        flash('Streamer tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    if request.method == 'POST':
        customer_name = request.form.get('customer_name')
        game_id = request.form.get('game_id')
        nickname_game = request.form.get('nickname_game')
        service_type = request.form.get('service_type')  # 'regular' atau 'fast_track'
        total_match = request.form.get('total_match', type=int)
        
        # Validasi Form
        if not customer_name or not game_id or not nickname_game or not service_type or not total_match:
            flash('Semua kolom form wajib diisi!', 'danger')
            return render_template('order_form.html', streamer=streamer)
            
        if total_match < 1 or total_match > 10:
            flash('Jumlah match harus bernilai antara 1 sampai 10.', 'danger')
            return render_template('order_form.html', streamer=streamer)
            
        # Kalkulasi Harga & Prioritas
        price_per_match = streamer.fast_track_price if service_type == 'fast_track' else streamer.regular_price
        total_price = price_per_match * total_match
        priority = 1 if service_type == 'fast_track' else 2
        
        booking_code = generate_booking_code()
        
        new_order = Order(
            streamer_id=streamer.id,
            booking_code=booking_code,
            customer_name=customer_name,
            game_id=game_id,
            nickname_game=nickname_game,
            service_type=service_type,
            priority=priority,
            total_match=total_match,
            remaining_match=total_match,
            price_per_match=price_per_match,
            total_price=total_price,
            status='pending_payment',
            skip_count=0
        )
        db.session.add(new_order)
        db.session.commit()
        
        return redirect(url_for('customer.payment', booking_code=booking_code))
        
    return render_template('order_form.html', streamer=streamer)


@customer_bp.route('/payment/<booking_code>', methods=['GET', 'POST'])
def payment(booking_code):
    order = Order.query.filter_by(booking_code=booking_code).first()
    if not order:
        flash('Pemesanan tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    # Ambil metode pembayaran aktif
    payment_methods = PaymentMethod.query.filter_by(is_active=True).all()
    
    if request.method == 'POST':
        payment_method_id = request.form.get('payment_method_id')
        if not payment_method_id:
            flash('Harap pilih metode pembayaran.', 'danger')
            return render_template('payment.html', order=order, payment_methods=payment_methods)
            
        # Buat transaksi simulasi pembayaran sukses
        new_payment = Payment(
            order_id=order.id,
            payment_method_id=int(payment_method_id),
            amount=order.total_price,
            status='success',
            paid_at=datetime.utcnow()
        )
        db.session.add(new_payment)
        
        # Update status antrean order
        order.status = 'waiting'
        order.queue_time = datetime.utcnow()
        db.session.commit()
        
        flash('Pembayaran berhasil! Anda telah masuk antrean.', 'success')
        return redirect(url_for('customer.tracking', booking_code=booking_code))
        
    return render_template('payment.html', order=order, payment_methods=payment_methods)


@customer_bp.route('/tracking/<booking_code>')
def tracking(booking_code):
    order = Order.query.filter_by(booking_code=booking_code).first()
    if not order:
        flash('Pemesanan tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    position = 0
    est_time = 0
    
    # Hitung posisi antrean jika statusnya waiting atau ready_check
    if order.status in ['waiting', 'ready_check']:
        # Menghitung antrean yang memiliki priority lebih kecil (fast track)
        # atau priority sama namun queue_time lebih lama (FIFO)
        queue_before = Order.query.filter(
            Order.streamer_id == order.streamer_id,
            Order.status.in_(['waiting', 'ready_check'])
        ).filter(
            (Order.priority < order.priority) | 
            ((Order.priority == order.priority) & (Order.queue_time < order.queue_time))
        ).count()
        position = queue_before + 1
        est_time = position * 15  # Estimasi 15 menit per match
        
    return render_template('tracking.html', order=order, position=position, est_time=est_time)


@customer_bp.route('/customer/check-in/<booking_code>', methods=['POST'])
def check_in(booking_code):
    order = Order.query.filter_by(booking_code=booking_code).first()
    if not order:
        flash('Pemesanan tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    from algorithms.queue_engine import check_in_order
    if check_in_order(order.id):
        flash('Konfirmasi siap main berhasil! Status Anda sekarang Playing.', 'success')
    else:
        flash('Konfirmasi gagal. Status Anda harus dalam fase Ready Check.', 'danger')
        
    return redirect(url_for('customer.tracking', booking_code=booking_code))


@customer_bp.route('/customer/pause/<booking_code>', methods=['POST'])
def pause(booking_code):
    order = Order.query.filter_by(booking_code=booking_code).first()
    if not order:
        flash('Pemesanan tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    from algorithms.queue_engine import pause_order
    if pause_order(order.id):
        flash('Antrean Anda berhasil ditangguhkan (Paused).', 'warning')
    else:
        flash('Gagal menangguhkan antrean.', 'danger')
        
    return redirect(url_for('customer.tracking', booking_code=booking_code))


@customer_bp.route('/customer/resume/<booking_code>', methods=['POST'])
def resume(booking_code):
    order = Order.query.filter_by(booking_code=booking_code).first()
    if not order:
        flash('Pemesanan tidak ditemukan.', 'danger')
        return redirect(url_for('customer.search'))
        
    from algorithms.queue_engine import resume_order
    if resume_order(order.id):
        flash('Antrean Anda dilanjutkan. Anda masuk ke urutan belakang.', 'success')
    else:
        flash('Gagal melanjutkan antrean.', 'danger')
        
    return redirect(url_for('customer.tracking', booking_code=booking_code))

