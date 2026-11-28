# Piano 12 – Chiave di cache coerente al logout

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

`clear_cached_token` sceglie l'identità della voce dal metodo di autenticazione, con la stessa
condizione con cui `InteractaClient` carica la chiave del service account, e restituisce se ha
eliminato qualcosa. `FileTokenCache.clear` e `MemoryTokenCache.clear` restituiscono `bool`
(il protocollo `TokenCache` dichiara `bool | None`, così le cache di terzi che restituiscono `None` restano valide). Il login Google chiama la
pulizia sul profilo com'era e su quello con `auth_method = "google_oauth2"`. La CLI e
`GoogleLogoutResult.cache_cleared` usano il valore restituito.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/auth.py` | modificato | scelta della voce per metodo; `clear` che restituisce `bool` |
| `src/pynteracta/google_login.py` | modificato | login: pulizia di voce vecchia e nuova; logout: `cache_cleared` vero solo se eliminato |
| `src/pynteracta/cli/auth.py` | modificato | riga "Token cache cleared" o nota "nothing to clear" |
| `tests/unit/test_auth.py` | modificato | 12-C01, 12-C02, 12-C04 sulla funzione |
| `tests/unit/test_cli_auth.py` | modificato | 12-C01, 12-C04 sulla CLI; test di 10-C27/10-C46 aggiornati al messaggio |
| `tests/unit/test_google_login.py` | modificato | 12-C01 sulla funzione di logout, 12-C03, 12-C04 |
| `docs/cli.md` | modificato se cita il messaggio | |

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

```
clear_cached_token(profile, name, api_base) -> bool
  identità = client_id della chiave se auth_method == "service_account" e chiave leggibile,
             altrimenti name
  eliminato = cache.clear(build_cache_key(api_base, identità))
  se auth_method == "google_oauth2": eliminato |= cache.clear(legacy_google_cache_key(...))
```

## Interfaccia

Nota CLI nuova: `Note: no cached token for profile '<nome>', nothing to clear.`

## Configurazione

Nessuna.

## Sicurezza e dati personali

Il messaggio cita solo il nome del profilo; nessun log nuovo.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `clear_cached_token`, service account con chiave | voce col `client_id` | 12-C02 |

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 12-C01 | file nella voce col nome del profilo eliminato: funzione, CLI, `google_login.logout` | unitario |
| 12-C02 | file nella voce `client_id` eliminato | unitario |
| 12-C03 | login su profilo service account con chiave: nessuna delle due voci resta | unitario |
| 12-C04 | nota senza token, riga di successo con token; `cache_cleared` | unitario |

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| `clear` restituisce `bool` | controllare l'esistenza del file da fuori | il percorso del file è interno alla cache; il valore di ritorno è compatibile col protocollo |

## Rischi

- Cache personalizzate di terzi con `clear` che restituisce `None` → `bool(None)` vale falso: la
  CLI non le usa (costruisce sempre cache su file o in memoria), quindi nessun effetto.
