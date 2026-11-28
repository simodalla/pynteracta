# Piano 13 – Messaggio sulla cache con revoca fallita

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Nel ramo `google_oauth2` di `auth logout` la CLI calcola l'indirizzo dell'API, chiama
`clear_cached_token` prima di `google_login.logout()` e passa quel valore a `_print_cache_cleared`
sia nel ramo d'errore sia in quello normale, al posto di `result.cache_cleared`.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/cli/auth.py` | modificato | pulizia della cache nella CLI e riga veritiera anche con revoca fallita |
| `tests/unit/test_cli_auth.py` | modificato | 13-C01, 13-C02 |

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

```
auth logout (google_oauth2)
  cleared = clear_cached_token(profile, nome, api_base)
  try: result = google_login.logout(...)        # la sua pulizia non trova più nulla
  except InteractaError: riga cache(cleared); riga sessione (revocation failed); errore
  riga cache(cleared); righe di sessione, revoca, secret, note
```

## Interfaccia

Nessun messaggio nuovo: la nota è quella di 12-C04.

## Configurazione

Nessuna.

## Sicurezza e dati personali

Nessun log nuovo; la pulizia avviene prima della revoca, come oggi.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `auth logout --revoke` fallito | sessione eliminata, "(revocation failed)", exit dell'errore | già fissato da `test_revoke_network_error_still_removes` (10-C29) |

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 13-C01 | revoca con `ConnectError`, nessun token in cache: nota, niente "cleared" | unitario |
| 13-C02 | revoca con `ConnectError`, token in cache: riga "cleared", file eliminato | unitario |

## Scelte tecniche

Vedi le Decisioni della spec.

## Rischi

- Due chiamate di pulizia per lo stesso logout → la seconda è un no-op su file assente.
