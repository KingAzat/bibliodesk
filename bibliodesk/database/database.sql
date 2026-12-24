-- BiblioDesk - Script de création de la base de données MySQL
-- Base de données : bibliotheque_db

CREATE DATABASE IF NOT EXISTS bibliotheque_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE bibliotheque_db;

-- Table des utilisateurs (étudiants et administrateurs)
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    identifiant VARCHAR(80) NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    matricule VARCHAR(50) NULL UNIQUE,
    telephone VARCHAR(30) NULL,
    mot_de_passe VARCHAR(255) NOT NULL,
    role ENUM('super_admin', 'admin', 'etudiant') NOT NULL DEFAULT 'etudiant',
    statut ENUM('actif', 'inactif') NOT NULL DEFAULT 'actif',
    photo VARCHAR(255) NULL,
    date_creation DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_utilisateurs_role (role),
    INDEX idx_utilisateurs_statut (statut),
    INDEX idx_utilisateurs_nom_prenom (nom, prenom)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table des catégories de livres
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nom VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NULL,
    INDEX idx_categories_nom (nom)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table des livres
CREATE TABLE IF NOT EXISTS livres (
    id INT AUTO_INCREMENT PRIMARY KEY,
    isbn VARCHAR(30) NULL UNIQUE,
    titre VARCHAR(200) NOT NULL,
    auteur VARCHAR(150) NOT NULL,
    editeur VARCHAR(150) NULL,
    categorie_id INT NOT NULL,
    annee_publication INT NULL,
    description TEXT NULL,
    quantite_totale INT NOT NULL DEFAULT 1,
    quantite_disponible INT NOT NULL DEFAULT 1,
    date_ajout DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_livres_categorie
        FOREIGN KEY (categorie_id) REFERENCES categories(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_livres_qte_totale CHECK (quantite_totale > 0),
    CONSTRAINT chk_livres_qte_dispo CHECK (quantite_disponible >= 0 AND quantite_disponible <= quantite_totale),
    INDEX idx_livres_titre (titre),
    INDEX idx_livres_auteur (auteur),
    INDEX idx_livres_categorie (categorie_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table des locations (emprunts et retours)
CREATE TABLE IF NOT EXISTS locations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    utilisateur_id INT NOT NULL,
    livre_id INT NOT NULL,
    date_emprunt DATE NOT NULL,
    date_retour_prevue DATE NOT NULL,
    date_retour_effective DATE NULL,
    statut ENUM('en_cours', 'retourne', 'en_retard') NOT NULL DEFAULT 'en_cours',
    CONSTRAINT fk_locations_utilisateur
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_locations_livre
        FOREIGN KEY (livre_id) REFERENCES livres(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_locations_dates CHECK (date_retour_prevue >= date_emprunt),
    INDEX idx_locations_statut (statut),
    INDEX idx_locations_date_emprunt (date_emprunt),
    INDEX idx_locations_date_prevue (date_retour_prevue),
    INDEX idx_locations_utilisateur (utilisateur_id),
    INDEX idx_locations_livre (livre_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table des réservations / demandes d'emprunt
CREATE TABLE IF NOT EXISTS reservations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    utilisateur_id INT NOT NULL,
    livre_id INT NOT NULL,
    date_reservation DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    date_expiration DATE NOT NULL,
    statut ENUM('en_attente', 'validee', 'annulee', 'expiree', 'convertie') NOT NULL DEFAULT 'en_attente',
    notes VARCHAR(255) NULL,
    CONSTRAINT fk_reservations_utilisateur
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_reservations_livre
        FOREIGN KEY (livre_id) REFERENCES livres(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_reservations_statut (statut),
    INDEX idx_reservations_utilisateur (utilisateur_id),
    INDEX idx_reservations_livre (livre_id),
    INDEX idx_reservations_expiration (date_expiration)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Journal d'audit des actions sensibles
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    utilisateur_id INT NULL,
    utilisateur_nom VARCHAR(160) NOT NULL,
    action VARCHAR(40) NOT NULL,
    entite VARCHAR(60) NOT NULL,
    details VARCHAR(500) NULL,
    date_action DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_utilisateur
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_audit_action (action),
    INDEX idx_audit_entite (entite),
    INDEX idx_audit_date (date_action)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table de configuration métier et identité de la bibliothèque
CREATE TABLE IF NOT EXISTS parametres (
    cle VARCHAR(50) PRIMARY KEY,
    valeur VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO parametres (cle, valeur) VALUES
    ('duree_emprunt_jours', '14'),
    ('max_emprunts_etudiant', '5'),
    ('duree_prolongation_jours', '7'),
    ('duree_reservation_jours', '3'),
    ('nom_bibliotheque', 'Bibliothèque Universitaire BiblioDesk'),
    ('email_contact', 'contact@bibliodesk.com'),
    ('telephone_contact', '+226 25 00 00 00'),
    ('adresse_bibliotheque', 'Ouagadougou, Burkina Faso');
