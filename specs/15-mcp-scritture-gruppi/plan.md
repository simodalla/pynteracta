# Piano 15 – Scritture del server MCP accese a gruppi: commenti, post custom e workflow

Stato: approvato
Precisato il 2026-12-02 con gli esiti di T01 ([verifiche](../bozze/verifiche-spec-15.md)):
`fields.py` (tipi, conversioni, forma d'ingresso, `notifies`, `creates_comment`), `edit_post`
(`draft`, `null`), screen non modificabile, delta come lista, test di 15-C45…15-C48
Spec: [spec.md](spec.md)

## Panoramica

Il server MCP guadagna una **politica delle scritture** unica per i due trasporti: un oggetto
immutabile con gruppi accesi, allowlist, tetto e modalità di prova, costruito all'avvio dalla
riga di comando (stdio) o dalle impostazioni di rete (rete), e un **contatore del tetto** in
memoria con una chiave per sessione: costante su stdio, il `sub` di Google in rete, azzerato da
una pausa senza chiamate. Ogni strumento di scrittura segue lo stesso schema di `edit_task`:
controlla gli argomenti, rilegge ciò che serve (community per l'allowlist, dati da rimandare,
definizione dei campi), valida, **costruisce il corpo** con `build_write_body` e lo valida
contro il DTO generato, poi passa metodo, percorso e corpo a una sola funzione di invio del
contesto. Quella funzione, in prova, restituisce il corpo; altrimenti consuma il tetto, segna
`WritePhase` e chiama il metodo `*_raw` della libreria. La patch dei post passa dalla CLI a un
modulo interno condiviso (`_post_patch.py`, come `_task_patch.py`). Il Markdown diventa delta
con `mistune` (nuova dipendenza dell'extra `mcp`) e il delta torna Markdown con un convertitore
nostro. La validazione dei campi custom e di screen è codice nuovo, con una cache delle voci di
catalogo per server. Gli errori di conflitto e di esito sconosciuto prendono il suggerimento
dallo strumento che scrive. La libreria (`api/`, `models/`) non cambia. Il primo task esegue le
verifiche sul campo (15-C40), perché alcune forme (metadati dei campi di screen, formato di
scrittura di date e link, resa del delta) le conferma solo il tenant.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/_post_patch.py` | nuovo | Patch dei post, spostata da `cli/posts_write.py`: `to_write_value(s)`, `edit_base`, `copy_base`, `screen_base`, `merge_custom_data`, costanti dei formati (`DELTA = 1`, `PLAIN_TEXT = 2`). Nessun import della CLI né di fastmcp |
| `src/pynteracta/cli/posts_write.py` | modificato | Importa le funzioni da `_post_patch` e le lascia importabili con gli stessi nomi (i test della CLI non cambiano, 15-C42) |
| `src/pynteracta/mcp_server/writes.py` | nuovo | `WriteGroup` (`tasks`, `comments`, `posts`, `workflow`, in quest'ordine), `WritePolicy` (gruppi, allowlist, tetto, prova; `parse_groups`, `parse_communities`, `check()` che rifiuta gruppi sconosciuti e gruppi senza allowlist con `ConfigurationError`), `WriteBudget` (contatori per chiave, `remaining`, `consume`, `touch`, azzeramento dopo `idle_timeout` con orologio iniettabile; `idle_timeout=None` su stdio). Non importa fastmcp |
| `src/pynteracta/mcp_server/delta.py` | nuovo | `markdown_to_delta(text) -> str` (JSON `{"ops": [...]}`) con `mistune` in modalità AST e un renderer nostro del sottoinsieme; `delta_to_markdown(delta) -> tuple[str, bool]` (testo e `formatting_lost`), che accetta il delta come `{"ops": [...]}` (descrizioni) o come sola lista `[...]` (campi `DELTA_AREA`, verifiche di T01). Importa `mistune` solo dentro le funzioni |
| `src/pynteracta/mcp_server/fields.py` | nuovo | Validazione e conversione dei campi: `FieldSpec` (id, etichetta, tipo, obbligatorietà, voci di `enumValues`, `entity_kind` di un `GENERIC_ENTITY_LIST` da `metadata.generic_entity_list_config_id` con `catalog_id` da `metadata.catalog_id`, `notifies` da `sends_notifications`, `creates_comment` da `generate_post_comment`) ricavata dalla definizione dei post o da `screen.fieldMetadatas` (stesse chiavi, senza `readonly`); `validate_values(specs, values, *, check_required)` → valori nella forma di scrittura (Markdown → delta per `DELTA_AREA`, ISO con offset → epoch in ms per `DATETIME`, URL → `{"url": …}` per `LINK`, `DATE` com'è, `null` conservato) o `ArgumentError` con id, etichetta e motivo, mai il valore; `to_input_value(spec, value)` per le letture (epoch → ISO con offset locale, oggetto link → URL o `{"url", "label"}`, delta → Markdown, riferimenti → id); `CatalogCache` per i soli `GENERIC_ENTITY_LIST` di catalogo (voci per chiave di sessione e catalogo, TTL 300 s, una rilettura alla prima voce mancante); le voci di `ENUM*` dagli `enumValues` |
| `src/pynteracta/mcp_server/tools_posts.py` | nuovo | Strumenti dei gruppi `comments`, `posts`, `workflow` (`add_comment`, `create_post`, `edit_post`, `get_post_for_edit`, `find_post_by_client_uid`, `execute_workflow_operation`, `edit_workflow_screen`, `get_workflow_screen`), con descrizioni e annotazioni; registrazione per gruppo |
| `src/pynteracta/mcp_server/tools_write.py` | modificato | Task: allowlist (se data), invio dalla funzione comune del contesto (prova compresa), `_PEOPLE` allineato all'ADR 0005, suggerimenti di conflitto ed esito sconosciuto dati alla `WritePhase`; `WRITE`, `DESTRUCTIVE` e `_PEOPLE` condivisi con `tools_posts.py` |
| `src/pynteracta/mcp_server/tools_read.py` | modificato | `get_post_capabilities` sempre attivo; descrizione di `get_current_identity` (campi nuovi delle scritture) |
| `src/pynteracta/mcp_server/results.py` | modificato | Riduzioni nuove: capacità del post, scrittura di post e commento, dati modificabili, screen, esito di transizione e di screen, risultato in prova; identità con i campi delle scritture |
| `src/pynteracta/mcp_server/errors.py` | modificato | Categorie `write_not_allowed` e `write_limit_reached` con i loro suggerimenti; `WritePhase` con `conflict_hint` e `outcome_hint` dati dallo strumento (predefiniti: quelli dei task di oggi); `unknown_outcome_error()` usa il suggerimento della fase |
| `src/pynteracta/mcp_server/server.py` | modificato | `ServerContext` con `policy`, `budget`, `catalogs`; `check_community()` (allowlist), `send_write()` (prova, tetto, `WritePhase.begin`, invio), `identity()` (campi della sorgente più quelli delle scritture); `server_instructions(policy, mode)`; avvisi del service account con i gruppi; `create_server(..., policy=...)`; `_register` per gruppo |
| `src/pynteracta/mcp_server/sources.py` | modificato | `ClientSource.budget_key()`: `"local"` per `ProfileSource`, il `sub` della persona per `PersonSessions`; `identity_fields()` senza `task_writes_enabled` |
| `src/pynteracta/mcp_server/rate_limit.py` | modificato | `WriteActivityMiddleware`: a ogni chiamata di uno strumento in rete segna l'attività della persona nel `WriteBudget`, prima del limite di frequenza (anche una chiamata rifiutata conta come attività) |
| `src/pynteracta/mcp_server/http_settings.py` | modificato | Chiavi `enable_writes`, `write_communities` (elenchi: virgole nella variabile, lista TOML nel file), `max_writes` (intero ≥ 1), `dry_run_writes` (`true`/`false` nella variabile, booleano nel file), con la precedenza esistente; `HttpSettings.policy` |
| `src/pynteracta/mcp_server/http_server.py` | modificato | Contesto con la politica e il contatore per persona (idle = `session_idle_timeout`); istruzioni da `server_instructions`; registrazione degli strumenti dei gruppi accesi; `WriteActivityMiddleware` |
| `src/pynteracta/mcp_server/__init__.py` | modificato | `serve()` e `build_server()` con `enable_writes`, `write_communities`, `max_writes`, `dry_run_writes`; `enable_task_writes` resta e aggiunge `tasks`; su stdio la politica viene solo dagli argomenti; in rete gli argomenti entrano tra le opzioni delle impostazioni; cade il rifiuto di `--enable-task-writes` in rete |
| `src/pynteracta/cli/mcp.py` | modificato | Opzioni `--enable-writes`, `--write-communities` (ripetibili, con virgole), `--max-writes`, `--dry-run-writes`, valide nei due trasporti, fuori dal pannello "Network server"; help in inglese |
| `pyproject.toml`, `uv.lock` | modificati | `mistune>=3.1,<4` nell'extra `mcp` e nel gruppo di sviluppo che già porta l'extra |
| `tests/unit/test_post_patch.py` | nuovo | Funzioni di `_post_patch` importate dal modulo nuovo |
| `tests/unit/test_mcp_writes.py` | nuovo | Politica, parsing, contatore e azzeramento |
| `tests/unit/test_mcp_delta.py` | nuovo | Tabella dei casi Markdown ↔ delta |
| `tests/unit/test_mcp_fields.py` | nuovo | Validazione dei campi e cache dei cataloghi |
| `tests/unit/test_mcp_server_posts.py` | nuovo | Strumenti di commenti, post e workflow su stdio |
| `tests/unit/test_mcp_write_groups.py` | nuovo | Elenchi per combinazione (snapshot), strumenti vietati, avvio, identità, istruzioni |
| `tests/unit/test_mcp_http_writes.py` | nuovo | Rete: impostazioni, parità con stdio, tetto per persona, log |
| `tests/unit/test_mcp_server_write.py`, `test_mcp_server_read.py`, `test_mcp_server_sources.py`, `test_mcp_server_startup.py`, `test_mcp_http_tools.py`, `test_mcp_http_startup.py`, `test_cli_mcp.py`, `test_mcp_server_errors.py` e snapshot `.ambr` | modificati | Aggiornati dove la spec cambia il comportamento (identità, 13 letture, `--enable-task-writes` in rete, descrizioni dei task); nessun test cancellato |
| `tests/unit/mcp_helpers.py`, `mcp_http_helpers.py` | modificati | Payload e helper per post, commenti, capacità, screen; connessione con una politica data |
| `docs/guides/mcp-server.md`, `docs/guides/mcp-network-server.md`, `docs/cli.md`, `docs/api/mcp_server.md`, `docs/index.md`, `README.md` | modificati | Documentazione della spec |
| `specs/bozze/verifiche-spec-15.md` | nuovo | Esiti delle verifiche sul campo (15-C40) |
| `specs/prd.md`, `CLAUDE.md`, `ROADMAP.md`, `PROGRESS.md`, `specs/00-partenza/partenza.md` | modificati | Chiusura (task finale): requisiti nuovi e precisati, mappa dei moduli, M39 |

## Modello dati e migrazioni

Nessun dato persistente. In memoria:

- `WritePolicy` (immutabile): `groups: frozenset[WriteGroup]`, `communities: frozenset[int]`,
  `max_writes: int` (20), `dry_run: bool`. Gruppi sconosciuti, id non interi, `max_writes < 1`
  e gruppi oltre `tasks` senza allowlist → `ConfigurationError` all'avvio.
- `WriteBudget`: `dict[chiave, (scritture, ultima_attività)]` con un lock; chiave `"local"` su
  stdio, il `sub` in rete. Una voce scaduta (`now - ultima_attività > idle_timeout`) è tolta alla
  lettura successiva o a una pulizia periodica nelle chiamate; nessuna voce su stdio scade.
- `CatalogCache`: `dict[(chiave, catalog_id), (insieme di id, letto_alle)]`, TTL 300 s; voci
  scadute tolte alla lettura. Serve ai soli `GENERIC_ENTITY_LIST` di catalogo; le voci di
  `ENUM`, `ENUM_LIST` e `HIERARCHICAL_ENUM` stanno negli `enumValues` già letti. Chiave di sessione nella chiave della cache: in rete ogni persona
  vede solo le voci lette con i propri permessi.

## Flussi

Schema comune di uno strumento di scrittura (gruppi diversi da `tasks`):

```
strumento(args)
  write = WritePhase(conflict_hint=..., outcome_hint=...)
  with ctx.session(write) as client:
      argomenti            → ArgumentError (validation), nessuna richiesta
      ctx.require_budget(group)          → write_limit_reached se il tetto è raggiunto (anche in prova)
      community = rilettura (post, form di modifica, task)   [create_post: dall'argomento]
      ctx.check_community(group, community) → write_not_allowed, nessuna scrittura
      riletture della patch (get_for_edit, screen, capabilities), definizione o screen
      fields.validate_values(...)        → validation, nessuna scrittura
      body = build_write_body(...) ; DTO.model_validate(body)
      return ctx.send_write(write, group, method, path, body, send=lambda: client.posts.*_raw(...),
                            result=riduzione)
          prova  → {"dry_run": true, "method", "path", "body"}  (tetto invariato)
          altrimenti → budget.consume(chiave) ; write.begin(method, path) ; send() ; riduzione
```

- **Task**: lo stesso schema senza `require_budget` e senza consumo; l'allowlist solo se data
  (rilettura del post per `create_task`, del task e del suo post per `edit_task` e
  `delete_task`); la prova restituisce il corpo, `null` per `delete_task`.
- **`add_comment`**: rilegge il post (`posts.get`) per la community; corpo `comment` (delta di
  `markdown_to_delta`), `commentFormat: 1`, `parentCommentId`, `clientUid` (`uuid4`); invio con
  `add_comment_raw`. Esito sconosciuto: `list_post_comments` e il `client_uid`.
- **`create_post`**: allowlist sulla community dell'argomento; definizione dei post
  (`communities.post_definition`) per validare `custom_fields` (obbligatori sui soli valori
  passati, nessun controllo con `draft` vero); corpo con `title`, `description` (delta), `descriptionFormat: 1`, `customData`,
  `draft`, `clientUid`; invio con `create_raw`. Esito sconosciuto: `find_post_by_client_uid` e
  il `client_uid`.
- **`edit_post`**: `posts.get_for_edit` (community per l'allowlist, base della patch con
  `_post_patch.edit_base`); unione chiave per chiave dei campi custom, `null` → `null` nel
  corpo (Interacta lascia com'è un campo assente e svuota un campo a `null`, verifiche di T01);
  validazione sul risultato unito, con gli obbligatori salvo che il post letto sia in bozza;
  `draft: true` nel corpo se e solo se il post letto è in bozza (senza, Interacta pubblica la
  bozza; con un post pubblicato risponderebbe `ALREADY_PUBLISHED`): `edit_base` resta quello
  della CLI, che non manda `draft`, e il server lo aggiunge dopo; descrizione nuova → delta e
  `descriptionFormat: 1`, altrimenti il delta letto;
  invio con `edit_raw(post_id, occ_token del modello, ...)`. Conflitto: `get_post_for_edit`.
- **`execute_workflow_operation`**: `posts.get` (community), `posts.capabilities` (transizione
  permessa; se `screen` della transizione è nullo non si legge lo screen); con screen,
  `posts.get_workflow_screen(post_id, operation_id=...)`, `_post_patch.screen_base`, unione,
  validazione contro i metadati dello screen; corpo `screenData`, `screenOccToken` del modello,
  `deltaAreaFormat: 1` se c'è un campo delta; invio con `execute_workflow_operation_raw`.
- **`edit_workflow_screen`**: `posts.get` (community), `posts.capabilities`
  (`can_edit_workflow_screen_data` falso → `validation`, senza leggere lo screen, che
  risponderebbe `403`), `posts.get_workflow_screen(post_id)`; screen senza campi → `validation`; base, unione, validazione; invio con
  `edit_workflow_screen_raw(post_id, screen_occ_token del modello, ...)`.
- **Letture di supporto**: `get_post_capabilities` (`posts.capabilities`),
  `get_post_for_edit` (`posts.get_for_edit`, descrizione e campi delta con `delta_to_markdown`),
  `get_workflow_screen` (`posts.get_workflow_screen`; senza `operation_id` prima
  `posts.capabilities`, e con `can_edit_workflow_screen_data` falso nessuna lettura dello screen
  e risultato con lo stato corrente e nessun campo), valori con `fields.to_input_value`, `find_post_by_client_uid`
  (`posts.get_by_client_uid`, `NotFoundError` → `{"post": null}`).
- **Errori**: `ctx.session` resta il punto unico di traduzione; `tool_error` usa
  `write.conflict_hint` per `conflict` e `write.outcome_hint` per `unknown_outcome` (con il
  `client_uid` già nel testo del suggerimento), e `unknown_outcome_error(write)` lo stesso.
  `write_not_allowed` e `write_limit_reached` nascono da due eccezioni nuove del server
  (`WriteNotAllowedError`, `WriteLimitReachedError`), tradotte come `ArgumentError`, prima di
  `write.begin`: mai esito sconosciuto.
- **Tetto in rete**: `WriteActivityMiddleware.on_call_tool` legge il `sub` dal token e chiama
  `budget.touch(sub)` per ogni chiamata, prima del limite di frequenza; `budget.remaining(sub)`
  azzera la voce se l'ultima attività è più vecchia di `session_idle_timeout`. La chiusura di una
  `PersonSession` non tocca il contatore.
- **Avvio su stdio**: `cli/mcp.py` → `serve(enable_writes=..., write_communities=...,
  max_writes=..., dry_run_writes=..., enable_task_writes=...)` → `WritePolicy.from_arguments`
  → `check()` → `create_server(policy=...)`. Le variabili `PYNTERACTA_MCP_*` e il profilo non
  sono letti per la politica.
- **Avvio in rete**: gli argomenti entrano nelle opzioni di `resolve_http_settings`, che le
  risolve con variabili e `[mcp_server]` e costruisce `HttpSettings.policy`; `check()` prima di
  aprire la porta.

## Interfaccia

Nessuna interfaccia grafica. Superficie verso chi usa il server e verso il modello:

- **CLI** (help in inglese): `mcp serve --enable-writes GROUPS --write-communities IDS
  --max-writes N --dry-run-writes`, ripetibili dove la spec lo dice; errori d'avvio con codice
  `2` e messaggio sullo standard error che nomina l'opzione.
- **Strumenti** (nomi, descrizioni e parametri in inglese, come gli esistenti): le descrizioni
  dicono gruppi, conferma della persona, Markdown accettato e formattazione persa,
  `unknown_outcome`, fonti degli id di persone (`_PEOPLE`: autore del post, autori dei commenti,
  persone della storia, assegnatari e osservatori dei task letti con `get_task`, identità
  corrente), e l'avvertenza sul contenuto di terzi dove restituiscono testo.
- **Errori**: formato fisso esistente (`[categoria] messaggio — What to do: ... (HTTP, request
  id)`); i messaggi di validazione dei campi nominano `field <id> (<etichetta>)` e il motivo.

## Configurazione

Nessuna variabile d'ambiente per stdio. In rete, con la precedenza esistente:

| Chiave `[mcp_server]` | Variabile | Predefinito |
|---|---|---|
| `enable_writes` (lista) | `PYNTERACTA_MCP_ENABLE_WRITES` (virgole) | `[]` |
| `write_communities` (lista di interi) | `PYNTERACTA_MCP_WRITE_COMMUNITIES` (virgole) | `[]` |
| `max_writes` (intero ≥ 1) | `PYNTERACTA_MCP_MAX_WRITES` | `20` |
| `dry_run_writes` (booleano) | `PYNTERACTA_MCP_DRY_RUN_WRITES` (`true`/`false`) | `false` |

La guida al server di rete riporta la tabella. Nessun file `.env` d'esempio da aggiornare.

## Sicurezza e dati personali

- **Token e segreti mai nei log**: nessun segreto nuovo. Il `client_uid` è un `uuid4`, non un
  segreto. I bearer e i token restano redatti come oggi.
- **Dati personali fuori dai log**: titoli, descrizioni, commenti, valori dei campi e corpi in
  prova compaiono solo nei risultati degli strumenti, mai in `_log`. I messaggi di validazione
  non ripetono i valori. In rete il `sub` non entra nei log (la chiave del contatore resta in
  memoria). Test 15-C39 con stringhe note a livello `DEBUG`.
- **Audit log**: le scritture passano dal trasporto come ogni richiesta; in rete l'avvio con
  `audit_log_bodies` resta rifiutato; in prova non parte nessuna richiesta di scrittura, quindi
  l'audit log non registra richieste mai inviate.
- **Nessuna operazione ripetuta**: una sola chiamata `*_raw` per strumento; nessuna rilettura
  dopo un `409`; `WritePhase.begin` subito prima dell'invio, come oggi, perché solo un errore
  della richiesta di scrittura diventi esito sconosciuto.
- **Scritture via MCP a gruppi, difese sul server**: registrazione per gruppo in `_register`;
  allowlist, tetto e validazione nel contesto e negli strumenti, prima di `send_write`; nessuno
  strumento chiama `delete`, `mark_as_erasable` o `admin_manage` (15-C06 lo controlla sui nomi e
  sui percorsi).
- **Canale stdio riservato al protocollo**: nessuna scrittura su stdout; gli errori d'avvio
  vanno sullo standard error come oggi.
- **Contenuto di terzi**: le istruzioni del server e le descrizioni lo ricordano; la guida spiega
  il rischio delle istruzioni malevole con le scritture accese.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `errors.py`, `tools_write.py` (`edit_task`, `create_task`, `delete_task`) | Testo completo di `conflict` e `unknown_outcome` per i task (oggi i test controllano solo il prefisso della categoria) | In `test_mcp_server_write.py`: il testo intero dell'errore di `edit_task` su `409` e su timeout, e di `unknown_outcome_error()`, uguale a quello di oggi; deve restare verde dopo i suggerimenti per strumento |
| `cli/posts_write.py` (`edit_base`, `screen_base`, `to_write_value(s)`, `merge_custom_data`, `copy_base`) | Già fissato da `test_cli_posts_write.py` (funzioni e comandi `posts edit`, `workflow execute`, `workflow edit-screen`) | Nessuno in più: quei test sono 15-C42 |
| `http_settings.resolve_http_settings` | Già fissato da `test_mcp_http_startup.py` (14-C13, 14-C14) | Nessuno in più |

## Strategia di test

Tutti i test sono senza rete: Interacta simulata con `respx`, server esercitato con il `Client`
in memoria di fastmcp su stdio e con gli helper di rete della spec 14 (`mcp_http_helpers`).

| Criterio | Test previsto | Tipo |
|---|---|---|
| 15-C01 | Server senza gruppi, nei due trasporti: 13 strumenti tutti `readOnlyHint`; chiamata diretta a `create_post`, `add_comment`, `execute_workflow_operation` → strumento sconosciuto (`test_mcp_write_groups.py`) | unitario |
| 15-C02 | Snapshot dell'elenco su stdio (nomi, descrizioni, schemi, annotazioni) per le sei combinazioni (`test_mcp_write_groups.ambr`) | unitario (snapshot) |
| 15-C03 | `--enable-task-writes`, `--enable-writes tasks` e i due insieme: elenchi uguali | unitario |
| 15-C04 | `mcp serve` via `CliRunner` con gruppo sconosciuto, id non intero, `--max-writes 0` e `abc`: codice `2`, opzione nel messaggio, nessuna rotta `respx` chiamata | unitario |
| 15-C05 | `comments`/`posts`/`workflow` senza allowlist: codice `2` e `--write-communities` nel messaggio, su stdio e con `--transport http` | unitario |
| 15-C06 | Per tutte le 16 combinazioni di gruppi: nessun nome con `delete_post`, `mark`, `admin`; chiamando ogni strumento con risposte simulate, nessuna richiesta a `delete-post`, `mark-post-as-erasable` o sotto `admin/` (rotte `respx` che falliscono il test) | unitario |
| 15-C07 | Su stdio con `PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES`, chiavi in `[mcp_server]` e nel profilo: nessuno strumento di scrittura elencato | unitario |
| 15-C08 | `resolve_http_settings` con la stessa chiave in file, variabile e opzione, per le quattro impostazioni; parsing di elenchi e booleani, valori non validi → `ConfigurationError` | unitario |
| 15-C09 | Rete con `--enable-task-writes` e con `--enable-writes` più allowlist: il server parte (helper della spec 14) e il client elenca le scritture | unitario |
| 15-C10 | Rete contro stdio per le sei combinazioni: elenchi uguali (salvo la descrizione già diversa di `get_current_identity`); per ogni strumento di scrittura, stessi risultati ed errori con le stesse risposte simulate. Sostituisce il test di 14-C02 e quello di 14-C06 | unitario |
| 15-C11 | `get_current_identity`: campi nuovi, nessun `task_writes_enabled`; `writes_remaining` `null` con i soli task, `max_writes - 2` dopo due `add_comment` partiti | unitario |
| 15-C12 | Istruzioni del server (`initialize`) senza gruppi e con gruppi, prova accesa e spenta; stesso testo nei due trasporti salvo la frase sull'identità | unitario |
| 15-C13 | Allowlist `[12]`: le cinque scritture su post o community `34` → `write_not_allowed`, nessuna rotta di scrittura chiamata; su `12` la scrittura parte | unitario |
| 15-C14 | Task con allowlist `[12]` su post della community `34` → `write_not_allowed`; senza allowlist come oggi (test esistenti di `test_mcp_server_write.py` verdi) | unitario |
| 15-C15 | `--max-writes 2`: una scrittura riuscita e una con `409`, poi la terza → `write_limit_reached` senza richiesta; rifiuti di validazione e allowlist prima non consumano; `create_task` parte ancora; prova con tetto raggiunto → `write_limit_reached` | unitario |
| 15-C16 | `WriteBudget` con orologio simulato: stdio senza azzeramento; rete con due `sub` separati, chiamata prima di `idle_timeout` che non azzera, azzeramento dopo; chiusura della `PersonSession` oltre il tetto di sessioni che non azzera; in rete con due persone simulate | unitario |
| 15-C17 | Con `--dry-run-writes`, per ogni strumento di scrittura (task compresi): `dry_run`, metodo, percorso e corpo attesi; riletture chiamate, rotte di scrittura mai chiamate, `writes_remaining` invariato; allowlist e validazione rifiutano | unitario |
| 15-C18 | `create_post` ed `edit_post`: campo sconosciuto, un caso di tipo sbagliato per ogni tipo, voce assente dagli `enumValues` e dal catalogo di un `GENERIC_ENTITY_LIST` di catalogo (anche dopo la rilettura della cache), forma sbagliata per un `GENERIC_ENTITY_LIST` di post e di persone, `FEEDBACK`, obbligatorio mancante → `validation` con id ed etichetta, senza il valore (stringa nota assente dal testo), nessuna scrittura; più test di `fields.py` | unitario |
| 15-C19 | `execute_workflow_operation` ed `edit_workflow_screen` con gli stessi casi contro i metadati dello screen | unitario |
| 15-C20 | Le descrizioni di `create_task`, `edit_task` e degli strumenti nuovi con id di persone contengono le fonti di `_PEOPLE`; nessuno strumento ha nome o descrizione di ricerca di persone (`search_user`, `list_users`, `list_groups`) | unitario |
| 15-C21 | Ogni descrizione degli strumenti di scrittura contiene la richiesta di conferma e l'indicazione su `unknown_outcome` | unitario |
| 15-C22 | `add_comment` con risposta: corpo (delta, formato `1`, `parentCommentId`, `clientUid` a forma di UUID), una sola richiesta, risultato; testo vuoto o di spazi → `validation` | unitario |
| 15-C23 | `create_post`: corpo senza `visibility`, `announcement`, `workflowInitStateId`; risultato con `client_uid` uguale a quello inviato | unitario |
| 15-C24 | `find_post_by_client_uid`: post ridotto; `404` → risultato vuoto | unitario |
| 15-C25 | `get_post_for_edit` dalla fixture `post_for_edit_response.json`: campi attesi con tipo, obbligatorietà e `notifies`, riferimenti in id, `DATETIME` in ISO con offset, `LINK` come URL o oggetto, `draft`, `occ_token` | unitario |
| 15-C26 | `edit_post` con il solo titolo: corpo con delta letto, `descriptionFormat: 1`, campi in id, visibilità, `draft: true` per un post in bozza e nessun `draft` per uno pubblicato; URL con il token del modello diverso da quello della rilettura | unitario |
| 15-C27 | `edit_post` con descrizione: delta nuovo, nessun pezzo di quello letto; senza descrizione mai `description` vuota; senza campi → `validation` senza richieste | unitario |
| 15-C28 | `edit_post` con `custom_fields`: unione chiave per chiave, `null` arriva come `null` nel corpo (non tolto dal dump), `null` su obbligatorio → `validation` | unitario |
| 15-C29 | `get_post_capabilities` dalla fixture `get_post_capabilities_response.json` | unitario |
| 15-C30 | Transizione non permessa → `validation` con l'id e nessuna `POST execute-...`; transizione permessa senza screen → nuovo stato e transizioni dalla fixture | unitario |
| 15-C31 | Transizione con screen: corpo con i valori letti in id, quelli passati sostituiti, `screenOccToken` del modello | unitario |
| 15-C32 | `get_workflow_screen` senza e con `operation_id` (query `workflowOperationId`), dalla fixture anonimizzata dello screen di T01 (`screen_with_fields_response.json`): campi con tipo, catalogo, `notifies`, `creates_comment` | unitario |
| 15-C33 | `edit_workflow_screen`: corpo unito, URL con il token del modello, `screen_occ_token` successivo | unitario |
| 15-C34 | `409` sui quattro strumenti: una sola richiesta di scrittura, `[conflict]` e lo strumento da rileggere nel suggerimento | unitario |
| 15-C35 | Timeout, `ConnectError`, `500` e `2xx` non JSON sulla scrittura di ogni strumento nuovo: `[unknown_outcome]`, una sola richiesta, suggerimento per strumento, `client_uid` per post e commento; gli stessi errori sulla rilettura → categoria normale | unitario |
| 15-C36 | Tabella parametrizzata Markdown → delta in `test_mcp_delta.py`, compresi i casi letterali | unitario |
| 15-C37 | Andata e ritorno per ogni caso del sottoinsieme, dal delta `{"ops"}` e dalla sola lista; delta con sottolineato, colore, `header: 3`, embed (menzione, immagine) → `formatting_lost: true` | unitario |
| 15-C38 | Campo `DELTA_AREA` in Markdown nei quattro strumenti: valore delta nel corpo | unitario |
| 15-C39 | `caplog`/`capsys` a livello `DEBUG` con stringhe note in titolo, descrizione, commento e campo, con e senza prova: assenti dai log; rete con `audit_log_bodies` e gruppi accesi → codice `2` | unitario |
| 15-C40 | Script usa e getta con la libreria sul tenant di prova (fuori dal repository, segreti in `tests/integration/.secrets/`), esiti in `specs/bozze/verifiche-spec-15.md` | manuale |
| 15-C41 | Service account su stdio con gruppi: avviso sullo standard error e in `get_current_identity` con i nomi dei gruppi | unitario |
| 15-C42 | Test esistenti di `test_cli_posts_write.py` verdi senza modifiche dopo lo spostamento; `test_post_patch.py` sulle funzioni importate dal modulo nuovo | unitario |
| 15-C43 | `build_server()` e `serve()` (con il server fermato prima dell'ascolto, come nei test della spec 11) con gli argomenti nuovi e senza: elenchi e rifiuti come da CLI | unitario |
| 15-C44 | `uv run mkdocs build --strict` nei controlli di verifica; rilettura delle pagine | manuale (con controllo automatico del build) |
| 15-C45 | `test_mcp_fields.py`: conversione di `DATETIME` (ISO con offset diversi → epoch dello stesso istante), `LINK` (URL → oggetto, oggetto con `label` com'è, URL senza schema → `validation`), `DATE` invariato; `to_input_value` all'inverso; andata e ritorno di un valore letto → stesso corpo; nei quattro strumenti un caso per tipo nel corpo | unitario |
| 15-C46 | `create_post` con `draft` vero senza obbligatorio → richiesta inviata; `edit_post` su un post in bozza con `null` sull'obbligatorio → richiesta con `draft: true`; campo sconosciuto, tipo e voce ancora rifiutati | unitario |
| 15-C47 | `get_workflow_screen` senza `operation_id` con `can_edit_workflow_screen_data` falso: nessuna rotta `post-workflow-screen-data-for-edit` chiamata, risultato con stato e nessun campo; `edit_workflow_screen` nello stesso caso → `validation` senza scrittura | unitario |
| 15-C48 | `notifies` e `creates_comment` nei campi di `get_post_for_edit` e `get_workflow_screen`; descrizioni dei quattro strumenti con campi che lo dicono | unitario |

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| `mistune` (3.x) per leggere il Markdown, renderer AST nostro verso il delta (scelta del maintainer) | `markdown-it-py` già installato con `rich`; parser scritto a mano | Renderer personalizzabile e AST semplice da percorrere; dipendenza piccola, pura Python, solo nell'extra `mcp` |
| Conversione delta → Markdown scritta a mano | Una libreria di conversione | Il sottoinsieme è piccolo e serve sapere esattamente che cosa si perde (`formatting_lost`) |
| Corpo costruito nello strumento con `build_write_body`, validato contro il DTO generato e inviato con i metodi `*_raw` (scelta del maintainer) | Intercettazione della richiesta nel trasporto | La prova mostra il corpo esatto senza toccare la libreria né l'audit log; è lo schema già usato da `edit_task` |
| Una sola funzione di invio nel contesto (`send_write`) per prova, tetto e `WritePhase` | Logica ripetuta in ogni strumento | Le difese stanno in un punto solo e si testano una volta per tutti gli strumenti |
| Cache delle voci di catalogo per server, TTL 300 s, chiave di sessione nella chiave, una rilettura quando una voce manca (scelta del maintainer) | Tutte le voci a ogni chiamata; lettura fino a un limite | Meno richieste su cataloghi grandi; la rilettura alla voce mancante evita di rifiutare una voce appena aggiunta; la chiave di sessione tiene separati i permessi delle persone |
| `null` in `custom_fields` arriva come `null` nel corpo (verifiche di T01) | Togliere la chiave | Interacta lascia com'è un campo assente e svuota solo un campo a `null`; il dump del corpo deve conservare i `null` dentro `customData` (test dedicato) |
| Valori mostrati nella forma d'ingresso (`fields.to_input_value`), convertiti in scrittura da `validate_values` (decisione del maintainer, 2026-12-02) | Mostrare la forma di Interacta | Il modello rimanda un valore letto tale e quale; la conversione sta in un modulo solo |
| Contatore in un `WriteBudget` separato dalle `PersonSessions`, con attività segnata da un middleware | Contatore dentro `PersonSession` | La chiusura di una sessione oltre il tetto di 200 non deve azzerare il tetto (15-C16); il middleware vede anche le chiamate rifiutate dal limite di frequenza |
| Suggerimenti di conflitto ed esito sconosciuto nella `WritePhase` | Tabella per nome di strumento in `errors.py` | Lo strumento sa che cosa rileggere e conosce il `client_uid`; `errors.py` resta indipendente dagli strumenti |
| `tools_posts.py` separato da `tools_write.py` | Un solo modulo di scritture | `tools_write.py` resta quello dei task; i moduli restano di dimensione leggibile |
| Patch dei post in `pynteracta/_post_patch.py`, reimportata dalla CLI | Patch duplicata nel server | Stesso schema di `_task_patch.py`; i test della CLI non cambiano |
| Primo task: verifiche sul campo | Verifiche alla fine | Metadati dello screen, formato di date-ora e link e resa del delta cambiano la validazione e la conversione: meglio saperli prima del codice |

## Rischi

- **Forma dei metadati dei campi di screen** → rilevata da T01: `screen.fieldMetadatas` ha `id`,
  `label`, `type` numerico, `required`, `metadata`, `validations`, `enumValues`; fixture
  anonimizzata preparata in T16 dalla risposta salvata.
- **Formati di scrittura** → rilevati da T01: `DATE` stringa, `DATETIME` epoch in ms, `LINK`
  oggetto, liste di id; `INT`, `DECIMAL`, `ENUM` e `HIERARCHICAL_ENUM` non verificati sul campo
  (forma presunta per analogia, Interacta risponde `400` se diversa).
- **Bozze** → T01: `edit-post` senza `draft` pubblica una bozza. Contro la regressione, un test
  di `edit_post` su una bozza controlla `draft: true` nel corpo e uno su un post pubblicato che
  `draft` manca. La CLI (`posts edit`) ha lo stesso difetto: fuori da questa spec (15-C42 vuole
  i test della CLI invariati), da correggere con un bugfix a parte.
- **Attributi delta** → T01: tutti conservati; la citazione non è resa nell'interfaccia web e
  resta nel sottoinsieme (decisione del maintainer).
- **Protocollo MCP e fastmcp 4.2.x** → nessuna dipendenza da sessioni MCP; il tetto in rete usa
  solo il `sub` del token, già usato dal limite di frequenza.
- **Cataloghi molto grandi** → la cache limita le letture ripetute; la prima validazione legge
  tutte le pagine (50 voci per pagina) una volta ogni 5 minuti per persona.
- **Snapshot dell'elenco molto lunghi** (sei combinazioni) → uno snapshot per combinazione in
  un file dedicato, così una modifica di una descrizione si legge nel diff.
- **Prompt injection con le scritture accese** → difese sul server (allowlist, tetto, prova) e
  avvertenze nelle istruzioni e nella guida; il server non può impedire al modello di seguire
  istruzioni lette, può solo ridurre ciò che può fare (ADR 0003).
