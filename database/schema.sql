-- AirGuard 2.0 database design from Database_Design_3.5.docx
-- Run with MySQL 8.0. Database and tables are safe to create repeatedly.
CREATE DATABASE IF NOT EXISTS airguard
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
USE airguard;

CREATE TABLE IF NOT EXISTS users (
    user_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    password VARCHAR(255) NOT NULL COMMENT 'Werkzeug password hash; never store plaintext',
    role ENUM('citizen', 'admin') NOT NULL DEFAULT 'citizen',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS air_quality_data (
    record_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    location VARCHAR(100) NOT NULL,
    pm25 FLOAT NOT NULL,
    pm10 FLOAT NULL,
    temperature FLOAT NULL,
    humidity FLOAT NULL,
    wind_speed FLOAT NULL,
    source VARCHAR(50) NOT NULL COMMENT 'CPCB, OpenAQ, Open-Meteo, or clearly labeled Sample',
    recorded_at DATETIME NOT NULL,
    PRIMARY KEY (record_id),
    KEY idx_air_location_time (location, recorded_at),
    KEY idx_air_source_time (source, recorded_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS predictions (
    prediction_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    location VARCHAR(100) NOT NULL,
    model_used VARCHAR(50) NOT NULL,
    predicted_pm25 FLOAT NOT NULL,
    prediction_for DATETIME NOT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (prediction_id),
    KEY idx_prediction_location_time (location, prediction_for),
    KEY idx_prediction_generated (generated_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS complaints (
    complaint_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id INT UNSIGNED NOT NULL,
    complaint_type VARCHAR(50) NOT NULL,
    description TEXT NOT NULL,
    location VARCHAR(150) NOT NULL,
    photo_path VARCHAR(255) NULL,
    status ENUM('Pending', 'In Progress', 'Resolved') NOT NULL DEFAULT 'Pending',
    action_taken TEXT NULL,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (complaint_id),
    KEY idx_complaints_user_date (user_id, submitted_at),
    KEY idx_complaints_status_date (status, submitted_at),
    CONSTRAINT fk_complaints_user FOREIGN KEY (user_id)
      REFERENCES users (user_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;
