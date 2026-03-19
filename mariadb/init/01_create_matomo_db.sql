-- Matomo-Datenbank und Benutzer anlegen
-- Wird beim ersten Start von MariaDB automatisch ausgeführt
CREATE DATABASE IF NOT EXISTS matomo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'matomo'@'%' IDENTIFIED BY 'matomopass';
GRANT ALL PRIVILEGES ON matomo.* TO 'matomo'@'%';
FLUSH PRIVILEGES;
