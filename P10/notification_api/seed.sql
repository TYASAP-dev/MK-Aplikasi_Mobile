-- =====================================================================
--  Data contoh (OPSIONAL) — agar web admin tidak kosong & bisa latihan
--  filter/pencarian sebelum ada mahasiswa yang login dari aplikasi.
--  User contoh ini TIDAK punya akun Firebase & device, jadi notifikasi
--  untuk mereka hanya masuk ke database (tidak ada push ke HP).
-- =====================================================================
USE kampus_notif;

INSERT IGNORE INTO users (firebase_uid, email, name, nim, prodi, angkatan, phone, role) VALUES
    ('seed-uid-001', 'budi@kampus.ac.id',  'Budi Santoso',   '2301001', 'Teknik Informatika', 2023, '081200000001', 'mahasiswa'),
    ('seed-uid-002', 'sari@kampus.ac.id',  'Sari Dewi',      '2301002', 'Teknik Informatika', 2023, '081200000002', 'mahasiswa'),
    ('seed-uid-003', 'andi@kampus.ac.id',  'Andi Wijaya',    '2202015', 'Sistem Informasi',   2022, '081200000003', 'mahasiswa'),
    ('seed-uid-004', 'rina@kampus.ac.id',  'Rina Lestari',   '2202016', 'Sistem Informasi',   2022, NULL,           'mahasiswa'),
    ('seed-uid-005', 'dosen@kampus.ac.id', 'Dr. Hendra',     NULL,      'Teknik Informatika', NULL, '081200000099', 'dosen');
