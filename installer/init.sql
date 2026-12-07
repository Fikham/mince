-- Mince DB schema v1 (porting dari cariloci_db Min C @Tree)
-- Prinsip: backend = satu-satunya penulis data. Directus hanya baca via grants.

CREATE DATABASE IF NOT EXISTS mince_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE mince_db;

-- Pencaker (1 visitor = 1 row)
CREATE TABLE IF NOT EXISTS profiles (
  user_id     VARCHAR(64) PRIMARY KEY,
  name        VARCHAR(100) DEFAULT 'Anonim',
  age         INT NULL,
  region      VARCHAR(100) NULL,
  education   VARCHAR(50) NULL,
  ip          VARCHAR(64) NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Sesi chat (1 visitor bisa banyak sesi lintas hari)
CREATE TABLE IF NOT EXISTS sessions (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  session_id  VARCHAR(64) NOT NULL,
  user_id     VARCHAR(64) NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES profiles(user_id),
  INDEX idx_user (user_id), INDEX idx_sid (session_id)
) ENGINE=InnoDB;

-- Semua pesan (chat + bot)
CREATE TABLE IF NOT EXISTS chat_history (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  session_id  VARCHAR(64) NOT NULL,
  role        ENUM('user','bot') NOT NULL,
  content     TEXT NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  imported_from VARCHAR(30) NULL,
  INDEX idx_sid (session_id), INDEX idx_created (created_at)
) ENGINE=InnoDB;

-- Kuota loker 3x/hari/user (ANGKA KERAS — lihat RULES.md poin 3)
CREATE TABLE IF NOT EXISTS quota_loker (
  user_key    VARCHAR(64) PRIMARY KEY,
  usage_date  DATE NOT NULL,
  used        INT DEFAULT 0
) ENGINE=InnoDB;

-- Laporan bubble (three-dots → Report)
CREATE TABLE IF NOT EXISTS chat_reports (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  session_id  VARCHAR(64) NOT NULL,
  message_id  BIGINT NULL,
  snippet     TEXT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- User akun panel/DB dibuat di installer via .env, BUKAN seed di sini.
-- Grants: directus_user → ALL on mince_db.* ; mince_backend → ALL on mince_db.*
