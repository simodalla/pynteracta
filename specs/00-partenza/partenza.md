# 00 – Linea di partenza

Data: 2026-10-08
Commit: `f0398bc` sul branch `main`
Scritta da: `/sddpa:init` (plugin `sddpa` 0.3.0)

Fotografia del progetto al momento dell'adozione del metodo. Le spec non possono peggiorare questi
numeri; `/sddpa:verifica` li aggiorna quando migliorano. Non si modifica a mano.

## Controlli bloccanti

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde ("All checks passed!") |
| `uv run ruff format --check .` | verde (211 file già formattati; 104 all'adozione) |
| `uv run ty check` | verde (nessuna segnalazione su `src/`, generati esclusi, anche con `--python-version` 3.12, 3.13, 3.14 e 3.15; dalla spec 16 al posto di `uv run mypy src`, verde su 90 file) |
| `uv run pytest -m "not integration and not contract"` | verde (3855 test, 122 snapshot; 717 all'adozione) |
| `uv run pytest -m contract` | verde (238 test; 87 all'adozione) |

Esclusi dai controlli del metodo: `uv run pytest -m integration` (20 test opt-in contro un tenant
reale, si auto-skippano senza `tests/integration/.env` e `.secrets/sa.json`) e `uv build` (solo in
release).

## Controlli a cricchetto

Nessuno: lint e tipi sono verdi, quindi sono bloccanti.

## Copertura

Misurata con `uv run pytest -m "not integration and not contract" --cov --cov-report=term-missing`
(solo unit test, come la CI; `models/generated/` escluso dalla misura). "Modulo" è il primo livello
sotto `src/pynteracta/`.

| Ambito | Copertura |
|---|---|
| Totale | 97,18 % (10941/11259 righe; 93,15 % all'adozione) |
| `api` | 98,87 % (96,02 % all'adozione) |
| `cli` | 96,08 % (3085/3211; 89,31 % all'adozione) |
| `models/facade` | 96,74 % (94,74 % all'adozione) |
| `auth.py` | 94,83 % |
| `client.py` | 98,17 % |
| `config.py` | 100 % |
| `logging.py` | 97,64 % (124/127; 93,41 % all'adozione) |
| `pagination.py` | 93,02 % |
| `transport.py` | 98,82 % |
| `keychain.py` | 100 % (spec 10; pubblico per altri pacchetti dalla spec 19) |
| `google_oauth.py` | 98,96 % (spec 10; pubblico per altri pacchetti dalla spec 19) |
| `google_login.py` | 97,21 % (spec 10) |
| `google_session.py` | 100 % (spec 19) |
| `mcp_server` | 97,64 % (spec 11; con il server di rete e il ponte dalla spec 14, le scritture a gruppi dalla spec 15, le correzioni della spec 17, le difese della spec 18) |
| `_task_patch.py` | 100 % (spec 11) |
| `_post_patch.py` | 100 % (spec 15) |
| `exceptions.py`, `hooks.py`, `urls.py`, `__init__.py` | 100 % |

Il file meno coperto è `api/hashtags.py` (86 %); `cli/communities.py`, al 53 % all'adozione, è
al 99 % dalla spec 09.

## Violazioni note delle regole non negoziabili

Trovate con una ricerca ragionevole nel codice e confermate dal maintainer, non con un audit
completo.

| Id | Regola | Dove | Descrizione | Stato |
|---|---|---|---|---|
| P-01 | Token e segreti mai nei log | `src/pynteracta/logging.py` (`redact_headers`) | Redigeva solo `Authorization` e i valori a forma di JWT. L'header `Set-Cookie` della risposta di login porta `interacta_auth_refresh_token=<hex>`, che non è un JWT: con l'audit log attivo finiva in chiaro negli header di `audit.response`. v0.9.3 aveva redatto body e header ma non copriva questo caso. | **chiusa** dalla [spec 01](../01-redazione-cookie-header/spec.md) il 2026-10-08 (commit `1129894`) |

Nessuna violazione aperta.

## Cosa fa già l'applicazione

Indice delle funzioni esistenti, con il modulo e il requisito del PRD ([prd.md](../prd.md)).

- Autenticazione con service account (JWT RS512 → access token) – `auth.py`, `client.py` – RF-001
- Autenticazione Google OAuth2 (scambio di un access token Google) – `client.py`, `api/auth.py` – RF-002
- Login Google dal browser con sessione nel portachiavi e rinnovo automatico, `auth status`, logout con revoca, id e secret dal JSON della console (spec 10) – `google_login.py`, `google_oauth.py`, `keychain.py`, `cli/auth.py` – RF-026
- Login Google riusabile da altri pacchetti: interfaccia pubblica dichiarata e fotografata, flusso generico senza Interacta con scope, servizio e voce di portachiavi di chi chiama, login senza browser incollando l'indirizzo di ritorno, suggerimenti di chi chiama nei messaggi (spec 19) – `google_session.py`, `google_oauth.py`, `keychain.py` – RF-026h…RF-026k, RNF-012b, RNF-001d
- Server MCP locale su stdio (`pynteracta mcp serve`): 12 strumenti di lettura, scritture dei task con `--enable-task-writes`, stdout riservato al protocollo (spec 11) – `mcp_server/`, `cli/mcp.py` – RF-027, RNF-013
- Server MCP di rete in sola lettura (`pynteracta mcp serve --transport http`): identità Google per persona tramite il proxy OAuth del server, archivio cifrato, TLS o reverse proxy, log senza dati personali; ponte locale `pynteracta mcp bridge` con i token nel portachiavi (spec 14) – `mcp_server/`, `cli/mcp.py` – RF-028, RF-029, RNF-014
- Scritture del server MCP accese a gruppi (`tasks`, `comments`, `posts`, `workflow`) su stdio e in rete, con allowlist di community, tetto per sessione o per persona, prova, validazione dei campi custom e di screen, Markdown convertito in delta (spec 15) – `mcp_server/`, `_post_patch.py`, `cli/mcp.py` – RF-027, RF-028, RF-031
- Cache del token su file o in memoria, con scadenza, refresh e chiave per tenant – `auth.py` – RF-003
- Identità corrente (`auth whoami`, `users me`, `users profile`) – `api/auth.py`, `api/users.py` – RF-004
- Utenti: elenco con filtri e ordinamento, iterazione, form di modifica – `api/users.py`, `cli/users.py` – RF-005
- Post: dettaglio, per client uid, capabilities, storia, stream globale, elenco in community con filtri su campi custom e di workflow (validazione opzionale), visibilità, commenti – `api/posts.py`, `models/facade/post_filters.py`, `cli/posts.py` – RF-006
- Community: elenco, dettagli singoli e bulk, definizioni dei post, elenco per capability di visualizzazione (spec 09) – `api/communities.py`, `cli/communities.py` – RF-007
- Cataloghi: elenco e voci, con iterazione – `api/catalogs.py`, `cli/catalogs.py` – RF-008
- Allegati: elenco per post, dettaglio, visibilità – `api/attachments.py`, `cli/attachments.py` – RF-009
- Task: dettaglio – `api/tasks.py`, `cli/tasks.py` – RF-010
- Gruppi: elenco, membri, form di modifica – `api/groups.py`, `cli/groups.py` – RF-011
- Hashtag di una community – `api/hashtags.py`, `cli/hashtags.py` – RF-012
- Form di modifica admin: workspace, catalogo, voce di catalogo, credenziali utente – `api/admin_manage.py`, `cli/admin_manage.py` – RF-013
- Paginazione pigra (`PageIterator`, `iterate*()`, `--all`, `--page-token`, `--count`) – `pagination.py` – RF-014
- Output CLI `table`/`json`/`yaml`, `--full`, `--fields`, `--web-url`, `--export` csv/json/yaml/parquet – `cli/_common.py`, `cli/_export.py` – RF-015
- Configurazione a profili (TOML, env `PYNTERACTA_*`, flag) e comandi `config` – `config.py`, `cli/config.py` – RF-016
- Audit log opzionale su console o file JSON lines rotante, body opt-in – `logging.py`, `transport.py` – RF-017
- Hook di richiesta e risposta senza tipi `httpx` – `hooks.py`, `transport.py` – RF-018
- Mappatura degli errori HTTP sulla gerarchia `InteractaError` – `exceptions.py`, `transport.py` – RF-019
- Deep link web a post, utenti e community – `urls.py` – RF-020

## Storia

| Data | Spec | Cosa è cambiato |
|---|---|---|
| 2026-10-08 | – | Linea di partenza iniziale |
| 2026-10-08 | 01 | P-01 chiusa; copertura totale 93,15 % → 93,18 %, `logging.py` 93,41 % → 94,39 %; unit test 717 → 751 |
| 2026-10-08 | 02 | Copertura totale 93,18 % → 93,66 %, `api` 96,02 % → 97,22 %, `cli` 89,31 % → 90,11 %, `models/facade` 94,74 % → 95,09 %; unit test 751 → 826, contract 87 → 97 |
| 2026-10-10 | 03 | Copertura totale 93,66 % → 94,32 %, `api` 97,22 % → 97,72 %, `cli` 90,11 % → 91,49 %, `models/facade` 95,09 % → 95,66 %; unit test 826 → 998, contract 97 → 158 |
| 2026-10-10 | 04 | Copertura totale 94,32 % → 94,51 %, `api` 97,72 % → 97,83 %, `cli` 91,49 % → 91,75 %, `models/facade` 95,66 % → 95,77 %, `logging.py` 94,39 % → 94,50 %, `transport.py` 97,84 % → 98,73 %; unit test 998 → 1090, contract 158 → 161 |
| 2026-10-10 | 05 | Copertura totale 94,51 % → 94,94 %, `api` 97,83 % → 98,04 %, `cli` 91,75 % → 92,59 %, `models/facade` 95,77 % → 96,18 %; unit test 1090 → 1208, contract 161 → 185 |
| 2026-10-12 | 06 | Copertura totale 94,94 % → 95,18 %, `api` 98,04 % → 98,19 %, `cli` 92,59 % → 93,11 %, `models/facade` 96,18 % → 96,33 %; unit test 1208 → 1350, contract 185 → 201 |
| 2026-10-12 | 07 | Copertura totale 95,18 % stabile (5998/6302 → 6003/6307 righe), `logging.py` 94,50 % → 94,74 %; unit test 1350 → 1383 |
| 2026-10-13 | 08 | Copertura totale 95,18 % → 95,40 %, `api` 98,19 % → 98,44 %, `cli` 93,11 % → 93,53 %, `models/facade` 96,33 % → 96,35 %; unit test 1383 → 1549, contract 201 → 229 |
| 2026-10-13 | 09 | Copertura totale 95,40 % → 96,18 %, `api` 98,44 % → 98,45 %, `cli` 93,53 % → 95,29 %, `models/facade` 96,35 % → 96,39 %, `cli/communities.py` 53 % → 99 %; unit test 1549 → 1616, contract 229 → 238 |
| 2026-11-21 | 10 | Copertura totale 96,18 % → 96,51 %, `cli` 95,29 % → 95,79 %, `client.py` 96,70 % → 98,17 %, `config.py` 98,86 % → 100 %, `auth.py` 94,01 % → 94,04 %, `transport.py` 98,73 % → 98,82 %; `logging.py` 94,74 % → 97,64 % (dal fix `3467a26`, fuori milestone, registrato qui); nuovi `keychain.py`, `google_oauth.py`, `google_login.py`; unit test 1616 → 1869, snapshot 104 → 106 |
| 2026-11-28 | 11 | Copertura totale 96,51 % → 96,64 %, `api` 98,45 % → 98,87 %, `cli` 95,79 % → 95,87 %, `models/facade` 96,39 % → 96,44 %; nuovi `mcp_server` (96,94 %) e `_task_patch.py` (100 %); unit test 1869 → 2077, snapshot 106 → 108 |
| 2026-11-28 | 12 | Copertura totale 96,64 % → 96,66 %, `cli` 95,87 % → 95,88 %, `auth.py` 94,04 % → 94,81 %, `google_login.py` 95,56 % → 95,58 %; unit test 2077 → 2088 |
| 2026-11-28 | 13 | Copertura totale 96,66 % stabile (7995/8271 → 7996/8272 righe); unit test 2088 → 2090 |
| 2026-12-01 | 14 | Copertura totale 96,66 % → 96,75 %, `cli` 95,88 % → 95,92 %, `auth.py` 94,81 % → 94,83 %, `keychain.py` 92,98 % → 96,49 %, `mcp_server` 96,94 % → 97,09 %; unit test 2090 → 2325, snapshot 108 → 109; file formattati 161 → 182, file di mypy 77 → 85 |
| 2026-12-02 | 15 | Copertura totale 96,75 % → 96,81 %, `mcp_server` 97,09 % → 97,15 %; nuovo `_post_patch.py` (100 %); unit test 2325 → 2833, snapshot 109 → 115; file formattati 182 → 195, file di mypy 85 → 90 |
| 2026-12-05 | 17 | Copertura totale 96,81 % → 96,85 %, `mcp_server` 97,15 % → 97,28 %; `cli` corretto da 95,92 % a 95,90 %: è il valore misurato sull'albero prima della spec 17 (`54d0faa`), che la spec 15 aveva lasciato senza aggiornare, non un peggioramento; unit test 2833 → 2879 |
| 2026-12-05 | 16 | Controllo bloccante dei tipi da `uv run mypy src` a `uv run ty check` (ADR 0006); copertura totale 96,85 % → 96,89 %, `cli` 95,90 % → 96,02 %, `models/facade` 96,44 % → 96,45 %, `google_oauth.py` 98,64 % → 98,65 %; unit test 2879 → 2945; file formattati 195 → 198 (i tre file di test nuovi) |
| 2026-12-07 | 18 | Copertura totale 96,89 % → 96,91 %, `mcp_server` 97,28 % → 97,34 %; nuovi `mcp_server/trace.py` (100 %) e `mcp_server/state_cleanup.py` (97 %); unit test 2945 → 3113; file formattati 198 → 202 |
| 2026-12-09 | 19 | Copertura totale 96,91 % → 97,03 %, `keychain.py` 96,49 % → 100 %, `google_oauth.py` 98,65 % → 98,96 %, `google_login.py` 95,58 % → 97,21 %; nuovo `google_session.py` (100 %); `mcp_server` 97,34 % → 97,35 % (valore misurato: la differenza viene da modifiche su `main` successive alla spec 18); unit test 3113 → 3336, snapshot 115 → 116; file formattati 202 → 207 |
| 2026-12-13 | 20 | Copertura totale 97,03 % → 97,08 %, `cli` 96,02 % → 96,04 %, `models/facade` 96,45 % → 96,65 %, `mcp_server` 97,35 % → 97,38 %; unit test 3399 → 3453 (3399 misurati su `main` `a856641`: la differenza da 3336 viene dalla patch 0.20.1), snapshot 116 → 120 |
| 2026-12-14 | 21 | Copertura totale 97,08 % → 97,09 %, `models/facade` 96,65 % → 96,70 %, `mcp_server` 97,38 % → 97,39 %; nuovo `models/facade/_deprecation.py` (100 %); unit test 3453 → 3485, snapshot 120 → 122; file formattati 207 → 209 |
| 2026-12-15 | 22 | Copertura totale invariata (97,09 %, `src/` non toccato); unit test 3485 → 3527 (i test del sito, `tests/unit/test_docs_site.py`); file formattati 209 → 211 |
| 2026-12-16 | 23 | Copertura totale 97,09 % → 97,12 %, `cli` 96,04 % → 96,06 %, `models/facade` 96,70 % → 96,74 %, `mcp_server` 97,39 % → 97,43 %; unit test 3527 → 3677 |
| 2026-12-16 | 24 | Copertura totale invariata (97,12 %, `src/` non toccato); unit test 3677 → 3710 (i test del sito), misurati dopo l'unione con la spec 23 |
| 2026-12-16 | 25 | Copertura totale 97,12 % → 97,18 %, `cli` 96,06 % → 96,08 %, `mcp_server` 97,43 % → 97,64 %; unit test 3710 → 3855 (3768 misurati prima della spec, con le correzioni della 0.22.4) |
