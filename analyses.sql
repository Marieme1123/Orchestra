-- name: Performance des campagnes
-- Taux calculés sur les envois délivrés ; conversion = achats liés / délivrés
WITH stats AS (
    SELECT
        c.id,
        c.nom,
        c.canal,
        COUNT(e.id)                                        AS envoyes,
        COUNT(e.id) FILTER (WHERE e.statut = 'delivre')    AS delivres,
        COUNT(DISTINCT o.envoi_id)                         AS ouverts,
        COUNT(DISTINCT k.envoi_id)                         AS cliques
    FROM campagnes c
    LEFT JOIN envois e     ON e.campagne_id = c.id
    LEFT JOIN ouvertures o ON o.envoi_id = e.id
    LEFT JOIN clics k      ON k.envoi_id = e.id
    GROUP BY c.id, c.nom, c.canal
),
ventes AS (
    SELECT campagne_id, COUNT(*) AS achats, SUM(montant) AS ca
    FROM achats
    WHERE campagne_id IS NOT NULL
    GROUP BY campagne_id
)
SELECT
    s.nom,
    s.canal,
    s.envoyes,
    ROUND(100.0 * s.ouverts / NULLIF(s.delivres, 0), 1)          AS taux_ouverture,
    ROUND(100.0 * s.cliques / NULLIF(s.delivres, 0), 1)          AS taux_clic,
    COALESCE(v.achats, 0)                                         AS achats,
    ROUND(100.0 * COALESCE(v.achats, 0) / NULLIF(s.delivres, 0), 2) AS taux_conversion,
    COALESCE(v.ca, 0)                                             AS chiffre_affaires
FROM stats s
LEFT JOIN ventes v ON v.campagne_id = s.id
ORDER BY chiffre_affaires DESC;

-- name: Qualité des données clients
SELECT 'Emails invalides ou vides' AS controle,
       COUNT(*) AS nb
FROM clients
WHERE email IS NULL OR email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'
UNION ALL
SELECT 'Clients en doublon (même email normalisé)',
       COALESCE(SUM(nb - 1), 0)
FROM (
    SELECT COUNT(*) AS nb
    FROM clients
    WHERE email IS NOT NULL AND TRIM(email) <> ''
    GROUP BY LOWER(TRIM(email))
    HAVING COUNT(*) > 1
) d
UNION ALL
SELECT 'Villes manquantes', COUNT(*) FROM clients WHERE ville IS NULL
UNION ALL
SELECT 'Dates de naissance dans le futur', COUNT(*) FROM clients WHERE date_naissance > CURRENT_DATE;

-- name: Contrôle RGPD : envois sans consentement
SELECT c.nom AS campagne,
       COUNT(*) AS envois_sans_optin
FROM envois e
JOIN clients   cl ON cl.id = e.client_id
JOIN campagnes c  ON c.id  = e.campagne_id
WHERE c.canal = 'email' AND NOT cl.optin_email
GROUP BY c.nom
ORDER BY envois_sans_optin DESC;

-- name: Performance par canal d'acquisition
SELECT cl.canal_acquisition,
       COUNT(DISTINCT cl.id)                         AS clients,
       COUNT(a.id)                                   AS achats,
       COALESCE(SUM(a.montant), 0)                   AS chiffre_affaires,
       ROUND(COALESCE(SUM(a.montant), 0) / COUNT(DISTINCT cl.id), 2) AS ca_par_client
FROM clients cl
LEFT JOIN achats a ON a.client_id = cl.id
GROUP BY cl.canal_acquisition
ORDER BY ca_par_client DESC;

-- name: Top 10 clients par chiffre d'affaires
SELECT cl.id,
       cl.prenom || ' ' || cl.nom AS client,
       cl.ville,
       COUNT(a.id)                AS achats,
       SUM(a.montant)             AS total_depense,
       MAX(a.date_achat)::date    AS dernier_achat
FROM clients cl
JOIN achats a ON a.client_id = cl.id
GROUP BY cl.id, client, cl.ville
ORDER BY total_depense DESC
LIMIT 10;