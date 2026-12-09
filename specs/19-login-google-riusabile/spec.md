# 19 – Login Google riusabile da altri pacchetti

Stato: approvata
Branch: `m43_login_google_riusabile`
Requisiti del PRD: RF-026, RF-026b, RF-026c, RF-026f, RF-026g, RNF-001, RNF-001c, RNF-012,
RNF-012a; toccati RF-002, RF-017, RF-018, RF-019, RNF-005, RNF-008; §5 (righe "Google OAuth2" e
"Portachiavi di sistema"), §6 e §7, riconfermati dal maintainer il 2026-12-08
Dipende da: spec 10 (chiusa): login integrato, sessione nel portachiavi, rinnovo; spec 12 e 13
(chiuse): cache del token al logout e messaggi della revoca;
[ADR 0002](../adr/0002-server-mcp-locale-e-login-google-integrato.md) (decisioni 6 e 7). Lascia
pronto per la spec dell'autenticazione di `pynteracta-dtm` (suoi RF-002…RF-005)

## Scopo

Un altro pacchetto Python dell'ente (il primo è `pynteracta-dtm`, per il datamart BigQuery di
Interacta) fa il login Google con lo stesso flusso di `pynteracta`, con gli scope che gli
servono e una sessione propria, usando solo nomi che `pynteracta` dichiara pubblici e stabili.
Chi usa oggi `pynteracta` (CLI, libreria, server MCP, ponte) non vede alcuna differenza.

## Comportamento attuale

- Il consenso Google chiede sempre e solo lo scope `email`: chi costruisce l'indirizzo di
  consenso non può indicarne altri.
- Il portachiavi è usato con un solo nome di servizio, `pynteracta`, non modificabile. La voce
  della sessione è calcolata da tenant e profilo Interacta; il client secret sta in una voce
  legata all'id del client OAuth, nello stesso servizio.
- La sola interfaccia pubblica del login è `pynteracta.google_login` (RF-026f, pagina
  `docs/api/google_login.md`): login, stato e logout **su un profilo** di `pynteracta`. I moduli
  che contengono il protocollo OAuth, il portachiavi e il trasporto HTTP non hanno una pagina
  nel sito, non dichiarano i propri nomi pubblici e il PRD non li cita come interfaccia.
- Il login è un'unica operazione: consenso nel browser, ritorno su loopback, scambio del codice,
  lettura dell'email, convalida dell'account su Interacta e, solo se tutto riesce, scrittura di
  profilo e portachiavi ed eliminazione del token Interacta in cache. Non si può eseguire senza
  un profilo e senza Interacta.
- Il contenuto della sessione (refresh token, email dell'account, data del login) e il modo in
  cui è scritto nel portachiavi sono privati.
- I messaggi d'errore citano comandi ed extra di `pynteracta`: `pynteracta auth login
  --google`, `--replace-client-secret`, `pynteracta[google]`, il token statico
  (`--google-token`).
- Lo scambio del codice e il rinnovo restituiscono access token e refresh token; gli scope
  concessi e la durata dell'access token, che Google manda nella stessa risposta, sono scartati.
- Non esiste un login senza browser sulla stessa macchina: `--no-browser` stampa l'indirizzo di
  consenso invece di aprire il browser, ma il ritorno è atteso comunque sull'indirizzo di
  loopback della macchina che ha lanciato il comando.
- La sessione sta solo nel portachiavi di sistema (RNF-012): nessuna custodia su file.
- Le chiamate a Google portano lo `User-Agent` di `pynteracta`.

## Comportamento

### Chi la usa

Chi sviluppa un pacchetto che dipende da `pynteracta[google]` e deve autenticare una persona
dell'ente presso un servizio Google diverso da Interacta. L'identità è sempre quella di un
utente Google; il client OAuth "Desktop" è quello dell'ente, fornito da chi usa il pacchetto,
mai distribuito con il codice (PRD §7). `pynteracta` non scrive mai sullo standard output e non
legge lo standard input in nessuna delle funzioni qui descritte: terminale, prompt e codici di
uscita sono di chi chiama. Le righe di log non sono scritture di queste funzioni: passano da
structlog e seguono la configurazione di chi chiama (RNF-005), che senza configurazione le
stampa sullo standard output; la documentazione lo dice.

### Interfaccia pubblica e stabilità

`pynteracta` dichiara pubblici, con una pagina di riferimento nel sito e con l'elenco dei nomi
esportati dai moduli che li contengono:

- le funzioni di base del protocollo: valori PKCE e `state` di un login; indirizzo di consenso;
  ascolto del ritorno su loopback; lettura di un indirizzo di ritorno incollato; scambio del
  codice; rinnovo dell'access token; lettura dell'email dell'account; revoca; lettura del file
  JSON del client "Desktop";
- il portachiavi di sistema, con il nome del servizio scelto da chi chiama;
- il modo di ottenere il trasporto HTTP per gli endpoint di Google;
- il flusso generico di login e le operazioni su una sessione salvata, descritti sotto;
- i tipi dei risultati e gli errori che queste funzioni sollevano.

Un test fotografa nomi e firme dell'interfaccia pubblica del login e fallisce se cambiano senza
che la fotografia sia aggiornata. Una modifica incompatibile passa da una spec di `pynteracta`
e porta una nota di rottura nel changelog. Ciò che non è nella pagina resta interno e libero di
cambiare: tra le altre cose il resto del trasporto HTTP, i nomi delle voci che `pynteracta` usa
per sé nel portachiavi e la forma in cui la sessione è scritta nel portachiavi.

### Consenso e scope

Chi costruisce l'indirizzo di consenso indica gli scope. Il consenso chiede esattamente quelli,
nell'ordine dato, e nessun altro: `pynteracta` non ne aggiunge. Se chi chiama non li indica
vale il solo `email`, come oggi. Un elenco vuoto, o che contiene uno scope vuoto o con spazi,
è rifiutato come errore di configurazione prima di aprire il browser, di mettersi in ascolto
e di qualunque richiesta di rete. Il resto dell'indirizzo non cambia: PKCE `S256`, `state`,
refresh token chiesto ogni volta.

### Flusso generico di login

Chi chiama fornisce id e secret del client, gli scope, il tempo massimo di attesa e, se vuole,
la scelta di non aprire il browser con la funzione a cui passare l'indirizzo di consenso. Il
flusso apre il consenso, attende il ritorno su loopback, scambia il codice e legge l'email
dell'account. Restituisce:

- access token e refresh token;
- l'email dell'account, se Google la restituisce; altrimenti il login riesce con l'account
  sconosciuto (succede quando gli scope chiesti non consentono di leggerla);
- gli scope concessi, così come li scrive Google nella risposta (assenti se Google non li
  manda): se bastano lo decide chi chiama;
- la durata dell'access token dichiarata da Google (assente se Google non la manda).

Il flusso non salva nulla: non apre il portachiavi, non legge né scrive `config.toml`, non
chiama Interacta. Token e segreti del risultato non compaiono nella sua rappresentazione
testuale. Gli errori sono quelli di oggi: consenso negato, `state` diverso, nessuna risposta
entro il tempo, risposta senza refresh token e client rifiutato sono errori di autenticazione;
timeout e rete sono errori di trasporto, senza nuovo tentativo.

Anche il rinnovo riporta scope concessi e durata, quando Google li manda.

### Login senza browser sulla stessa macchina

Per una macchina senza browser (un server) il login si fa in due tempi, senza ascolto:

1. chi chiama ottiene i valori PKCE e `state` e un indirizzo di consenso il cui ritorno punta a
   un indirizzo di loopback su cui nessuno ascolta, e lo mostra alla persona;
2. la persona lo apre nel browser di un'altra macchina e dà il consenso; il browser non riesce
   a caricare la pagina di ritorno, ma la barra degli indirizzi contiene l'indirizzo completo a
   cui Google l'ha rimandata; la persona lo copia e lo consegna a chi chiama;
3. una funzione pubblica legge l'indirizzo incollato e restituisce il codice di autorizzazione,
   con gli stessi controlli dell'ascolto su loopback: l'indirizzo deve essere quello di ritorno
   atteso, lo `state` deve essere quello del login, un errore riportato da Google (per esempio
   `access_denied`) fa fallire il login, e il codice deve esserci. Spazi e a capo intorno
   all'indirizzo sono ignorati;
4. lo scambio del codice prosegue come nel flusso con il browser e dà lo stesso risultato.

Un indirizzo che non supera i controlli è un errore di autenticazione con il motivo, senza
richieste a Google. L'indirizzo incollato contiene codice e `state`: non compare in log, audit
log, hook, messaggi d'errore né nella catena delle eccezioni.

La CLI di `pynteracta` non cambia: nessun comando e nessuna opzione nuova.

### Sessione nel portachiavi

Salvare la sessione è un passo distinto dal login, e lo decide chi chiama: tra i due può
convalidare l'account presso il proprio servizio e, se la convalida fallisce, non salvare nulla.

Chi chiama sceglie il nome del servizio del portachiavi e il nome della voce della sessione.
Una sessione contiene refresh token, email dell'account e data del login (come in RNF-012a).
Su una voce si può:

- salvare una sessione, che sostituisce quella eventualmente presente;
- leggerne lo stato senza rete e senza segreti: se c'è, per quale account, da quando; se il
  portachiavi non è leggibile, il motivo;
- ottenere un access token nuovo (rinnovo): una sola richiesta a Google, nessun nuovo
  tentativo; se Google restituisce un refresh token nuovo, la voce è aggiornata. Una sessione
  rifiutata da Google resta nel portachiavi finché non è sostituita o eliminata;
- eliminarla, senza rete; oppure revocarla presso Google ed eliminarla comunque, rilanciando
  l'eventuale errore della revoca dopo l'eliminazione.

Il client secret sta nel servizio di chi chiama, in una voce legata all'id del client: si può
salvare, sapere se c'è ed eliminare. Ogni pacchetto tiene il proprio: chi usa `pynteracta` e
`pynteracta-dtm` con lo stesso client fornisce il secret a ciascuno (o il file del client), e
dimenticarlo in uno non lo toglie all'altro.

Servizi diversi non si vedono: una voce salvata in un servizio non si legge da un altro, e in
particolare non dal servizio `pynteracta`. Un nome di servizio o di voce vuoto è un errore di
configurazione, senza accesso al portachiavi.

I portachiavi accettati sono quelli di RNF-012a per ogni chiamante: un portachiavi assente o
che conserva in chiaro su file è rifiutato, senza ripiego. `pynteracta` non offre alcuna
custodia su file. Chi ha bisogno di tenere la sessione altrove (per esempio `pynteracta-dtm`
sul server, in un file a permessi stretti) la riceve dal flusso generico e la custodisce con
regole proprie; per il rinnovo usa la funzione di base, che prende refresh token, id e secret
del client come valori.

### Messaggi d'errore

Chi chiama fornisce i propri suggerimenti: come rifare il login, come sostituire il client
secret, cosa installare o cosa usare quando il portachiavi manca. I messaggi d'errore di
sessione assente, sessione rifiutata (`invalid_grant`), client rifiutato (`invalid_client`),
`keyring` non installato e portachiavi non disponibile contengono il suggerimento
corrispondente. Senza suggerimenti il messaggio dice il problema e non cita alcun comando né
alcun pacchetto. `pynteracta` passa i propri: i suoi messaggi restano identici a oggi, parola
per parola. I messaggi restano in inglese.

### Trasporto verso Google

Le funzioni di base parlano con Google attraverso un trasporto che chi chiama ottiene da
`pynteracta` indicando tempo massimo, hook, audit (spento se non chiesto) e `User-Agent`
(quello di `pynteracta` se non indicato). Qualunque scelta faccia chi chiama, valgono le
garanzie di oggi: le chiamate a token, userinfo e revoca arrivano a log, audit log e hook con
metodo, URL e stato e mai con i corpi (RNF-001c); il token Interacta non è mai inviato a
Google; refresh token, authorization code, verificatore PKCE, client secret e access token non
compaiono in log, audit log, hook né messaggi di eccezione (RNF-001).

### Cosa resta uguale per chi usa `pynteracta`

- `auth login --google`, `auth status`, `auth logout`, il rinnovo automatico, il server MCP e
  il ponte: stessi comandi, stesse opzioni, stessi output e messaggi, stessi codici di uscita.
- Il login di `pynteracta` chiede il solo scope `email`, convalida l'account su Interacta e
  scrive profilo e portachiavi solo dopo; un login fallito non lascia tracce.
- Le voci nel portachiavi hanno lo stesso servizio, gli stessi nomi e lo stesso contenuto: una
  sessione salvata prima di questa spec è usata e rinnovata senza un nuovo login.
- Le funzioni di `pynteracta.google_login` hanno le stesse firme e gli stessi risultati.
- Dipendenze di base ed extra del pacchetto non cambiano; `import pynteracta` e l'importazione
  dei moduli pubblici del login funzionano senza `keyring`.

Il login di `pynteracta` si appoggia al flusso generico e alle operazioni sulla sessione: non
resta una seconda copia del flusso.

### Documentazione

In inglese, senza numeri di versione, con valori di esempio finti e riconoscibili:

- una pagina di riferimento in `docs/api/` per l'interfaccia pubblica del login;
- una sezione in `docs/authentication.md` su come un altro pacchetto la usa: scope, servizio e
  voce propri, i due modi di login, la convalida prima del salvataggio, e l'avvertenza che la
  revoca vale per il consenso dato al client OAuth, quindi fa decadere anche le sessioni dello
  stesso account tenute da altri pacchetti o su altre postazioni con lo stesso client;
- una riga in `README.md` e in `docs/index.md`, che descrivono la superficie del pacchetto.

Nel `CLAUDE.md` si aggiornano l'introduzione e la mappa dei moduli.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 19-C01 | Quando chi chiama indica un elenco di scope, l'indirizzo di consenso contiene nel parametro `scope` esattamente quegli scope, nell'ordine dato, e nessun altro; senza indicazione contiene il solo `email`. Gli altri parametri (id del client, redirect, PKCE `S256`, `state`, `access_type=offline`, `prompt=consent`) sono quelli di oggi. | RF-026i, RF-026, RF-002 |
| 19-C02 | Con un elenco di scope vuoto, o che contiene uno scope vuoto o con spazi, la costruzione dell'indirizzo di consenso e il flusso generico sollevano `ConfigurationError` senza invocare il browser, senza aprire un socket in ascolto e senza richieste di rete. | RF-026i |
| 19-C03 | Con Google simulato, il flusso generico chiamato con id e secret del client e un elenco di scope restituisce access token, refresh token, email dell'account, scope concessi identici alla stringa mandata da Google e durata dell'access token; durante la chiamata il portachiavi non è aperto, `config.toml` non è letto né scritto e nessuna richiesta parte verso Interacta. | RF-026i |
| 19-C04 | Quando l'endpoint userinfo risponde con un errore o senza email, il flusso generico riesce e il risultato ha l'email assente; quando la risposta del token endpoint non contiene `scope` o `expires_in`, il risultato li riporta come assenti. | RF-026i |
| 19-C05 | La rappresentazione testuale (`repr`) del risultato del flusso generico e di una sessione non contiene access token, refresh token né email. | RF-026i, RNF-001 |
| 19-C06 | Nel flusso generico: consenso negato, `state` diverso, nessuna risposta entro il tempo massimo e risposta senza refresh token sollevano `AuthenticationError`; un timeout o un errore di rete verso Google solleva `TransportError` dopo una sola richiesta. | RF-026i, RF-019, RNF-008 |
| 19-C07 | Una sessione salvata con un nome di servizio e un nome di voce si rilegge con gli stessi nomi; con la stessa voce e un altro servizio, compreso `pynteracta`, risulta assente; una sessione di `pynteracta` non è visibile da un altro servizio. | RF-026i, RNF-012b |
| 19-C08 | Un client secret salvato per un id di client in un servizio risulta assente, per lo stesso id, in un altro servizio; eliminarlo da un servizio lascia intatto quello salvato nel servizio `pynteracta`, e viceversa. | RF-026i, RNF-012b |
| 19-C09 | Con un portachiavi assente o che conserva in chiaro su file, l'apertura del portachiavi solleva `ConfigurationError` anche quando il servizio non è `pynteracta`, e nessun file è scritto. | RNF-012, RNF-012a, RNF-012b |
| 19-C10 | Un nome di servizio vuoto o un nome di voce vuoto sollevano `ConfigurationError` senza alcuna chiamata al portachiavi. | RNF-012b |
| 19-C11 | Lo stato di una voce riporta se la sessione c'è, l'email dell'account e la data del login, senza richieste di rete e senza refresh token né client secret; con il portachiavi non leggibile riporta il motivo al posto delle voci. | RF-026i |
| 19-C12 | Il rinnovo su una voce con sessione e client secret salvati fa una sola richiesta al token endpoint di Google e restituisce l'access token con scope e durata; se la risposta contiene un refresh token diverso, la voce contiene quello nuovo, con email e data del login invariate. | RF-026i, RF-026c |
| 19-C13 | Al rinnovo: sessione o client secret assenti → `AuthenticationError` senza richieste di rete; `invalid_grant` → `AuthenticationError` e la voce resta nel portachiavi; `invalid_client` → `AuthenticationError`; timeout o errore di rete → `TransportError` dopo una sola richiesta e la voce resta. | RF-026i, RF-026c, RF-019, RNF-008 |
| 19-C14 | L'eliminazione di una sessione toglie quella voce e nessun'altra, senza richieste di rete; con la revoca chiama l'endpoint di revoca con il refresh token e poi elimina la voce; se la revoca fallisce la voce è eliminata comunque e l'errore è rilanciato. | RF-026i |
| 19-C15 | Dato un indirizzo di consenso costruito per il login senza browser, la lettura dell'indirizzo di ritorno con lo `state` del login e un `code` restituisce quel codice; lo scambio del codice con il verificatore dello stesso login dà un risultato con gli stessi campi del flusso con il browser. Nessun socket è aperto in ascolto. | RF-026j |
| 19-C16 | La lettura di un indirizzo di ritorno solleva `AuthenticationError`, con il motivo e senza richieste a Google, quando: lo `state` è diverso o manca; c'è `error=access_denied` (o un altro errore); manca `code`; il testo non è un indirizzo; l'indirizzo non è quello di ritorno atteso (schema, host o porta diversi). | RF-026j, RF-019 |
| 19-C17 | In ognuno dei casi di 19-C16 il messaggio dell'eccezione, la sua catena (`__cause__`, `__context__`) e i log non contengono l'indirizzo incollato, il valore di `code` né quello di `state`. | RNF-001d |
| 19-C18 | Spazi e a capo prima e dopo l'indirizzo incollato sono ignorati: l'esito è lo stesso dell'indirizzo senza. | RF-026j |
| 19-C19 | L'elenco delle opzioni di `pynteracta auth login`, `auth status` e `auth logout` è identico a quello precedente alla spec. | RF-026j, RF-026a |
| 19-C20 | Con i suggerimenti forniti da chi chiama, i messaggi di sessione assente, `invalid_grant`, `invalid_client`, `keyring` non installato e portachiavi non disponibile contengono il suggerimento corrispondente e non contengono `pynteracta auth login`, `--replace-client-secret`, `--google-token` né `pynteracta[google]`. Senza suggerimenti, gli stessi messaggi non contengono nessuna di quelle stringhe. | RF-026k |
| 19-C21 | Per gli stessi cinque casi, i messaggi sollevati dal login, dal rinnovo e dal logout di `pynteracta` sono identici, carattere per carattere, a quelli precedenti alla spec. | RF-026k, RF-026c |
| 19-C22 | Le richieste a token endpoint, userinfo e revoca fatte con il trasporto pubblico portano lo `User-Agent` indicato da chi chiama; senza indicazione, `pynteracta/<versione>`. Nessuna porta un token Interacta. | RF-026h |
| 19-C23 | Con audit, corpi dell'audit e un hook attivi sul trasporto pubblico, durante flusso generico, login senza browser, rinnovo e revoca: le chiamate a Google compaiono in audit log e hook con metodo, URL e stato e senza corpo di richiesta né di risposta; i valori di refresh token, authorization code, verificatore PKCE, client secret e access token non compaiono in log applicativi, audit log, dati passati agli hook né messaggi di eccezione, anche quando Google risponde con un errore. | RNF-001, RNF-001c, RNF-001d, RF-017, RF-018 |
| 19-C24 | L'email dell'account non compare nei log applicativi durante flusso generico, salvataggio, stato, rinnovo ed eliminazione di una sessione. | RNF-012, RNF-001 |
| 19-C25 | Una voce di sessione scritta con il nome e il contenuto usati prima della spec (servizio `pynteracta`, voce per tenant e profilo) è letta da `InteractaClient(profile_name=...)`, che rinnova e scambia senza invocare il browser; dopo un login di `pynteracta` il portachiavi contiene voci con gli stessi nomi e gli stessi campi di prima. | RF-026, RF-026b, RNF-012a |
| 19-C26 | Le firme di `login`, `status`, `logout` e `session_token_provider` di `pynteracta.google_login` e i campi dei loro risultati sono identici a quelli precedenti alla spec. | RF-026f |
| 19-C27 | Ogni nome dell'interfaccia pubblica del login è importabile dal modulo indicato nella pagina di riferimento e compare nell'elenco dei nomi esportati di quel modulo; un test confronta nomi e firme con una fotografia salvata e fallisce se differiscono. | RF-026h |
| 19-C28 | In un ambiente senza `keyring` installato, `import pynteracta` e l'importazione dei moduli pubblici del login riescono; l'apertura del portachiavi solleva `ConfigurationError` con il suggerimento di chi chiama. | RF-026g, RF-026k, RNF-005 |
| 19-C29 | Le dipendenze di base e gli extra dichiarati dal pacchetto sono identici a quelli precedenti alla spec. | RF-026g |
| 19-C30 | `uv run mkdocs build --strict` passa; la pagina di riferimento elenca i nomi pubblici; `docs/authentication.md` ha la sezione sull'uso da un altro pacchetto, con l'avvertenza sulla revoca; `README.md` e `docs/index.md` citano il login riusabile senza numeri di versione. | RF-026h |
| 19-C31 | I test marcati con i criteri delle spec 10, 12 e 13 passano senza che le loro asserzioni su messaggi, voci del portachiavi, scritture del profilo e richieste a Google siano modificate. | RF-026, RNF-012 |

## Casi limite

- Scope ripetuti nell'elenco → passano come dati: il consenso li contiene come indicati
  (19-C01).
- La persona concede solo alcuni degli scope chiesti → il login riesce e il risultato riporta
  quelli concessi; se bastano lo decide chi chiama (19-C03).
- Google scrive gli scope concessi in forma estesa (per `email` l'indirizzo completo) →
  riportati così come arrivano, senza traduzione (19-C03).
- Scope che non consentono di leggere l'email → login riuscito, account sconosciuto nello stato
  (19-C04, 19-C11).
- Convalida di chi chiama fallita dopo il login → chi chiama non salva: il portachiavi è
  identico a prima, perché il flusso non lo ha toccato (19-C03).
- La persona incolla un indirizzo di un altro login (un tentativo precedente) → `state` diverso,
  errore senza richieste (19-C16).
- La persona incolla solo il codice, o un testo qualunque → errore, senza che il testo compaia
  nel messaggio (19-C16, 19-C17).
- Sulla macchina dove la persona apre il browser un altro programma ascolta sulla porta del
  ritorno → quel programma riceve il codice, che senza il verificatore PKCE non si può
  scambiare; il login non prosegue finché la persona non incolla l'indirizzo.
- Due pacchetti con lo stesso client e lo stesso account, uno revoca → decade il consenso al
  client, quindi anche la sessione dell'altro, che al rinnovo riceve `invalid_grant` e l'invito
  al login (19-C13); la documentazione lo dice (19-C30).
- Un pacchetto elimina la propria sessione o dimentica il proprio client secret → sessione e
  secret dell'altro restano (19-C07, 19-C08, 19-C14).
- Chi chiama usa come servizio `pynteracta` → nulla lo impedisce; la documentazione chiede un
  nome proprio, e i nomi delle voci di `pynteracta` non sono interfaccia pubblica.
- Voce di sessione con contenuto non leggibile → risulta assente, come oggi (19-C11, 19-C13).
- `keyring` non installato nel pacchetto che chiama → errore di configurazione con il suo
  suggerimento, non con quello di `pynteracta` (19-C28).
- Rinnovo quando Google manda un refresh token nuovo mentre un altro processo rinnova → ognuno
  ottiene il suo access token; il refresh token non cambia, o cambia per entrambi, come oggi
  (19-C12).

## Dati personali e segreti

- **Refresh token e client secret**: `pynteracta` li scrive solo nel portachiavi di sistema, nel
  servizio e nella voce indicati da chi chiama; restano fino all'eliminazione o alla revoca.
  Il flusso generico li consegna a chi chiama, che ne risponde: se li custodisce fuori dal
  portachiavi lo fa con regole proprie, fuori da `pynteracta`. Mai in log, audit log, hook o
  messaggi di eccezione.
- **Authorization code, verificatore PKCE, `state`, access token**: solo in memoria per la
  durata del login o del rinnovo. L'**indirizzo di ritorno incollato** contiene codice e
  `state`: è trattato come un segreto, mai registrato né riportato in un errore.
- **Email dell'account**: nel risultato del login e, se chi chiama salva, nella voce della
  sessione; compare nello stato, mai nei log applicativi. Si legge solo se gli scope scelti da
  chi chiama lo consentono: `pynteracta` non chiede `email` per conto suo.
- **Scope concessi e durata dell'access token**: non sono segreti né dati personali; stanno nel
  risultato, non sono salvati nel portachiavi.
- **Chiamate a Google**: registrate con metodo, URL e stato, senza corpi, anche con l'audit e i
  corpi dell'audit accesi da chi chiama.
- **File JSON del client**: come oggi, letto una volta, mai copiato né riportato.
- Per chi usa `pynteracta` non cambia alcun dato trattato né il luogo in cui sta (PRD §6).

## Requisiti nuovi

Sottorequisiti di RF-026, RNF-012 e RNF-001, con id provvisori; entrano nel PRD con il task di
chiusura. RF-026f va precisato: oltre alle funzioni su un profilo, è pubblica l'interfaccia di
RF-026h.

- RF-026h. Interfaccia pubblica del login Google per altri pacchetti: funzioni di base del
  protocollo (PKCE e `state`, indirizzo di consenso, ascolto su loopback, lettura dell'indirizzo
  di ritorno incollato, scambio del codice, rinnovo, email dell'account, revoca, file del
  client), portachiavi di sistema e trasporto per gli endpoint di Google con `User-Agent`,
  tempo massimo, hook e audit di chi chiama. È dichiarata in una pagina di `docs/api/` e
  nell'elenco dei nomi esportati dai moduli, ed è protetta da un test su nomi e firme; una
  modifica incompatibile passa da una spec e porta una nota di rottura nel changelog.
- RF-026i. Flusso generico di login senza Interacta: gli scope li indica chi chiama (esattamente
  quelli, predefinito `email`, elenco vuoto rifiutato); il risultato contiene token, email se
  disponibile, scope concessi come li scrive Google e durata dell'access token; nulla è salvato.
  La sessione nel portachiavi si gestisce a passi separati (salvare, stato, rinnovo,
  eliminazione, revoca), con servizio e voce scelti da chi chiama; il client secret sta nel
  servizio di chi chiama, per id del client. Il login di `pynteracta` usa lo stesso flusso.
- RF-026j. Login senza browser sulla stessa macchina, come funzione di libreria: indirizzo di
  consenso con ritorno su un loopback senza ascolto e lettura dell'indirizzo di ritorno
  incollato, con gli stessi controlli dell'ascolto. Nessun comando nella CLI di `pynteracta`.
- RF-026k. I messaggi d'errore del login portano i suggerimenti forniti da chi chiama (rifare il
  login, sostituire il client secret, portachiavi mancante); senza suggerimenti non citano
  comandi né pacchetti. Quelli di `pynteracta` restano invariati.
- RNF-012b. Il nome del servizio del portachiavi è scelto da chi chiama; servizi diversi non
  condividono voci. I portachiavi accettati (RNF-012a) e il divieto di ripiego su file valgono
  per ogni chiamante; `pynteracta` non offre custodia su file. Le voci di `pynteracta` restano
  nel servizio `pynteracta`, con i nomi di oggi.
- RNF-001d. L'indirizzo di ritorno incollato nel login senza browser non compare in log, audit
  log, hook, messaggi di eccezione né catena delle eccezioni. Il trasporto pubblico per gli
  endpoint di Google applica RNF-001 e RNF-001c qualunque configurazione scelga chi chiama.

Il §5 del PRD va precisato nella riga "Portachiavi di sistema" (servizio scelto da chi chiama)
e il §1 con una frase sul login riusabile da altri pacchetti.

## Fuori ambito

- La sessione in un file a permessi stretti → `pynteracta-dtm` (suo RNF-002). In `pynteracta`
  chiederebbe un ADR che modifichi RNF-012 e ADR 0002.
- Un'opzione di `pynteracta auth login` per incollare l'indirizzo di ritorno.
- Il client secret condiviso tra pacchetti, e i nomi delle voci di `pynteracta` nel portachiavi
  come interfaccia pubblica.
- La scelta degli scope per BigQuery, il controllo che gli scope concessi bastino, la convalida
  dell'account presso BigQuery, i codici di uscita e i comandi di login, stato e logout di
  `pynteracta-dtm` → sua spec dell'autenticazione.
- La cache in memoria dell'access token Google: chi chiama riceve la durata e decide.
- Gli scope concessi salvati nella sessione.
- Il resto del trasporto HTTP come interfaccia pubblica.
- Il flusso device code, il login con service account verso servizi Google, un client OAuth
  distribuito con il pacchetto (PRD §7).
- Il confronto tra scope chiesti e concessi dentro `pynteracta`.
- Il rilascio (fase RELEASE di `WORKFLOW.md`) e la versione minima che `pynteracta-dtm` dichiara.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Flusso generico che restituisce i token senza salvare; salvataggio, stato, rinnovo ed eliminazione come passi separati sul portachiavi | Flusso che salva da sé dopo una convalida passata da chi chiama; solo funzioni di base, con l'orchestrazione rifatta in ogni pacchetto | `pynteracta` convalida su Interacta tra i due passi senza un meccanismo in più; `pynteracta-dtm` sul server può custodire altrove senza che `pynteracta` conosca il file; nessuna copia dell'orchestrazione |
| Lettura dell'indirizzo di ritorno incollato come funzione di libreria in `pynteracta`, senza comandi nuovi | Anche un'opzione di `auth login`; tutto in `pynteracta-dtm` | Controllo di `state` ed estrazione del codice sono la parte delicata del flusso: restano in un posto solo. La CLI di `pynteracta` non cambia, come chiede il vincolo della spec |
| La custodia su file resta fuori, in `pynteracta-dtm` | Custodia su file in `pynteracta`, con un ADR | RNF-012 e ADR 0002 restano come sono; il bisogno è del solo server di `pynteracta-dtm` |
| Client secret uno per pacchetto: il servizio del portachiavi è un parametro | Secret condiviso nella voce di `pynteracta`; scelta lasciata a chi chiama con i nomi delle voci di `pynteracta` pubblici | I pacchetti restano indipendenti: dimenticare il secret in uno non rompe l'altro, e i nomi delle voci di `pynteracta` restano interni. Costo: il secret si fornisce una volta per pacchetto |
| Il consenso chiede solo gli scope indicati; `email` non è aggiunto | `email` sempre aggiunto | Scope minimo deciso da chi chiama; l'email resta un dato facoltativo |
| Gli scope concessi sono riportati come li scrive Google | Fallire se ne manca uno; non riportarli | `pynteracta` non deve conoscere gli alias degli scope di Google né il servizio a cui servono; chi chiama sa quale gli è indispensabile |
| Scambio e rinnovo riportano la durata dell'access token; nessuna cache in `pynteracta` | Cache in memoria offerta da `pynteracta`; durata non riportata | A `pynteracta-dtm` serve per non rinnovare a ogni chiamata; la cache dipende da come usa le librerie di Google, quindi è sua. Proposta durante il riassunto e confermata dal maintainer il 2026-12-08 |
| Suggerimenti dei messaggi forniti da chi chiama; senza, nessun comando citato | Messaggi di `pynteracta` più un codice stabile dell'errore; entrambi | Chi usa un altro pacchetto non deve leggere comandi di `pynteracta`; i tipi di errore bastano a scegliere il codice di uscita |
| Pubblico solo il modo di ottenere il trasporto per gli endpoint di Google | Trasporto HTTP pubblico per intero; trasporto nascosto dentro ogni funzione | Non congela le parti che servono solo a Interacta; chi chiama riusa connessione, hook e audit e si presenta con il proprio `User-Agent` |
| Interfaccia dichiarata in `docs/api/` e negli elenchi dei nomi esportati, con un test su nomi e firme | Solo documentazione ed elenchi | `pynteracta-dtm` dichiara una versione minima e importa solo nomi pubblici: una rottura involontaria deve far fallire un test qui |
| Nessun ADR: requisiti nuovi come sottorequisiti di RF-026, RNF-012 e RNF-001 | Un ADR per l'apertura del login ad altri pacchetti | Nulla di ciò che PRD e ADR decidono cambia: stesso scope per `pynteracta`, stessa custodia. Confermato dal maintainer il 2026-12-08 |
| Documentazione: pagina di riferimento, sezione in `docs/authentication.md`, riga in README e home | Solo riferimento generato dalle docstring | L'avvertenza sulla revoca e l'ordine dei passi non stanno in una firma |

## Verifica manuale

I test automatici simulano Google, il browser e il portachiavi. Si provano a mano su macOS, con
il client "Desktop" dell'ente, perché dipendono dal consenso reale di Google e dal Portachiavi:

1. `pynteracta auth login --google`, `auth status` e un comando di lettura: tutto come prima.
2. Da uno script di prova, non versionato: flusso generico con `email` più un altro scope,
   sessione salvata in un servizio e in una voce propri, rinnovo riuscito; poi `auth status
   --check` di `pynteracta`, che deve continuare a riuscire con la sua sessione.
3. Dallo stesso script: login senza browser, aprendo l'indirizzo di consenso in un browser e
   incollando l'indirizzo di ritorno; scambio riuscito.

Gli esiti si riportano qui, senza token, codici né segreti.

Esiti (2026-12-09, maintainer, macOS, tenant dell'ente, client "Desktop" dell'ente, codice del
branch; dettaglio in T14):

1. Riuscita. Una sessione salvata dalla versione precedente è letta e rinnovata senza nuovo
   login; `auth login --google` fa le stesse chiamate nello stesso ordine e dà gli stessi
   messaggi, con il client secret letto dal portachiavi; `auth status` e `users me` riusciti.
2. Riuscita. Flusso generico con `email` e lo scope di sola lettura di BigQuery: entrambi
   concessi, sessione salvata in un servizio e in una voce propri, rinnovo senza browser. La
   voce non è visibile dal servizio di `pynteracta`, e `auth status --check` continua a
   riuscire con la sessione di `pynteracta`, rinnovo su Google compreso.
3. Riuscita. Indirizzo di consenso aperto nel browser, indirizzo di ritorno incollato e
   accettato, scambio del codice riuscito; nulla salvato.

La sessione di prova è stata eliminata senza revoca; dopo, la sessione di `pynteracta` si
rinnova ancora. Google scrive gli scope concessi in forma propria (`email` come
`https://www.googleapis.com/auth/userinfo.email`, più `openid`) e in un ordine che cambia da
una risposta all'altra: chi controlla che bastino li confronta come insieme. Nei log comparsi
durante le prove ci sono solo metodo, URL, stato e nome della voce del portachiavi: nessun
token, codice, secret o email.

19-C31 si dimostra con l'esecuzione dei test esistenti e, alla verifica, con la lettura delle
differenze sui loro file: che un'asserzione non sia stata allentata non si prova con un test.

## Revisioni

- 2026-12-09, dopo la verifica ([verifica.md](verifica.md), problemi P1…P5), approvate dal
  maintainer con i task T16 e T17. Nessun criterio nuovo; precisati:
  - "Chi la usa": le righe di log seguono la configurazione di structlog di chi chiama, e
    senza configurazione escono sullo standard output. 19-C30 comprende questa indicazione
    nelle due pagine, e quella che il portachiavi si apre con la funzione pubblica.
  - 19-C10 vale anche per un portachiavi costruito direttamente dal suo tipo pubblico, non
    solo per la funzione che lo apre.
  - 19-C14: una voce dal contenuto non leggibile non ha nulla da revocare; la revoca non
    chiama Google e la elimina comunque.
  - 19-C16: un codice d'errore di Google che non ha la forma attesa, compreso uno seguito da
    un a capo, è riportato come errore sconosciuto; uno `state` atteso vuoto non corrisponde a
    nessun indirizzo.

## Domande aperte

Nessuna.
