# Roadmap fasi (anticipate dall'utente, NON ancora avviate)

Stato: Fase 1 (sicurezza) COMPLETATA e in produzione (vedi /app/SECURITY_REPORT.md).
Ogni fase va avviata solo su richiesta esplicita dell'utente, una alla volta.
Regole comuni: niente deploy automatici; ramo dedicato via "Save to GitHub"; nessuna modifica retroattiva ai dati storici; report .md finale.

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
