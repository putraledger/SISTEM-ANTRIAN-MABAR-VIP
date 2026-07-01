from datetime import datetime
from app import db
from models.database_models import Order

def get_next_players(streamer_id):
    """
    Mengambil pelanggan dari tabel Order milik streamer tertentu yang berstatus 'waiting'
    dan memiliki remaining_match > 0 untuk mengisi slot permainan yang kosong (maksimal 4 slot aktif).
    
    Satu sesi match hanya boleh diisi maksimal 4 pelanggan aktif (status 'playing' dan 'ready_check' digabungkan).
    
    Urutan penarikan (Priority Queue + FIFO):
    1. priority terkecil dahulu (Fast Track = 1, Reguler = 2)
    2. queue_time paling awal (FIFO)
    """
    # Hitung jumlah pemain yang saat ini sedang aktif bermain atau sedang ready check
    active_count = db.session.execute(
        db.select(db.func.count(Order.id))
        .filter_by(streamer_id=streamer_id)
        .filter(Order.status.in_(['playing', 'ready_check']))
    ).scalar() or 0
    
    # Hitung slot sisa yang tersedia (maksimal 4)
    slots_needed = 4 - active_count
    if slots_needed <= 0:
        return []
        
    orders = db.session.execute(
        db.select(Order)
        .filter_by(streamer_id=streamer_id, status='waiting')
        .filter(Order.remaining_match > 0)
        .order_by(Order.priority.asc(), Order.queue_time.asc())
        .limit(slots_needed)
    ).scalars().all()
    
    now = datetime.utcnow()
    for order in orders:
        order.status = 'ready_check'
        order.ready_check_at = now
        
    db.session.commit()
    return orders


def check_in_order(order_id):
    """
    Mengubah status pelanggan dari 'ready_check' menjadi 'playing' 
    setelah mereka mengonfirmasi siap main.
    """
    order = db.session.get(Order, order_id)
    if order and order.status == 'ready_check':
        order.status = 'playing'
        db.session.commit()
        return True
    return False


def skip_order(order_id):
    """
    Menangani pelanggan yang tidak check-in (Timeout). 
    Tambahkan skip_count sebanyak 1.
    - Jika skip_count < 2: status kembali 'waiting', queue_time = sekarang (masuk antrean belakang)
    - Jika skip_count >= 2: status otomatis 'paused', paused_at = sekarang
    """
    order = db.session.get(Order, order_id)
    if order and order.status == 'ready_check':
        order.skip_count += 1
        now = datetime.utcnow()
        if order.skip_count < 2:
            order.status = 'waiting'
            order.queue_time = now
        else:
            order.status = 'paused'
            order.paused_at = now
            
        db.session.commit()
        return order
    return None


def complete_current_match(streamer_id):
    """
    Logika Round Robin:
    - Ambil semua pelanggan dari streamer tersebut yang statusnya sedang 'playing'.
    - Kurangi remaining_match mereka masing-masing sebanyak 1.
    - Jika remaining_match <= 0: status menjadi 'finished'.
    - Jika remaining_match > 0: status kembali 'waiting', queue_time = sekarang (antrean belakang)
    
    Setelah selesai memperbarui, panggil fungsi get_next_players() untuk mengisi slot berikutnya.
    """
    playing_orders = db.session.execute(
        db.select(Order)
        .filter_by(streamer_id=streamer_id, status='playing')
    ).scalars().all()
    
    now = datetime.utcnow()
    for order in playing_orders:
        order.remaining_match -= 1
        if order.remaining_match <= 0:
            order.status = 'finished'
        else:
            order.status = 'waiting'
            order.queue_time = now
            
    db.session.commit()
    
    # Otomatis panggil slot antrean berikutnya
    next_players = get_next_players(streamer_id)
    return list(playing_orders), next_players


def pause_order(order_id):
    """
    Mengubah status dari 'waiting'/'ready_check' menjadi 'paused' 
    dan mencatat paused_at.
    """
    order = db.session.get(Order, order_id)
    if order and order.status in ['waiting', 'ready_check']:
        order.status = 'paused'
        order.paused_at = datetime.utcnow()
        db.session.commit()
        return order
    return None


def resume_order(order_id):
    """
    Mengubah status 'paused' kembali menjadi 'waiting', 
    me-reset skip_count ke 0, dan memperbarui queue_time ke sekarang.
    """
    order = db.session.get(Order, order_id)
    if order and order.status == 'paused':
        order.status = 'waiting'
        order.skip_count = 0
        order.queue_time = datetime.utcnow()
        db.session.commit()
        return order
    return None
