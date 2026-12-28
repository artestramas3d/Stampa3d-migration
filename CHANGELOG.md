# Changelog — Artes&Tramas3D

## [Codice articolo filamenti] — dicembre 2026
- Campo `code` sui filamenti (maiuscolo, unico per utente, max 40 caratteri), badge nella scheda.
- Acquisto Multiplo e Nuovo Acquisto: inserendo un codice esistente si compilano materiale, variante, marca, colore, effetto e peso; prezzo proposto = ultimo prezzo pagato (`last_spool_price`), modificabile.
- Acquisto Multiplo: validazione di tutte le righe prima di salvare (un errore non salva righe a meta').
- Nuovo Acquisto singolo allineato al multiplo: abbinamento senza distinzione maiuscole, costo medio ponderato, valori canonici del filamento nel record d'acquisto, errore se il codice e' in conflitto.
- Test: `backend/tests/test_filament_codes.py` (16 casi).

## [Correzione] — novembre 2026
- Statistiche: aggiunti i riquadri "Incassato" e "Da incassare" in alto (con confronto col periodo precedente), oltre alla scheda dettagliata già presente.
- Build Docker del backend: rimosso `emergentintegrations` da `requirements.txt` (pacchetto non pubblico e non usato dal codice, finito per errore nel `pip freeze` della Fase 1). Verificato che tutte le dipendenze si installano da PyPI con Python 3.11.
- Statistiche: pagina nera con dati reali. Il backend (`analytics.py`) ora tollera vendite e acquisti storici con campi vuoti o non numerici (prezzo, costi, quantità lotto, nome prodotto, filamenti); il frontend completa i campi mancanti e mostra un messaggio di errore al posto della pagina vuota.

## [Fase 1 — Sicurezza] — novembre 2026 (ramo `security-hardening`)
Dettagli completi in `SECURITY_REPORT.md`.

### Aggiunto
- Sessioni lato server revocabili (collezione `sessions`): accesso 15 min, refresh a rotazione 7 giorni (massimo 30), endpoint `POST /api/auth/refresh`, rinnovo automatico nel frontend.
- Rate limiting su MongoDB (collezione `rate_limits`): 5 tentativi falliti → blocco 15 minuti su login, registrazione, recupero/reset password, cambio password.
- Protezione CSRF tramite controllo Origin/Referer sulle richieste che modificano dati.
- Policy password: 15–128 caratteri, frasi con spazi ammesse, blocco password comuni e compromesse (HIBP), indicatore di robustezza e mostra/nascondi.
- Hash Argon2id con migrazione progressiva da bcrypt (`PASSWORD_REHASH_ON_LOGIN`).
- Sanitizzazione HTML delle notizie (`nh3`); limiti e parser XML protetto per l'import `.3mf` (`defusedxml`).
- Variabile `ENVIRONMENT`, header di sicurezza, gestore errori generico, `.env.example` per backend e frontend.
- Test: `backend/tests/test_security_hardening.py`, `backend/tests/test_security_regression_iter18.py`.

### Modificato
- `JWT_SECRET` obbligatoria (minimo 32 caratteri); CORS da `CORS_ORIGINS` (solo https in produzione).
- Token di recupero salvati come hash, monouso, scadenza 1 ora; nessun link sensibile nei log o in `email_logs`.
- `import_data.py`: password admin da `ADMIN_SEED_PASSWORD`, non sovrascrive più un admin esistente.
- Credenziali dei test lette da variabili d'ambiente.
- PUT/DELETE su un filamento non proprio rispondono 404.

### Rimosso
- Promozione automatica di `testuser@example.com` ad amministratore all'avvio.

### Operazioni manuali richieste
- Ruotare la password dell'account admin e `JWT_SECRET`, aggiungere gli header in nginx e verificare `testuser` in produzione (vedi `SECURITY_REPORT.md`, sezione 5).

## 2026-12-28 — Notizie, avvisi scorte, codici magazzino
- Pallino "notizie non lette" nel menu laterale + badge NUOVA nella lista; sparisce alla lettura (`GET /api/news/unread`, `POST /api/news/{id}/read`, campo `published_at`).
- Avviso scorte basse tacitabile per filamento (`POST /api/filaments/mute-low-stock`), si riattiva automaticamente ad ogni rifornimento; filtrato anche in Dashboard.
- Editor notizie con modalità Visuale / Codice HTML / Anteprima; stili `.news-content` per titoli, tabelle, liste.
- "Assegna codici": tabella per assegnare in blocco i codici ai filamenti esistenti, con generatore automatico (`PUT /api/filaments/codes`).
- Ricerca per codice nella pagina Filamenti e menu filamenti con ricerca nel Calcolatore (FilamentPicker).
- Log utenti: `docs/LOG_NOVITA_MAGAZZINO_CODICI.md` e `.html` (pronto da incollare come notizia).

## 2026-12-28 — Magazzino + SEO Notizie
- Nuova voce menu "Magazzino" (/warehouse): Filamenti, Accessori, Materiali taglio (Cricut). Vecchi URL con redirect.
- Notizie: ALT/titolo/didascalia copertina; pannello SEO (meta title/description con contatori, slug auto/modificabile, parola chiave con verifiche, URL canonico, tipo Article/NewsArticle, anteprima Google).
- Open Graph + Twitter Card + JSON-LD (autore, date, immagine) con URL canonici su calcolatore.artestramas3d.it.
- Prerender lato server: `GET /api/seo/render` (backend/news_seo.py), usato da `frontend/nginx.conf` per /news e /news/<slug>; /sitemap.xml e /robots.txt instradati al backend con fallback statico.
- Sitemap: notizie solo su dominio calcolatore + image sitemap; shop sitemap solo URL shop. Robots aggiornato.
- Cambio slug: redirect 301 dal vecchio URL; shop/listino /news → 301 al calcolatore.
- FIX CRITICO: la modifica di una notizia esistente svuotava il contenuto (il form usava la lista senza testo). Ora carica la notizia completa (`GET /api/admin/news/{id}`).
- Nuova variabile backend: `SEO_INDEX_URL=http://frontend:80/index.html`.

## 2026-12-28 — Notizie correlate, condivisione, apertura Calcolatore
- In fondo a ogni notizia: 3 notizie correlate (stessa categoria, poi le più recenti) — `GET /api/public/news/{slug}/related`, incluse anche nel prerender come link interni.
- Pulsanti WhatsApp, Facebook, Telegram e Copia link con URL canonico del calcolatore.
- "Calcolatore costi Stampa 3D" apre direttamente il tab Calcolatore (tab Calcolatore per primo).
