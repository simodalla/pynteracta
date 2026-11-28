# Task 13 – Messaggio sulla cache con revoca fallita

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: test scritti prima e rossi per il motivo giusto; commit con i cinque controlli
bloccanti verdi; ogni test porta `# criterio: 13-Cmm` sulla riga sopra.

## Elenco

### [x] T01 – Riga sulla cache veritiera con revoca fallita

- Criteri: 13-C01, 13-C02
- Dipende da: nessuno
- Test: `tests/unit/test_cli_auth.py::TestAuthLogoutGoogle::test_revoke_failure_without_cached_token`,
  `::test_revoke_failure_with_cached_token`
- Passi:
  1. test rossi: "Token cache cleared" stampato senza token in cache;
  2. la CLI elimina la cache prima del logout di libreria e usa il proprio esito.

### [x] T02 – Chiusura

- Criteri: tutti
- Dipende da: T01
- Passi: `/sddpa:verifica 13`; sezione in `PROGRESS.md`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 13-C01 | T01 |
| 13-C02 | T01 |
