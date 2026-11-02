-- VetSveikata duomenų bazės schema (SQLite)
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS reminders;
DROP TABLE IF EXISTS vaccinations;
DROP TABLE IF EXISTS health_records;
DROP TABLE IF EXISTS appointments;
DROP TABLE IF EXISTS weights;
DROP TABLE IF EXISTS pets;
DROP TABLE IF EXISTS vets;
DROP TABLE IF EXISTS clinics;
DROP TABLE IF EXISTS users;

-- Naudotojai: šeimininkai, veterinarai ir administratoriai
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    full_name     TEXT    NOT NULL,
    phone         TEXT,
    role          TEXT    NOT NULL CHECK (role IN ('owner', 'vet', 'admin')),
    active        INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Veterinarijos klinikos
CREATE TABLE clinics (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    address TEXT NOT NULL,
    phone   TEXT
);

-- Veterinarai: naudotojas su role 'vet', priskirtas klinikai
CREATE TABLE vets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE,
    clinic_id      INTEGER NOT NULL REFERENCES clinics (id),
    specialization TEXT
);

-- Augintiniai
CREATE TABLE pets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name       TEXT    NOT NULL,
    species    TEXT    NOT NULL,
    breed      TEXT,
    birth_date TEXT,
    microchip  TEXT UNIQUE,
    photo      TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Svorio matavimai (svorio kitimo grafikui)
CREATE TABLE weights (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id      INTEGER NOT NULL REFERENCES pets (id) ON DELETE CASCADE,
    measured_on TEXT    NOT NULL,
    weight_kg   REAL    NOT NULL CHECK (weight_kg > 0)
);

-- Vizitai pas veterinarą
CREATE TABLE appointments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id     INTEGER NOT NULL REFERENCES pets (id) ON DELETE CASCADE,
    vet_id     INTEGER NOT NULL REFERENCES vets (id),
    starts_at  TEXT    NOT NULL,              -- 'YYYY-MM-DD HH:MM'
    reason     TEXT,
    status     TEXT    NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled', 'done')),
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
-- Tas pats veterinaro laikas negali būti užimtas du kartus
CREATE UNIQUE INDEX one_booking_per_slot ON appointments (vet_id, starts_at) WHERE status <> 'cancelled';

-- E. sveikatos istorijos įrašai
CREATE TABLE health_records (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id         INTEGER NOT NULL REFERENCES pets (id) ON DELETE CASCADE,
    vet_id         INTEGER NOT NULL REFERENCES vets (id),
    appointment_id INTEGER REFERENCES appointments (id),
    record_date    TEXT    NOT NULL,
    description    TEXT    NOT NULL,
    diagnosis      TEXT,
    medications    TEXT,
    test_results   TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Vakcinacijos
CREATE TABLE vaccinations (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id   INTEGER NOT NULL REFERENCES pets (id) ON DELETE CASCADE,
    vet_id   INTEGER NOT NULL REFERENCES vets (id),
    name     TEXT    NOT NULL,
    given_on TEXT    NOT NULL,
    next_due TEXT
);

-- Priminimai: kiekvienas išsiųstas (arba į dėžutę įrašytas) laiškas
CREATE TABLE reminders (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind      TEXT    NOT NULL CHECK (kind IN ('vaccination', 'appointment')),
    ref_id    INTEGER NOT NULL,
    recipient TEXT    NOT NULL,
    subject   TEXT    NOT NULL,
    body      TEXT    NOT NULL,
    delivered INTEGER NOT NULL DEFAULT 0,      -- 1: išsiųsta per SMTP, 0: įrašyta į laiškų dėžutę
    sent_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (kind, ref_id)
);
