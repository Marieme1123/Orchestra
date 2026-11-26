DROP TABLE IF EXISTS achats, clics, ouvertures, envois, campagnes, clients CASCADE;

CREATE TABLE clients (
    id                SERIAL PRIMARY KEY,
    email             TEXT,                 -- pas UNIQUE : on veut détecter les doublons
    prenom            TEXT,
    nom               TEXT,
    ville             TEXT,
    date_naissance    DATE,
    date_inscription  TIMESTAMPTZ NOT NULL DEFAULT now(),
    optin_email       BOOLEAN NOT NULL DEFAULT false,   -- consentement RGPD
    canal_acquisition TEXT
);

CREATE TABLE campagnes (
    id         SERIAL PRIMARY KEY,
    nom        TEXT NOT NULL,
    canal      TEXT NOT NULL CHECK (canal IN ('email', 'sms', 'push')),
    objet      TEXT,
    segment    TEXT,
    date_envoi TIMESTAMPTZ NOT NULL
);

CREATE TABLE envois (
    id          BIGSERIAL PRIMARY KEY,
    campagne_id INT NOT NULL REFERENCES campagnes(id) ON DELETE CASCADE,
    client_id   INT NOT NULL REFERENCES clients(id)   ON DELETE CASCADE,
    date_envoi  TIMESTAMPTZ NOT NULL,
    statut      TEXT NOT NULL CHECK (statut IN ('delivre', 'rebond', 'spam')),
    UNIQUE (campagne_id, client_id)        -- un client reçoit une campagne une seule fois
);

CREATE TABLE ouvertures (
    id             BIGSERIAL PRIMARY KEY,
    envoi_id       BIGINT NOT NULL REFERENCES envois(id) ON DELETE CASCADE,
    date_ouverture TIMESTAMPTZ NOT NULL
);

CREATE TABLE clics (
    id        BIGSERIAL PRIMARY KEY,
    envoi_id  BIGINT NOT NULL REFERENCES envois(id) ON DELETE CASCADE,
    url       TEXT,
    date_clic TIMESTAMPTZ NOT NULL
);

CREATE TABLE achats (
    id          BIGSERIAL PRIMARY KEY,
    client_id   INT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    campagne_id INT REFERENCES campagnes(id) ON DELETE SET NULL,  -- NULL = achat hors campagne
    montant     NUMERIC(10,2) NOT NULL CHECK (montant >= 0),
    date_achat  TIMESTAMPTZ NOT NULL
);

-- Index sur les clés étrangères pour accélérer les jointures
CREATE INDEX idx_envois_campagne  ON envois(campagne_id);
CREATE INDEX idx_envois_client    ON envois(client_id);
CREATE INDEX idx_ouvertures_envoi ON ouvertures(envoi_id);
CREATE INDEX idx_clics_envoi      ON clics(envoi_id);
CREATE INDEX idx_achats_client    ON achats(client_id);
CREATE INDEX idx_achats_campagne  ON achats(campagne_id);
CREATE INDEX idx_clients_email    ON clients(lower(email));