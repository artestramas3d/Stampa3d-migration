# Roadmap fasi (anticipate dall'utente, NON ancora avviate)

Stato: Fase 1 (sicurezza) COMPLETATA e in produzione (vedi /app/SECURITY_REPORT.md).
Ordine delle 7 fasi CONFERMATO dall'utente. Ogni fase va avviata solo su sua richiesta esplicita, una alla volta.

## Regole generali (valide per tutte le fasi)
1. Eseguire test automatici di regressione dopo ogni intervento significativo, senza attendere la Fase 5.
2. Mantenere la compatibilità con i dati e gli utenti esistenti (nessuna modifica retroattiva ai dati storici).
3. Evitare modifiche infrastrutturali non autorizzate.
4. Aggiornare la documentazione tecnica e il changelog (/app/CHANGELOG.md) a ogni fase.
5. Salvare ogni fase in un branch GitHub dedicato (l'utente usa "Save to GitHub"; non cambiare ramo nel contenitore).
6. Partire sempre dall'ultima versione approvata della fase precedente.
7. Non effettuare deployment automatici.
8. Non iniziare la fase successiva senza approvazione esplicita dell'utente.
9. Ogni fase sarà sottoposta a revisione indipendente del codice (ChatGPT): codice e report devono essere chiari e verificabili.
10. Report .md finale per ogni fase.

Fase corrente: FASE 1 — restano solo operazioni manuali dell'utente (vedi SECURITY_REPORT.md sez. 5).

- FASE 2 — Motore di calcolo v2 (ramo calculation-engine-v2, CALCULATION_ENGINE_REPORT.md)
  Ricarico vs margine (default ricarico per utenti esistenti), tariffe manodopera/design personalizzabili (ora fisse 15/20 €/h),
  campo tempo manodopera, coefficienti complessità, preset; verifica multicolore/ammortamenti/energia/attrezzature/manutenzione/fallimenti;
  IVA opzionale + commissioni marketplace/pagamento con formula che raggiunge davvero il margine; Cricut senza doppio ricarico;
  demo allineata; Decimal + arrotondamenti coerenti (somma pezzi = lotto). Test obbligatori: 10€+50% ricarico=15€, 10€ margine 50%=20€, ecc.
- FASE 3 — Integrità magazzino/vendite (ramo inventory-data-integrity, DATA_INTEGRITY_REPORT.md)
  create_sale atomica o con compensazione (Mongo standalone in Docker: transazioni richiedono replica set -> chiedere approvazione),
  idempotenza anti doppio clic, storico movimenti, rettifiche motivate, annullo/reso/stampa fallita, snapshot costi nelle vendite,
  coerenza Dashboard/Vendite/Statistiche, check DB dry-run, migrazioni tracciate.
- FASE 4 — Refactoring modulare (ramo modular-refactoring, ARCHITECTURE_REPORT.md)
  server.py -> moduli; split AdminPanelPage/Calculator/Sales/Settings/Cricut; linting; step A-E con regressione prima/dopo.
- FASE 5 — Performance e affidabilità (ramo performance-reliability, PERFORMANCE_REPORT.md)
  indici + explain, paginazione, aggregazioni, lazy loading, health check, scheduler senza doppie esecuzioni, backup cifrati,
  test automatici, GitHub Actions CI (no deploy), monitoraggio leggero. Niente benchmark inventati.
- FASE 6 — UX/UI (ramo ux-improvements, UX_REPORT.md + screenshot prima/dopo)
  onboarding guidato, dashboard, calcolatore a sezioni, navigazione, demo/landing, coerenza, accessibilità, traduzioni.
  Presentare proposta prima di modifiche radicali.
- FASE 7 — Predisposizione SaaS Free/Pro (ramo saas-freemium, SAAS_READINESS_REPORT.md)
  piani + feature flags lato backend (tutto abilitato agli utenti esistenti), admin piani, Stripe SOLO test, pricing configurabile,
  analytics aggregati, adempimenti fiscali/privacy. Nessuna monetizzazione senza autorizzazione.

## Nota tecnica (deploy VPS)
- Dopo ogni `pip freeze > requirements.txt` RIMUOVERE `emergentintegrations` (non e' su PyPI, rompe la build Docker su VPS) e verificare con
  `pip install --dry-run --ignore-installed --index-url https://pypi.org/simple -r backend/requirements.txt`.
