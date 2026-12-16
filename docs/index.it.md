# pynteracta

> *pynteracta è un client Python non ufficiale, di terze parti, per la piattaforma Interacta™ di
> Dinova S.r.l. / Maggioli S.p.A. Non è sponsorizzato né approvato dal produttore.*

`pynteracta` è una libreria e una CLI per Python 3.12+ che offrono un'interfaccia pythonica e
tipizzata all'API REST di Interacta (`external_v2`). È sincrona, con accesso completo in lettura e
una superficie di scrittura che cresce un gruppo di risorse alla volta; la versione corrente e i
suoi contenuti sono elencati nel
[changelog](https://github.com/simodalla/pynteracta/blob/main/CHANGELOG.md).

## Cosa contiene { #whats-included }

- **Autenticazione**: JWT assertion RS512 del service account, con ciclo di vita del token e
  cache su file o in memoria (permessi POSIX `0o600`/`0o700` imposti), e OAuth2 di Google:
  l'accesso si fa una volta dal browser (`auth login --google`, con l'extra
  `pynteracta[google]`; la sessione resta nel portachiavi di sistema e si rinnova da sola),
  oppure si scambia un access token Google che si ha già.
- **Login Google riutilizzabile**: altri pacchetti possono riusare l'accesso con Google per i
  propri servizi Google, con i propri scope e le proprie voci nel portachiavi di sistema,
  attraverso un'[interfaccia pubblica e stabile](getting-started/authentication.md#using-the-google-login-from-another-package).
- **Risorse in lettura**: `auth`, `users`, `posts`, `communities`, `catalogs`, `attachments`,
  `tasks`, `groups`, `hashtags`, `admin_manage` (form di gestione e modifica). Ogni risposta è
  avvolta in una facade scritta a mano, con `.raw` come escape hatch verso il DTO generato.
- **Scritture**: `tasks` creazione, modifica ed eliminazione; `posts` personalizzati creazione,
  modifica, copia, dati personalizzati, osservatori, allegati, eliminazione e marcatura per la
  cancellazione, commenti, transizioni di workflow e dati delle schermate; post evento
  creazione, modifica, copia (date, fuso orario, luogo, invitati, copertina) e risposta
  all'invito; `users` dell'area admin creazione, modifica, eliminazione e credenziali; `groups`
  dell'area admin creazione, modifica, eliminazione e membri; `catalogs` dell'area admin e
  relative voci creazione, modifica, eliminazione logica e ripristino; modifica del workspace
  dall'area admin (nome, descrizione, membri, ruoli, copertina e logo). Nella libreria
  (argomenti espliciti più le varianti `*_raw`) e nella CLI (`tasks create|edit|delete`,
  `posts create|edit|copy|comment|delete|workflow-execute|…`,
  `posts create-event|edit-event|copy-event|participate`,
  `users create|edit|edit-credentials|delete`, `groups create|edit|edit-members|delete`,
  `catalogs create|edit|delete|restore` e le varianti `*-entry`, `admin-manage
  edit-workspace`, con conferma per i comandi distruttivi). L'optimistic concurrency emerge
  come `ConcurrencyError` / codice di uscita `9`; una scrittura che fallisce con esito
  sconosciuto non viene mai ripetuta in automatico.
- **Caricamento degli allegati**: `client.attachments.upload()` invia un file allo storage del
  tenant e restituisce un riferimento che le scritture di post, commenti e task accettano; nella
  CLI `--attach` sui comandi di scrittura, `attachments upload` e `posts edit-attachments`.
- **Server MCP locale**: `pynteracta mcp serve` (con l'extra `pynteracta[mcp]`) permette a un
  client MCP come Claude Desktop o Claude Code di cercare e leggere post, community e cataloghi
  con i tuoi permessi e, con i gruppi di scrittura che accendi, di scrivere task, commenti, post
  e transizioni di workflow, solo nelle community che consenti, con un tetto alle scritture e una
  modalità dry run. Gira sul tuo computer via stdio; vedi la [guida](guides/mcp-server.md).
- **Server MCP di rete**: gli stessi strumenti via HTTP nella rete della tua organizzazione, con
  i gruppi di scrittura che chi lo gestisce accende
  (`pynteracta mcp serve --transport http`): ogni persona accede con il proprio account Google
  attraverso il server, che agisce con i suoi permessi; Claude Code si collega direttamente,
  Claude Desktop attraverso il ponte locale `pynteracta mcp bridge`. Vedi la
  [guida per chi gestisce il server](guides/mcp-network-server.md) e la
  [guida per i colleghi](guides/mcp-bridge.md).
- **Filtri e ordinamento**: argomenti e opzioni della CLI selezionati per post e utenti, filtri
  sui campi personalizzati e sui campi delle schermate di workflow, un filter builder basato
  sulle etichette, convalida facoltativa rispetto alla definizione dei post della community.
- **Lazy pagination**: gli helper `iterate*()` scaricano le pagine quando servono; la CLI offre
  `--all`, `--page-token` e `--count`.
- **Configurazione su 4 livelli**: valori predefiniti → profili del file di configurazione →
  variabili d'ambiente `PYNTERACTA_*` → opzioni della CLI.
- **Log strutturati** con redaction dei token, più un audit log facoltativo delle chiamate API.
- **CLI Typer** con output `table` / `json` / `yaml`, selezione con `--full` / `--fields`, link
  diretti con `--web-url` ed esportazione con `--export` in csv/json/yaml/parquet.

## Cosa resta fuori, per ora { #whats-out-of-scope-for-now }

- Un server MCP raggiungibile da internet; l'eliminazione dei post, la marcatura per la
  cancellazione e l'area admin attraverso MCP.
- Client asincrono, altri metodi di autenticazione (OAuth2 Microsoft, utente e password),
  retry/backoff automatico: sono nella sezione *Deferred / future* della roadmap, senza una
  versione prevista.
- Semver rigoroso 1.0.

## Collegamenti rapidi { #quick-links }

- [Primi passi](getting-started/quickstart.md): operativi in 5 minuti.
- [Riferimento della CLI](usage/cli/index.md): tutti i comandi, le opzioni e i codici di uscita, con
  esempi.
- [Ricette per la CLI](examples/cli-recipes.md): lavori completi dal terminale.
- Guide: [Filtrare e ordinare i post](guides/filtering-posts.md),
  [Filtrare e ordinare gli utenti](guides/filtering-users.md),
  [Server MCP locale](guides/mcp-server.md), [Server MCP di rete](guides/mcp-network-server.md),
  [Collegarsi al server MCP di rete](guides/mcp-bridge.md).
- [Autenticazione](getting-started/authentication.md), [Configurazione](getting-started/configuration.md),
  [Audit log](usage/logging.md), [Costruzione degli URL](usage/urls.md).
- [Riferimento API](api/client.md): documentazione dei moduli generata in automatico, una pagina
  per risorsa.
- [Test](development/testing.md) e [Flusso di sviluppo](development/development-workflow.md).

!!! note "Riferimento API in inglese"
    Il riferimento API resta in inglese, perché è generato dalle docstring del codice.
