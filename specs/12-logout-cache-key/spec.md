# 12 – Chiave di cache coerente al logout

Stato: approvata
Branch: `bugfix_logout_cache_key`
Requisiti del PRD: RF-026e, RF-026f, RNF-002
Dipende da: 10

## Scopo

Il logout e il login Google eliminano davvero il token Interacta in cache che il client userebbe
per quel profilo, qualunque residuo di configurazione ci sia nel profilo, e la CLI dice il vero su
cosa ha eliminato. Un logout che lascia un token valido su disco è un problema di sicurezza: chi
crede di aver chiuso la sessione continua a essere autenticato fino alla scadenza del token.

## Comportamento attuale

Osservato il 2026-11-28 su un profilo reale: un profilo con `auth_method = "google_oauth2"` che ha
ancora un campo `service_account_key`, residuo di una configurazione precedente. Il client usa
per quel profilo il login Google, e il suo token in cache sta nella voce col nome del profilo. Il
logout invece calcola la voce dal `client_id` della chiave del service account ogni volta che il
campo è impostato, senza guardare il metodo di autenticazione. Risultato: `pynteracta auth logout
--revoke` stampa "Token cache cleared for profile 'default'", il file del token resta e il token
continua a funzionare per circa un'ora. Lo stesso succede al login Google, che elimina la cache
del profilo prima di restituire l'esito.

La CLI stampa "Token cache cleared" anche quando non c'era nessun token da eliminare: il bug è
rimasto nascosto proprio perché il messaggio dice successo in ogni caso.

## Comportamento

- Il logout elimina la voce di cache del token manager che il client userebbe per il profilo:
  quella del service account (identità della chiave) solo se il metodo è `service_account`;
  altrimenti quella col nome del profilo, più la voce Google calcolata prima della spec 10
  (10-C41, invariato).
- Il login Google elimina la voce che il client userà dopo il login (Google, nome del profilo) e
  anche quella del metodo che il profilo aveva prima, se diversa.
- La CLI dice "Token cache cleared for profile '<nome>'." solo se un token è stato eliminato;
  altrimenti stampa la nota "Note: no cached token for profile '<nome>', nothing to clear.", con
  exit `0`, nello stile delle note di RF-026e. L'esito di libreria del logout Google
  (`cache_cleared`) riporta lo stesso fatto.

Resta uguale: il logout non fa chiamate di rete salvo `--revoke`; le altre righe e note del
logout; la chiave della cache dei token manager.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 12-C01 | Quando un profilo ha `auth_method = "google_oauth2"` e un campo `service_account_key`, e un token è in cache nella voce col nome del profilo, il logout (CLI e funzione di libreria) elimina il file di quella voce. | RF-026e, RF-026f, RNF-002 |
| 12-C02 | Quando un profilo ha `auth_method = "service_account"` e una chiave, e un token è in cache nella voce col `client_id` della chiave, il logout elimina il file di quella voce. | RF-026e, RNF-002 |
| 12-C03 | Quando il login Google riesce su un profilo che prima era `service_account` con una chiave, al termine non resta in cache né la voce col nome del profilo né quella col `client_id` della chiave. | RF-026, RNF-002 |
| 12-C04 | Quando non c'è nessun token in cache per il profilo, `auth logout` non stampa "Token cache cleared" ma la nota "Note: no cached token for profile '<nome>', nothing to clear." ed esce con `0`, e il logout di libreria restituisce `cache_cleared` falso; quando un token è stato eliminato stampa "✓ Token cache cleared for profile '<nome>'." e `cache_cleared` è vero. | RF-026e, RF-026f |

## Casi limite

- Profilo `google_oauth2` con `service_account_key` che punta a un file inesistente o illeggibile
  → la chiave non si legge affatto, la voce è quella col nome del profilo (12-C01).
- Profilo `service_account` con chiave illeggibile → voce col nome del profilo, come oggi (12-C02,
  comportamento invariato).
- Cache in memoria (`token_cache = "memory"`) → nulla persiste tra processi, il logout stampa la
  nota di 12-C04.
- Token in cache nella sola voce Google legacy → eliminato e riportato come eliminato (10-C41,
  12-C04).
- `--revoke` che fallisce → l'errore della revoca risale senza l'esito della pulizia, quindi la
  CLI mantiene la riga di oggi ("Token cache cleared", poi "revocation failed"): la pulizia è
  comunque avvenuta prima della revoca (10-C29, invariato).

## Dati personali e segreti

Nessun dato nuovo passa o si salva. Il messaggio della CLI cita solo il nome del profilo. Nessun
token, percorso di chiave o `client_id` compare nei log o nei messaggi.

## Requisiti nuovi

Nessuno: RF-026e chiede già che il logout elimini la cache e dica quando non c'è nulla da fare;
la spec ne corregge la realizzazione.

## Fuori ambito

- Ripulire in automatico il campo `service_account_key` residuo dal profilo: è configurazione
  della persona, non si tocca.
- La cache dei token di altri profili o tenant.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| La voce si sceglie dal metodo di autenticazione, come fa il client | Eliminare sempre tutte e due le voci (chiave e nome del profilo) | "Stessa chiave del token manager" è la regola che il codice già dichiara; eliminare tutto a tappeto funzionerebbe, ma lascerebbe divergere in silenzio le due derivazioni della chiave, che è l'origine di questo bug e di quello della v0.9.3. |
| Al login Google si eliminano la voce nuova e quella del metodo precedente | Solo la voce nuova | Il login cambia identità: nessun token della configurazione precedente deve restare a disposizione del profilo. |
| Nota "nothing to clear" al posto di "Token cache cleared" quando non c'era nulla | Lasciare il messaggio sempre uguale | Il messaggio sempre positivo ha nascosto questo bug; RF-026e chiede già le note per "nulla da fare". |

## Verifica manuale

Nessuna.

## Domande aperte

Nessuna.
