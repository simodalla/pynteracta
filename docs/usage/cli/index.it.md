# Riferimento della CLI { #cli-reference }

`pynteracta` lavora con Interacta dal terminale: cerca e scrive post, gestisce task, utenti e
gruppi, e salva i risultati in un file. Questa pagina elenca tutti i comandi; ognuno porta alla
sua pagina, che si apre con degli esempi.

Tutti i comandi hanno la stessa forma: le opzioni globali vanno prima del comando, le sue opzioni
dopo.

```text
pynteracta [GLOBAL OPTIONS] GROUP COMMAND [ARGUMENTS] [OPTIONS]
```

Aggiungi `--help` a qualsiasi livello per vedere che cosa è disponibile: `pynteracta --help`,
`pynteracta posts --help`, `pynteracta posts list --help`.

## Primi comandi { #first-commands }

Se non hai ancora eseguito l'accesso, parti da [Accesso e profili](access.md). Poi trova una
community, elencane i post e aprine uno:

```bash
pynteracta communities list
```

```text
         Communities
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id ┃ name                  ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━━━┩
│ 79 │ Safety and procedures │
│ 85 │ Company news          │
└────┴───────────────────────┘
```

```bash
pynteracta posts list --community 79
```

```text
                             Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ community_id ┃ creation_ts             ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │ 79           │ 2026-10-13 08:00:00 UTC │
│ 21275 │ Evacuation drill: results │ 79           │ 2026-10-07 08:00:00 UTC │
│ 21269 │ Safety procedures Q4      │ 79           │ 2026-10-01 08:00:00 UTC │
└───────┴───────────────────────────┴──────────────┴─────────────────────────┘
```

```bash
pynteracta posts get 21269
```

```text
                 Post 21269
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                   ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                   │
│ title          │ Safety procedures Q4    │
│ community_id   │ 79                      │
│ description    │ In force from January.  │
│ creation_ts    │ 2026-10-01 08:00:00 UTC │
│ last_modify_ts │ 2026-10-01 08:00:00 UTC │
│ comments_count │ 2                       │
│ likes_count    │                         │
│ draft          │ False                   │
│ publication_ts │ 2026-10-01 08:00:00 UTC │
└────────────────┴─────────────────────────┘
```

Per i lavori che richiedono più comandi vedi le [ricette per la CLI](../../examples/cli-recipes.md).

!!! note "Come leggere gli esempi"
    Nomi, id e indirizzi degli esempi sono inventati: sostituiscili con i tuoi. L'output è quello
    che il comando scrive sullo standard output; le righe di log e gli avvisi vanno sullo standard
    error e non sono riportati.

## Tutti i comandi { #all-the-commands }

### Opzioni globali e output { #global-options }

| Comando | Cosa fa |
|---|---|
| [Opzioni globali](output.md#global-options) | Tenant, profilo, timeout, log: vanno prima del comando. |
| [`--output`](output.md#output-format){ #output-format } | Tabella, JSON o YAML. |
| [`--full`](output.md#-full-emit-all-dto-fields){ #-full-emit-all-dto-fields } | Tutti i campi. |
| [`--fields`](output.md#-fields-csv-emit-selected-fields){ #-fields-csv-emit-selected-fields } | Solo i campi scelti. |
| [`--full` / `--fields`](output.md#mutual-exclusion){ #mutual-exclusion } | Non si usano insieme. |
| [`--web-url`](output.md#interaction-with-output-and-web-url){ #interaction-with-output-and-web-url } | Come si combinano le opzioni di output. |
| [`--export`](output.md#-export-path-write-output-to-a-file){ #-export-path-write-output-to-a-file } | Salva in un file CSV, JSON, YAML o Parquet. |
| [`--export-format`](output.md#-export-format-csvjsonyamlparquet-explicit-format-override){ #-export-format-csvjsonyamlparquet-explicit-format-override } | Scegli tu il formato del file. |

### Accesso: `auth` { #auth }

| Comando | Cosa fa |
|---|---|
| [`auth login`](access.md#auth-login){ #auth-login } | Accede con un service account o con Google. |
| [`auth whoami`](access.md#auth-whoami){ #auth-whoami } | Mostra l'account con cui hai eseguito l'accesso. |
| [`auth status`](access.md#auth-status){ #auth-status } | Mostra il profilo attivo, senza chiamate di rete. |
| [`auth logout`](access.md#auth-logout){ #auth-logout } | Rimuove il token e la sessione salvati. |

### Profili: `config` { #config }

| Comando | Cosa fa |
|---|---|
| [`config set`](access.md#config-set){ #config-set } | Salva un'impostazione in un profilo. |
| [`config get`](access.md#config-get){ #config-get } | Mostra una singola impostazione. |
| [`config list`](access.md#config-list){ #config-list } | Mostra i profili e le loro impostazioni. |
| [`config use-profile`](access.md#config-use-profile){ #config-use-profile } | Sceglie il profilo corrente. |
| [`config add-profile`](access.md#config-add-profile){ #config-add-profile } | Aggiunge un profilo. |
| [`config remove-profile`](access.md#config-remove-profile){ #config-remove-profile } | Rimuove un profilo. |

### Utenti: `users` { #users }

| Comando | Cosa fa |
|---|---|
| [`users list`](users.md#users-list){ #users-list } | Cerca e filtra gli utenti (admin). |
| [`users me`](users.md#users-me){ #users-me } | I dati del tuo account. |
| [`users profile`](users.md#users-profile){ #users-profile } | Il tuo profilo nella sezione Persone. |
| [`users get-for-edit`](users.md#users-get-for-edit){ #users-get-for-edit } | I dati modificabili di un utente (admin). |
| [`users create`](users.md#users-create){ #users-create } | Crea un utente (admin). |
| [`users edit`](users.md#users-edit-user_id){ #users-edit-user_id } | Modifica un utente (admin). |
| [`users edit-credentials`](users.md#users-edit-credentials-user_id){ #users-edit-credentials-user_id } | Aggiunge o toglie i metodi di accesso (admin). |
| [`users delete`](users.md#users-delete-user_id){ #users-delete-user_id } | Elimina un utente (admin). |

### Gruppi: `groups` { #groups-commands }

| Comando | Cosa fa |
|---|---|
| [`groups list`](groups.md#groups-list){ #groups-list } | Cerca i gruppi. |
| [`groups members`](groups.md#groups-members-group_id){ #groups-members-group_id } | Elenca i membri di un gruppo. |
| [`groups get`](groups.md#groups-get-group_id){ #groups-get-group_id } | Dettaglio di un gruppo. |
| [`groups create`](groups.md#groups-create){ #groups-create } | Crea un gruppo. |
| [`groups edit`](groups.md#groups-edit-group_id){ #groups-edit-group_id } | Modifica nome, email e visibilità. |
| [`groups edit-members`](groups.md#groups-edit-members-group_id){ #groups-edit-members-group_id } | Aggiunge e toglie membri. |
| [`groups delete`](groups.md#groups-delete-group_id){ #groups-delete-group_id } | Elimina un gruppo. |

### Leggere i post: `posts` { #posts }

| Comando | Cosa fa |
|---|---|
| [`posts list`](posts.md#posts-list){ #posts-list } | Cerca, filtra e ordina i post di una community. |
| [`posts get`](posts.md#posts-get){ #posts-get } | Apre un post. |
| [`posts get-by-client-uid`](posts.md#posts-get-by-client-uid){ #posts-get-by-client-uid } | Apre un post dall'id assegnato da chi lo ha creato. |
| [`posts comments`](posts.md#posts-comments){ #posts-comments } | Elenca i commenti. |
| [`posts history`](posts.md#posts-history){ #posts-history } | Elenca le modifiche. |
| [`posts capabilities`](posts.md#posts-capabilities){ #posts-capabilities } | Che cosa puoi fare con un post. |
| [`posts check-visibility`](posts.md#posts-check-visibility){ #posts-check-visibility } | Quali post puoi vedere. |
| [`posts global-stream`](posts.md#posts-global-stream){ #posts-global-stream } | Gli ultimi post di tutte le community. |
| [`posts community-list`](posts.md#posts-community-list){ #posts-community-list } | Tutti i post di una community, senza filtri. |

### Scrivere i post: `posts` { #writing-posts }

| Comando | Cosa fa |
|---|---|
| [`posts create`](posts-write.md#posts-create-community_id){ #posts-create-community_id } | Crea un post. |
| [`posts edit`](posts-write.md#posts-edit-post_id){ #posts-edit-post_id } | Modifica un post. |
| [`posts edit-custom-data`](posts-write.md#posts-edit-custom-data-post_id){ #posts-edit-custom-data-post_id } | Cambia solo i campi personalizzati. |
| [`posts copy`](posts-write.md#posts-copy-post_id){ #posts-copy-post_id } | Copia un post in uno nuovo. |
| [`posts edit-watchers`](posts-write.md#posts-edit-watchers-post_id){ #posts-edit-watchers-post_id } | Aggiunge e toglie gli osservatori. |
| [`posts edit-attachments`](posts-write.md#posts-edit-attachments-post_id){ #posts-edit-attachments-post_id } | Aggiunge, sostituisce e toglie allegati. |
| [`posts delete`](posts-write.md#posts-delete-post_id-and-posts-mark-erasable-post_id){ #posts-delete-post_id-and-posts-mark-erasable-post_id } | Elimina un post. |
| [`posts mark-erasable`](posts-write.md#posts-delete-post_id-and-posts-mark-erasable-post_id) | Elimina un post e lo marca per la cancellazione fisica. |
| [`posts comment`](posts-write.md#posts-comment-post_id){ #posts-comment-post_id } | Aggiunge un commento. |
| [`posts get-for-create`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy){ #posts-get-for-create-posts-get-for-edit-posts-get-for-copy } | I dati per un nuovo post. |
| [`posts get-for-edit`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy) | I dati per una modifica. |
| [`posts get-for-copy`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy) | I dati per una copia. |
| [`posts workflow-screen`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen){ #workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen } | La schermata di uno stato o di una transizione. |
| [`posts workflow-execute`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen) | Esegue una transizione del workflow. |
| [`posts workflow-edit-screen`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen) | Modifica la schermata dello stato corrente. |

### Post evento: `posts` { #writing-event-posts }

| Comando | Cosa fa |
|---|---|
| [`posts create-event`](events.md#posts-create-event-community_id){ #posts-create-event-community_id } | Crea un evento. |
| [`posts edit-event`](events.md#posts-edit-event-post_id){ #posts-edit-event-post_id } | Modifica un evento. |
| [`posts copy-event`](events.md#posts-copy-event-post_id){ #posts-copy-event-post_id } | Copia un evento in uno nuovo. |
| [`posts participate`](events.md#posts-participate-post_id-yesmaybeno){ #posts-participate-post_id-yesmaybeno } | Risponde a un invito. |
| [`posts get-event-for-create`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy){ #posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy } | I dati per un nuovo evento. |
| [`posts get-event-for-edit`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy) | Data, luogo e gli altri dati di un evento. |
| [`posts get-event-for-copy`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy) | I dati per una copia. |

### Community: `communities` { #communities-commands }

| Comando | Cosa fa |
|---|---|
| [`communities list`](communities.md#communities-list){ #communities-list } | Le community in cui puoi pubblicare. |
| [`communities list-by-view-post`](communities.md#communities-list-by-view-post){ #communities-list-by-view-post } | Le community di cui puoi vedere i post. |
| [`communities details`](communities.md#communities-details-community_id){ #communities-details-community_id } | Dettaglio di una community. |
| [`communities details-bulk`](communities.md#communities-details-bulk){ #communities-details-bulk } | Dettaglio di più community. |
| [`communities post-definition`](communities.md#communities-post-definition-community_id){ #communities-post-definition-community_id } | I campi personalizzati dei post. |
| [`communities post-definitions`](communities.md#communities-post-definitions){ #communities-post-definitions } | I campi personalizzati di più community. |
| [`communities workflow`](communities.md#communities-workflow-community_id){ #communities-workflow-community_id } | Stati, transizioni e campi del workflow. |

### Cataloghi: `catalogs` { #catalogs-commands }

| Comando | Cosa fa |
|---|---|
| [`catalogs list`](communities.md#catalogs-list){ #catalogs-list } | I cataloghi, per id. |
| [`catalogs entries`](communities.md#catalogs-entries-catalog_id){ #catalogs-entries-catalog_id } | Le voci di un catalogo. |
| [Regole di scrittura](communities.md#writing-catalogs-and-entries){ #writing-catalogs-and-entries } | Lingue, permessi e conflitti (admin). |
| [`catalogs create`](communities.md#catalogs-create){ #catalogs-create } | Crea un catalogo. |
| [`catalogs edit`](communities.md#catalogs-edit-catalog_id){ #catalogs-edit-catalog_id } | Modifica un catalogo. |
| [`catalogs delete`](communities.md#catalogs-delete-catalog_id-and-catalogs-restore-catalog_id){ #catalogs-delete-catalog_id-and-catalogs-restore-catalog_id } | Disattiva un catalogo. |
| [`catalogs restore`](communities.md#catalogs-delete-catalog_id-and-catalogs-restore-catalog_id) | Lo riattiva. |
| [`catalogs create-entry`](communities.md#catalogs-create-entry-catalog_id){ #catalogs-create-entry-catalog_id } | Aggiunge una voce. |
| [`catalogs edit-entry`](communities.md#catalogs-edit-entry-catalog_id-entry_id){ #catalogs-edit-entry-catalog_id-entry_id } | Modifica una voce. |
| [`catalogs delete-entry`](communities.md#catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id){ #catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id } | Disattiva una voce. |
| [`catalogs restore-entry`](communities.md#catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id) | La riattiva. |

### Hashtag: `hashtags` { #hashtags-commands }

| Comando | Cosa fa |
|---|---|
| [`hashtags list`](communities.md#hashtags-list-community_id){ #hashtags-list-community_id } | Gli hashtag di una community. |

### Allegati: `attachments` { #attachments-commands }

| Comando | Cosa fa |
|---|---|
| [`attachments list`](attachments.md#attachments-list){ #attachments-list } | Gli allegati di un post. |
| [`attachments get`](attachments.md#attachments-get-attachment_id){ #attachments-get-attachment_id } | Dettaglio di un allegato. |
| [`attachments check-visibility`](attachments.md#attachments-check-visibility-attachment_id){ #attachments-check-visibility-attachment_id } | Quali allegati puoi vedere. |
| [`attachments upload`](attachments.md#attachments-upload-path){ #attachments-upload-path } | Carica un file da allegare in seguito. |

### Task: `tasks` { #tasks-commands }

| Comando | Cosa fa |
|---|---|
| [`tasks get`](tasks.md#tasks-get-task_id){ #tasks-get-task_id } | Apre un task. |
| [`tasks create`](tasks.md#tasks-create-post_id){ #tasks-create-post_id } | Crea un task su un post. |
| [`tasks edit`](tasks.md#tasks-edit-task_id){ #tasks-edit-task_id } | Modifica un task. |
| [`tasks delete`](tasks.md#tasks-delete-task_id){ #tasks-delete-task_id } | Elimina un task. |

### Amministrazione: `admin-manage` { #admin-manage-commands }

| Comando | Cosa fa |
|---|---|
| [`admin-manage workspace`](admin-manage.md#admin-manage-workspace-workspace_id){ #admin-manage-workspace-workspace_id } | I dati modificabili di un workspace. |
| [`admin-manage edit-workspace`](admin-manage.md#admin-manage-edit-workspace-workspace_id){ #admin-manage-edit-workspace-workspace_id } | Modifica nome, membri, ruoli e immagini. |
| [`admin-manage catalog`](admin-manage.md#admin-manage-catalog-catalog_id){ #admin-manage-catalog-catalog_id } | I dati modificabili di un catalogo. |
| [`admin-manage catalog-entry`](admin-manage.md#admin-manage-catalog-entry-catalog_id-entry_id){ #admin-manage-catalog-entry-catalog_id-entry_id } | I dati modificabili di una voce. |
| [`admin-manage user-credentials`](admin-manage.md#admin-manage-user-credentials-user_id){ #admin-manage-user-credentials-user_id } | I metodi di accesso di un utente. |

### Server MCP: `mcp` { #mcp-commands }

| Comando | Cosa fa |
|---|---|
| [`mcp serve`](mcp.md#mcp-serve){ #mcp-serve } | Avvia il server MCP su questo computer. |
| [`mcp serve --transport http`](mcp.md#network-server-transport-http){ #network-server-transport-http } | Avvia il server di rete. |
| [`mcp bridge`](mcp.md#mcp-bridge){ #mcp-bridge } | Collega un client locale al server di rete. |

## Codici di uscita { #exit-codes }

| Codice | Significato |
|---|---|
| 0 | Successo |
| 1 | Errore generico della CLI (argomenti sbagliati, I/O) |
| 2 | Errore di configurazione |
| 3 | Errore di autenticazione |
| 4 | Permesso negato |
| 5 | Non trovato |
| 6 | Errore di convalida |
| 7 | Errore di trasporto |
| 8 | Errore del server |
| 9 | Conflitto: la risorsa è cambiata dopo la lettura (`409`, `occToken` non corrispondente); leggila di nuovo e riprova |
| 10 | Errore interno inatteso |
| 11 | Caricamento rifiutato dallo storage (`--attach`, `attachments upload`, `posts edit-attachments`, `posts create-event/edit-event/copy-event --cover`, `admin-manage edit-workspace --cover/--logo`): non è stato scritto niente |
