import unittest
from datetime import datetime, timedelta
from app import app, db
from models.database_models import Streamer, Order
from algorithms.queue_engine import (
    get_next_players, check_in_order, skip_order,
    complete_current_match, pause_order, resume_order
)

class TestQueueEngine(unittest.TestCase):
    def setUp(self):
        # Gunakan database SQLite in-memory untuk pengujian agar tidak merusak database utama
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['TESTING'] = True
        
        # Buat context aplikasi
        self.app_context = app.app_context()
        self.app_context.push()
        
        # Buat seluruh tabel baru
        db.create_all()
        
        # Buat data awal streamer untuk testing
        self.streamer = Streamer(
            name="Streamer Uji",
            username="streamer_uji",
            password_hash="hashed_password",
            regular_price=10000.0,
            fast_track_price=25000.0
        )
        db.session.add(self.streamer)
        db.session.commit()
        self.streamer_id = self.streamer.id

    def tearDown(self):
        # Bersihkan session dan drop database testing
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_priority_queue(self):
        """
        1. Test Priority Queue:
        Pastikan pelanggan dengan layanan 'fast_track' (Priority 1) selalu
        dipanggil lebih dahulu oleh get_next_players() dibanding regular (Priority 2)
        meskipun regular masuk lebih awal.
        """
        # Regular masuk lebih dahulu (15 menit lalu)
        reg_order = Order(
            streamer_id=self.streamer_id,
            booking_code="REG01",
            customer_name="Pelanggan Regular",
            game_id="MLBB",
            nickname_game="RegNick",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            total_price=10000.0,
            status="waiting",
            queue_time=datetime.utcnow() - timedelta(minutes=15)
        )
        
        # Fast Track masuk belakangan (5 menit lalu)
        ft_order = Order(
            streamer_id=self.streamer_id,
            booking_code="FT01",
            customer_name="Pelanggan Fast Track",
            game_id="MLBB",
            nickname_game="FastNick",
            service_type="fast_track",
            priority=1,
            total_match=1,
            remaining_match=1,
            price_per_match=25000.0,
            total_price=25000.0,
            status="waiting",
            queue_time=datetime.utcnow() - timedelta(minutes=5)
        )
        
        db.session.add_all([reg_order, ft_order])
        db.session.commit()
        
        # Ambil pemain berikutnya
        next_players = get_next_players(self.streamer_id)
        
        # Pemain pertama yang terpilih haruslah Fast Track (karena prioritas 1 < 2)
        self.assertEqual(len(next_players), 2)
        self.assertEqual(next_players[0].booking_code, "FT01")
        self.assertEqual(next_players[1].booking_code, "REG01")

    def test_fifo_queue(self):
        """
        2. Test FIFO Queue:
        Pastikan jika tingkat prioritasnya sama, pelanggan dengan
        queue_time lebih awal yang akan dipanggil duluan.
        """
        # Reguler 1 masuk 20 menit yang lalu
        reg1 = Order(
            streamer_id=self.streamer_id,
            booking_code="REG01",
            customer_name="Regular 1",
            game_id="MLBB",
            nickname_game="Reg1",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            status="waiting",
            queue_time=datetime.utcnow() - timedelta(minutes=20)
        )
        
        # Reguler 2 masuk 10 menit yang lalu
        reg2 = Order(
            streamer_id=self.streamer_id,
            booking_code="REG02",
            customer_name="Regular 2",
            game_id="MLBB",
            nickname_game="Reg2",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            status="waiting",
            queue_time=datetime.utcnow() - timedelta(minutes=10)
        )
        
        db.session.add_all([reg1, reg2])
        db.session.commit()
        
        next_players = get_next_players(self.streamer_id)
        
        # Regular 1 (earlier queue_time) harus dipanggil lebih dulu dibanding Regular 2
        self.assertEqual(next_players[0].booking_code, "REG01")
        self.assertEqual(next_players[1].booking_code, "REG02")

    def test_max_slots(self):
        """
        3. Test Max Slots:
        Pastikan fungsi get_next_players() hanya mengambil maksimal 4 pelanggan,
        meskipun ada 6 pelanggan di antrean 'waiting'.
        """
        orders = []
        for i in range(6):
            o = Order(
                streamer_id=self.streamer_id,
                booking_code=f"REG0{i}",
                customer_name=f"Pelanggan {i}",
                game_id="MLBB",
                nickname_game=f"Nick{i}",
                service_type="regular",
                priority=2,
                total_match=1,
                remaining_match=1,
                price_per_match=10000.0,
                status="waiting",
                queue_time=datetime.utcnow() - timedelta(minutes=i)
            )
            orders.append(o)
            
        db.session.add_all(orders)
        db.session.commit()
        
        next_players = get_next_players(self.streamer_id)
        
        # Harus mengembalikan tepat 4 pelanggan
        self.assertEqual(len(next_players), 4)

    def test_round_robin_next_match(self):
        """
        4. Test Round Robin (Next Match):
        Pastikan complete_current_match() mengurangi remaining_match sebesar 1.
        - Jika sisa match masih > 0, status menjadi 'waiting' lalu dipromosikan kembali ke 'ready_check' 
          saat pengisian slot otomatis get_next_players() dijalankan.
        - Jika sisa match = 0, status harus menjadi 'finished'.
        """
        # Order 1: sisa 2 match, sedang bermain
        order1 = Order(
            streamer_id=self.streamer_id,
            booking_code="ORD01",
            customer_name="Pemain 1",
            game_id="MLBB",
            nickname_game="Nick1",
            service_type="regular",
            priority=2,
            total_match=2,
            remaining_match=2,
            price_per_match=10000.0,
            status="playing"
        )
        
        # Order 2: sisa 1 match, sedang bermain
        order2 = Order(
            streamer_id=self.streamer_id,
            booking_code="ORD02",
            customer_name="Pemain 2",
            game_id="MLBB",
            nickname_game="Nick2",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            status="playing"
        )
        
        db.session.add_all([order1, order2])
        db.session.commit()
        
        completed, new_ready = complete_current_match(self.streamer_id)
        
        # Muat ulang data dari database
        db.session.refresh(order1)
        db.session.refresh(order2)
        
        # Order 1: sisa match dikurangi 1 menjadi 1. Karena > 0, ia dimasukkan ke waiting antrean belakang.
        # Dan karena complete_current_match memanggil get_next_players(), ia otomatis terpilih lagi
        # menjadi 'ready_check' karena dia satu-satunya yang waiting.
        self.assertEqual(order1.remaining_match, 1)
        self.assertEqual(order1.status, "ready_check")
        
        # Order 2: sisa match dikurangi 1 menjadi 0. Status harus 'finished'.
        self.assertEqual(order2.remaining_match, 0)
        self.assertEqual(order2.status, "finished")

    def test_timeout_handling_auto_pause(self):
        """
        5. Test Timeout Handling (Auto-Pause):
        Pastikan skip_order() menambah skip_count.
        - Skip pertama kali: status kembali menjadi 'waiting'.
        - Skip kedua kali (skip_count >= 2): status otomatis menjadi 'paused'.
        """
        order = Order(
            streamer_id=self.streamer_id,
            booking_code="ORD01",
            customer_name="Pemain Timeout",
            game_id="MLBB",
            nickname_game="Nick",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            status="ready_check",
            skip_count=0
        )
        db.session.add(order)
        db.session.commit()
        
        # Skip ke-1
        updated_order = skip_order(order.id)
        self.assertEqual(updated_order.skip_count, 1)
        self.assertEqual(updated_order.status, "waiting")
        
        # Ubah status kembali ke ready_check untuk mensimulasikan pemanggilan berikutnya
        updated_order.status = "ready_check"
        db.session.commit()
        
        # Skip ke-2
        updated_order_again = skip_order(order.id)
        self.assertEqual(updated_order_again.skip_count, 2)
        self.assertEqual(updated_order_again.status, "paused")
        self.assertIsNotNone(updated_order_again.paused_at)

    def test_pause_and_resume(self):
        """
        6. Test Pause & Resume:
        - pause_order() mengubah status menjadi 'paused' dan mencatat paused_at.
        - Pelanggan dengan status 'paused' tidak akan ditarik oleh get_next_players().
        - resume_order() mengembalikan status ke 'waiting', me-reset skip_count,
          dan menaruhnya ke urutan belakang (queue_time = sekarang).
        """
        order = Order(
            streamer_id=self.streamer_id,
            booking_code="ORD01",
            customer_name="Pemain Pause",
            game_id="MLBB",
            nickname_game="Nick",
            service_type="regular",
            priority=2,
            total_match=1,
            remaining_match=1,
            price_per_match=10000.0,
            status="waiting",
            queue_time=datetime.utcnow() - timedelta(minutes=10)
        )
        db.session.add(order)
        db.session.commit()
        
        # Pause Order
        paused = pause_order(order.id)
        self.assertEqual(paused.status, "paused")
        self.assertIsNotNone(paused.paused_at)
        
        # Pastikan tidak terpilih saat dipanggil
        next_players = get_next_players(self.streamer_id)
        self.assertEqual(len(next_players), 0)
        
        # Resume Order
        resumed = resume_order(order.id)
        self.assertEqual(resumed.status, "waiting")
        self.assertEqual(resumed.skip_count, 0)
        # Selisih waktu queue_time dengan sekarang haruslah sangat kecil (karena baru diperbarui)
        time_diff = datetime.utcnow() - resumed.queue_time
        self.assertTrue(time_diff.total_seconds() < 5)

    def test_update_prices_route(self):
        """
        Test Streamer price update route:
        POST /streamer/update-prices
        """
        # Create a test client
        client = app.test_client()
        
        # Update streamer password to a valid hash
        from werkzeug.security import generate_password_hash
        self.streamer.password_hash = generate_password_hash("password_123")
        db.session.commit()
        
        # Login
        response = client.post('/streamer/login', data={
            'username': 'streamer_uji',
            'password': 'password_123'
        }, follow_redirects=True)
        
        self.assertIn(b"Login berhasil!", response.data)
        
        # Post to update-prices with valid data
        response = client.post('/streamer/update-prices', data={
            'regular_price': 15000,
            'fast_track_price': 30000
        }, follow_redirects=True)
        
        self.assertIn(b"Harga layanan berhasil diperbarui!", response.data)
        updated_streamer = Streamer.query.get(self.streamer_id)
        self.assertEqual(updated_streamer.regular_price, 15000)
        self.assertEqual(updated_streamer.fast_track_price, 30000)
        
        # Test validation: negative price
        response = client.post('/streamer/update-prices', data={
            'regular_price': -5000,
            'fast_track_price': 30000
        }, follow_redirects=True)
        self.assertIn(b"Harga tidak boleh negatif!", response.data)
        
        # Test validation: non-integer / empty
        response = client.post('/streamer/update-prices', data={
            'regular_price': 'abc',
            'fast_track_price': 30000
        }, follow_redirects=True)
        self.assertIn(b"Harga harus berupa angka!", response.data)


if __name__ == '__main__':
    unittest.main()
