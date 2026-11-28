# 13 – Messaggio sulla cache con revoca fallita

Stato: approvata
Branch: `bugfix_revoke_cache_message`
Requisiti del PRD: RF-026e
Dipende da: 12

## Scopo

`auth logout --revoke` dice il vero sulla cache del token anche quando la revoca presso Google
fallisce: "Token cache cleared" solo se un token è stato davvero eliminato. Chiude il follow-up
della spec 12.

## Comportamento attuale

Dalla spec 12 il logout dice "Token cache cleared" solo se ha eliminato un token, altrimenti una
nota (12-C04). Fa eccezione la revoca fallita (timeout, rete, errore di Google): l'errore risale
dalla funzione di libreria senza l'esito della pulizia, e la CLI stampa comunque "✓ Token cache
cleared for profile '<nome>'." anche se non c'era nessun token in cache (caso limite dichiarato
nella spec 12).

## Comportamento

Con `--revoke` fallito la CLI stampa la riga sulla cache con la stessa regola di 12-C04: "✓ Token
cache cleared for profile '<nome>'." se un token è stato eliminato, altrimenti "Note: no cached
token for profile '<nome>', nothing to clear.". Resta uguale tutto il resto del caso: la sessione
locale è eliminata comunque, la riga "Google session removed … (revocation failed)", il messaggio
d'errore e l'exit code dell'errore (10-C29). La funzione di libreria `google_login.logout()` non
cambia: con la revoca fallita rilancia l'errore come oggi.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 13-C01 | Quando `auth logout --revoke` fallisce nella revoca e non c'è nessun token in cache per il profilo, l'output non contiene "Token cache cleared" ma "Note: no cached token for profile '<nome>', nothing to clear.", contiene "(revocation failed)" e l'exit code è quello dell'errore. | RF-026e |
| 13-C02 | Quando `auth logout --revoke` fallisce nella revoca e un token è in cache per il profilo, l'output contiene "✓ Token cache cleared for profile '<nome>'." e il file del token non esiste più. | RF-026e |

## Casi limite

- Revoca riuscita, o logout senza `--revoke` → invariati (12-C04).
- Profilo service account con `--revoke` → nessuna revoca, invariato (10-C46).

## Dati personali e segreti

Nulla di nuovo: il messaggio cita solo il nome del profilo.

## Requisiti nuovi

Nessuno.

## Fuori ambito

- Cambiare la funzione di libreria `google_login.logout()` perché restituisca l'esito anche con la
  revoca fallita.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| La CLI elimina lei la cache prima di chiamare il logout di libreria e usa il proprio esito in ogni caso | Restituire l'errore della revoca dentro l'esito invece di sollevarlo; attaccare l'esito della pulizia all'eccezione | La prima cambia la funzione pubblica (RF-026f, 10-C29); la seconda mette uno stato della CLI dentro un errore di libreria. La pulizia è idempotente: la seconda chiamata, dentro il logout di libreria, non trova nulla. |

## Verifica manuale

Nessuna.

## Domande aperte

Nessuna.
