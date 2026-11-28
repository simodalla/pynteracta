# Task 12 – Chiave di cache coerente al logout

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: i test si scrivono prima e si annota che sono rossi per il motivo giusto; il commit
arriva con i cinque controlli bloccanti verdi. Ogni test porta `# criterio: 12-Cmm` sulla riga
sopra.

## Elenco

### [x] T01 – Voce di cache scelta dal metodo di autenticazione

- Criteri: 12-C01, 12-C02, 12-C03
- Dipende da: nessuno
- Test: `tests/unit/test_auth.py::TestClearCachedToken`, `tests/unit/test_cli_auth.py`
  (`TestAuthLogoutGoogle::test_google_profile_with_leftover_sa_key`),
  `tests/unit/test_google_login.py` (logout e login con chiave residua)
- Passi:
  1. test rossi: il file col nome del profilo resta;
  2. `clear_cached_token` sceglie l'identità da `auth_method`;
  3. `login()` pulisce anche la voce del profilo dopo il login.

### [ ] T02 – Messaggio veritiero sulla cache al logout

- Criteri: 12-C04
- Dipende da: T01
- Test: `tests/unit/test_auth.py`, `tests/unit/test_cli_auth.py`, `tests/unit/test_google_login.py`
- Passi:
  1. test rossi sulla nota e su `cache_cleared`;
  2. `clear` delle cache e `clear_cached_token` restituiscono `bool`;
  3. CLI e `GoogleLogoutResult` usano il valore; test di 10-C27/10-C46 aggiornati.

### [ ] T03 – Chiusura

- Criteri: tutti
- Dipende da: T02
- Passi: `/sddpa:verifica 12`; sezione in `PROGRESS.md`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 12-C01 | T01 |
| 12-C02 | T01 |
| 12-C03 | T01 |
| 12-C04 | T02 |
