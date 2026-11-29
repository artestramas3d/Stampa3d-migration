# SECURITY REPORT — Fase 1: consolidamento sicurezza Artes&Tramas3D

Data: novembre 2026 · Ambiente di lavoro: anteprima Emergent (database di anteprima, **nessun accesso al database di produzione**, nessun deploy eseguito).

> **Ramo:** la piattaforma salva in automatico ogni passaggio sul ramo principale del contenitore e cambiare ramo localmente avrebbe rotto i salvataggi e il rollback. Come concordato, il lavoro è fatto qui e va pubblicato con **"Save to GitHub" sul ramo `security-hardening`**. La cronologia Git **non** è stata riscritta.

---

## 1. Problemi rilevati e gravità

| # | Problema | Gravità | Stato |
|---|----------|---------|-------|
| 1 | Credenziali amministratore in chiaro in `import_data.py` (tracciato da Git). Lo script, se eseguito, sovrascriveva password e ruoli dell'admin | **Critica** | Corretto (la password resta nella cronologia Git: va ruotata) |
| 2 | Password reale del titolare del negozio scritta nella documentazione di test (`memory/test_credentials.md`) e in 20 file di test | **Critica** | Corretto (resta nella cronologia Git: va ruotata) |
| 3 | File `.env` del backend presenti in 3 commit storici (incluso `JWT_SECRET`) | **Alta** | Da ruotare (manuale) |
| 4 | `startup()` promuoveva `testuser@example.com` ad amministratore a ogni avvio | **Alta** | Rimosso |
| 5 | `JWT_SECRET` con valore casuale di riserva: sessioni invalidate a ogni riavvio, nessuna garanzia di stabilità | **Alta** | Ora obbligatoria, minimo 32 caratteri |
| 6 | Logout solo lato browser: un token rubato restava valido fino a 7 giorni; nessun rinnovo né revoca | **Alta** | Sessioni lato server revocabili + rinnovo a rotazione |
| 7 | Nessun limite ai tentativi (login, registrazione, recupero password) | **Alta** | Limite 5 tentativi falliti → blocco 15 minuti |
| 8 | Link di recupero password e di verifica email salvati in chiaro in `email_logs` (leggibili dagli admin) e scritti nei log: presa di controllo degli account | **Alta** | Rimossi da log e database; token salvati solo come hash |
| 9 | XSS memorizzato: l'HTML delle notizie (scrivibile anche dagli shop owner) veniva mostrato a tutti i visitatori senza filtri | **Alta** | Sanitizzazione lato server in scrittura e lettura |
| 10 | Import `.3mf`: nessun limite sul contenuto decompresso, sul numero di file e sull'espansione delle entità XML (zip bomb, billion laughs) | **Media** | Limiti + parser XML protetto (`defusedxml`) |
| 11 | Password minima 6 caratteri, nessun blocco delle password comuni; bcrypt tronca oltre 72 byte | **Media** | Nuova policy + Argon2id |
| 12 | Nessuna protezione CSRF esplicita (cookie SameSite=Lax condivisi tra sottodomini) | **Media** | Controllo Origin/Referer sulle richieste che modificano dati |
| 13 | Errori interni restituiti al client (`str(e)` nell'import .3mf), `/docs` pubblico | **Bassa** | Messaggi generici, `/docs` disattivato in produzione |
| 14 | CORS con origini `http://` e lista fissa nel codice | **Bassa** | Da `CORS_ORIGINS`, solo https in produzione |
| 15 | Login: differenza di tempi tra email esistente e inesistente (enumerazione account) | **Bassa** | Verifica fittizia per tempi uniformi |
| 16 | Aggiornamento/eliminazione di un filamento altrui rispondeva 200 (senza modificare nulla) | **Bassa** | Ora 404 |

**Isolamento utenti:** la revisione di tutti gli endpoint conferma che i dati privati (filamenti, vendite, clienti, preventivi, acquisti, categorie, preset) sono filtrati per `user_id`. Gli endpoint admin usano `require_admin`, quelli del negozio `require_shop_owner`, le notizie `_news_require_editor`. Profilo e registrazione non permettono di assegnarsi ruoli. La vetrina pubblica (listino, shop, notizie) non espone costi, margini o email.

---

## 2. Interventi effettuati

**Account e privilegi**
- Rimossa la promozione automatica di `testuser@example.com` in `startup()`. I privilegi degli admin di produzione **non** sono stati modificati né revocati.
- `import_data.py`: password da `ADMIN_SEED_PASSWORD`, database da `MONGO_URL`/`DB_NAME`, `$setOnInsert` (non sovrascrive più un admin esistente), hash Argon2id.
- Test: tutte le credenziali sono lette da variabili d'ambiente (`TEST_USER_EMAIL`, `TEST_USER_PASSWORD`, `TEST_OWNER_EMAIL`, `TEST_OWNER_PASSWORD`). La password reale è stata tolta da `memory/test_credentials.md`.

**Autenticazione e sessioni**
- `JWT_SECRET` obbligatoria (minimo 32 caratteri): il backend non si avvia senza.
- Nuova collezione `sessions`. Il token di accesso dura 15 minuti, il refresh 7 giorni (rinnovo scorrevole, massimo assoluto 30 giorni), con rotazione a ogni rinnovo.
- Se un refresh token già usato viene ripresentato, la sessione viene revocata (rilevazione di furto).
- `POST /api/auth/refresh` è nuovo. Il logout revoca la sessione lato server. Cambio password: le altre sessioni vengono revocate. Reset password: vengono revocate tutte.
- Frontend: rinnovo trasparente al primo 401 (`lib/authRefresh.js`); gli export CSV rinnovano la sessione prima di aprire la scheda.
- Cookie `HttpOnly`, `SameSite=Lax`, `Secure` attivo di default in produzione. Il cookie `has_session` (non HttpOnly, senza dati sensibili) evita refresh inutili per i visitatori non loggati.
- CSRF: le richieste POST/PUT/PATCH/DELETE con cookie di sessione e un'origine non consentita ricevono 403.
- Rate limiting su MongoDB (resiste ai riavvii; collezione `rate_limits` che si svuota da sola grazie a un indice TTL):
  - login: 5 tentativi falliti per IP+email, più 20 per singola email da IP diversi;
  - registrazione: 5 tentativi falliti per IP;
  - recupero password: 5 richieste per IP;
  - reset password: 5 token errati per IP;
  - cambio password: 5 password attuali errate;
  - reinvio verifica: 5 per utente.
- L'IP del client viene letto da destra in `X-Forwarded-For` (`TRUSTED_PROXY_HOPS`), quindi non è falsificabile dal client.
- Token di recupero: `secrets.token_urlsafe(32)`, salvati solo come SHA-256. Scadono dopo 1 ora, sono monouso (assegnazione atomica) e una nuova richiesta invalida i precedenti; vengono eliminati da un indice TTL.
- Nessun token o link sensibile nei log o in `email_logs`.

**Password** (policy da te scelta)
- Da 15 a 128 caratteri, nessun obbligo di maiuscole, numeri o simboli. Spazi e frasi ammessi; copia, incolla e password manager consentiti.
- Vengono bloccate: password comuni, sequenze, caratteri ripetuti, password derivate dall'email o dal nome, password già comparse in violazioni note (Have I Been Pwned con k-anonymity; se il servizio non risponde la password viene accettata).
- La validazione avviene sia nel backend sia nel frontend, con indicatore di robustezza e pulsante mostra/nascondi (componente `PasswordInput`).
- Vale solo per registrazione, cambio password e recupero. Gli utenti esistenti accedono come prima; non ci sono scadenze periodiche.
- **Argon2id**: nuovi hash in Argon2id; gli hash bcrypt esistenti vengono verificati (primi 72 byte, come prima) e convertiti ad Argon2id al login successivo (`PASSWORD_REHASH_ON_LOGIN`).
- **Predisposizione futura**: `start_session()` è il punto unico in cui inserire un secondo fattore (2FA/passkey) prima di emettere la sessione.

**Upload .3mf** (compatibilità slicer invariata)
- Massimo 50 MB caricati, 3000 file, 2 GB dichiarati decompressi, 32 MB letti per singolo file (G-code: solo l'intestazione).
- Rapporto di compressione anomalo (oltre 200×) su file sopra 10 MB → rifiuto.
- `defusedxml` blocca entità ed espansioni. Gli errori sono generici e non espongono dettagli interni.

**Configurazione**
- `ENVIRONMENT` = `development` | `test` | `production`. In produzione: `/docs` e OpenAPI disattivati, cookie Secure, HSTS, CORS solo https.
- Header di sicurezza: `nosniff`, `Referrer-Policy`, `X-Frame-Options: DENY` e `Cache-Control: no-store` sulle API.
- Gestore globale degli errori: messaggio generico al client, solo il tipo dell'errore nei log.
- File `.env.example` per backend e frontend, senza credenziali reali.
- Notizie: HTML filtrato con `nh3` (elenco di tag consentiti; iframe solo da YouTube e Vimeo).

---

## 3. File modificati

- **Nuovi:**
  - `backend/security.py`
  - `backend/.env.example`
  - `frontend/.env.example`
  - `backend/tests/test_security_hardening.py`
  - `backend/tests/test_security_regression_iter18.py` (scritto dall'agente di test)
  - `frontend/src/lib/authRefresh.js`
  - `frontend/src/components/PasswordInput.js`
  - `SECURITY_REPORT.md`
- **Modificati:**
  - `backend/server.py`
  - `backend/requirements.txt` (aggiunti `argon2-cffi`, `defusedxml`, `nh3`)
  - `import_data.py`
  - `memory/test_credentials.md`
  - 20 file in `backend/tests/` (credenziali spostate in variabili d'ambiente)
  - `frontend/src/lib/api.js`
  - `frontend/src/context/AuthContext.js`
  - pagine `LoginPage`, `RegisterPage`, `ResetPasswordPage`, `ProfilePage`, `SalesPage`, `PurchasesPage`, `FilamentsPage`, `ClientsPage`

La grafica non è cambiata, tranne i campi password: pulsante mostra/nascondi e indicatore di robustezza, come richiesto.

---

## 4. Test realmente eseguiti (anteprima)

- `pytest tests/test_security_hardening.py tests/test_security_regression_iter18.py`: **45/45 superati**. Coprono:
  - policy password;
  - isolamento tra due utenti distinti (lettura, modifica, eliminazione, admin);
  - rinnovo e revoca delle sessioni, rilevazione del riuso del refresh token;
  - CSRF;
  - rate limit;
  - token di reset monouso e salvati come hash;
  - zip bomb e entità XML nei `.3mf`;
  - sanitizzazione delle notizie.
- Test di regressione automatico sull'interfaccia (iterazione 18). Hanno funzionato:
  - login con account esistente (hash convertito);
  - tutte le pagine principali (Dashboard, Statistiche, Calcolatore con registrazione vendita, Vendite, Acquisti, Filamenti, Clienti, Impostazioni, Profilo, Admin, Plotter, listino, notizie);
  - rinnovo trasparente della sessione;
  - logout effettivo;
  - blocco dopo 5 tentativi mostrato in pagina;
  - registrazione, cambio e reset password con la nuova policy;
  - import `.3mf` valido.
- Problemi emersi in quel test e già corretti:
  - limite tentativi aggirabile falsificando `X-Forwarded-For`;
  - export CSV che fallivano dopo la scadenza del token;
  - refresh inutili per i visitatori non loggati;
  - indicatore di robustezza non allineato al backend;
  - pulizia di sessioni e token quando si elimina un utente;
  - indice TTL sui token di reset;
  - tempi diversi al login tra email esistente e inesistente.
- Dopo queste correzioni ho ripetuto i 45 test del backend (tutti superati) e un controllo con screenshot del rinnovo sessione. L'aggiornamento finale dell'indicatore di robustezza non è stato ritestato con il test automatico.
- Non ho eseguito test sul database o sul server di produzione.

---

## 5. Credenziali da ruotare e operazioni manuali

1. **Password dell'account admin/titolare `artestramas3d@…`**: due password diverse sono finite nella cronologia Git (seed script e documentazione di test). Cambiale entrambe da Profilo → Cambia password, con una frase di almeno 15 caratteri.
2. **`JWT_SECRET`**: il `.env` del backend è finito in 3 commit storici. Genera un nuovo segreto per la produzione (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`). Quando lo cambi, tutti gli utenti devono rifare il login una volta.
3. **Password SMTP Aruba**: non risulta nella cronologia, ma se è mai stata condivisa altrove ruotala.
4. **Account `testuser@example.com`**: se esiste in produzione, nelle versioni precedenti veniva reso admin a ogni avvio. Verifica nel pannello Admin e, se non serve, rimuovilo o togli il ruolo admin a mano (non l'ho fatto in automatico, come richiesto).
5. Cronologia Git: le credenziali restano nei commit vecchi. Se vuoi eliminarle serve una riscrittura della cronologia (es. `git filter-repo`), che richiede la tua autorizzazione esplicita. In ogni caso la rotazione è indispensabile.
6. **Nginx sul VPS** (`default.conf` è in `skip-worktree`, quindi `git pull` non lo aggiorna): aggiungi a mano nei blocchi `listen 443 ssl` le righe seguenti, poi `nginx -t` e reload.
   ```
   add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
   add_header X-Content-Type-Options nosniff always;
   add_header Referrer-Policy strict-origin-when-cross-origin always;
   add_header X-Frame-Options SAMEORIGIN always;
   ```
   Verifica anche che i blocchi `listen 80` reindirizzino a https e che `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` sia presente per tutti i domini (`TRUSTED_PROXY_HOPS=1`).

---

## 6. Rischi residui

- Banner (`html_code`) e script del sito (head/body) restano HTML libero per gli **admin**, per scelta (servono per Google Analytics e i banner). Un account admin compromesso può quindi iniettare script su tutto il sito: proteggi gli account admin con password robuste. Una futura 2FA ridurrebbe questo rischio.
- Il controllo Have I Been Pwned accetta la password se il servizio non risponde.
- Il limite per email (20 errori da IP diversi in 15 minuti) può essere usato per bloccare temporaneamente un account specifico. È un compromesso voluto contro i tentativi distribuiti.
- Il CSRF si basa su Origin/Referer, più SameSite=Lax. I browser molto vecchi che non inviano nessuno dei due header non vengono bloccati.
- Gli utenti con hash bcrypt non ancora convertito usano solo i primi 72 byte della password (come prima).
- Lo script di pulizia degli account inattivi non elimina le sessioni dell'utente cancellato. Non è sfruttabile, perché la sessione richiede che l'utente esista.
- `CORS_ORIGINS=*` nell'anteprima viene ignorato: il frontend usa `/api` sullo stesso dominio, quindi non serve.

---

## 7. Deployment e rollback (nessun deploy eseguito)

**Prima del deploy, nel `.env` di produzione sul VPS:**
```
ENVIRONMENT=production
JWT_SECRET=<nuovo segreto, almeno 32 caratteri>
CORS_ORIGINS=https://calcolatore.artestramas3d.it,https://listino.artestramas3d.it,https://shop.artestramas3d.it
FRONTEND_URL=https://calcolatore.artestramas3d.it
COOKIE_SECURE=true
COOKIE_DOMAIN=.artestramas3d.it        # solo se vuoi condividere la sessione tra sottodomini
TRUSTED_PROXY_HOPS=1
PASSWORD_REHASH_ON_LOGIN=false         # consigliato per i primi giorni (vedi rollback)
```

**Deploy:**
1. Backup del database: `mongodump --uri "$MONGO_URL" --db <DB> --out backup-$(date +%F)`.
2. `git fetch && git checkout security-hardening` (oppure merge su main dopo la revisione).
3. `docker compose build backend frontend && docker compose up -d` (le nuove dipendenze sono in `requirements.txt`).
4. Controlla i log: deve comparire "Database indexes created". Se manca `JWT_SECRET`, il backend non parte di proposito.
5. Fai una prova reale: login, rinnovo dopo 15 minuti, logout, export CSV, import `.3mf`, registrazione con una frase di 15 o più caratteri.
6. Tutti gli utenti dovranno **rifare il login una volta**: i vecchi token non hanno una sessione lato server.
7. Dopo qualche giorno senza problemi, imposta `PASSWORD_REHASH_ON_LOGIN=true` per completare la migrazione ad Argon2id.

**Rollback:**
1. `git checkout <commit precedente>`, poi `docker compose build && docker compose up -d`.
2. Le nuove collezioni (`sessions`, `rate_limits`) e i campi aggiunti vengono ignorati dalla versione precedente; non serve cancellarli.
3. **Attenzione:** la versione precedente sa verificare solo bcrypt. Chi si è registrato, ha cambiato o reimpostato la password (o ha fatto login con il rehash attivo) dopo il deploy ha un hash Argon2id e non potrà accedere con la vecchia versione: dovrà usare "Password dimenticata". Per questo il rehash al login è consigliato spento nei primi giorni.
4. In caso di problemi gravi sui dati: ripristina con `mongorestore` dal backup del punto 1.

---

*Fase 1 completata. Non sono stati avviati altri interventi.*
