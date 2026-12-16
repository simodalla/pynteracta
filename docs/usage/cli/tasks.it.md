# Lavorare con i task { #working-with-tasks }

Un task appartiene sempre a un post. Questi comandi ne leggono, creano, modificano ed eliminano
uno.

## Esempi { #examples }

### Assegnare un task con una scadenza { #assign-a-task-with-a-deadline }

`21269` è il post, `1099` l'id di chi deve svolgere il task.

```bash
pynteracta tasks create 21269 --title "Update the floor plan" \
    --assignee-user 1099 --priority 2 --expiration 2026-12-31T18:00
```

```text
     Task 7002 created on post 21269
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21269                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │ 2                         │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

### Guardare un task { #look-at-a-task }

```bash
pynteracta tasks get 7002
```

```text
                   Task 7002
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                ┃ Value                   ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id                 │ 7002                    │
│ post_id            │ 21269                   │
│ title              │ Update the floor plan   │
│ state              │ 0                       │
│ priority           │ 2                       │
│ description        │ The east stairs moved.  │
│ attachments_count  │ 0                       │
│ creation_timestamp │ 2026-10-01 08:00:00 UTC │
└────────────────────┴─────────────────────────┘
```

### Cambiare la priorità { #change-the-priority }

```bash
pynteracta tasks edit 7002 --priority 1
```

```text
            Task 7002 updated
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21269                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │ 1                         │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

### Creare un task con dei sotto-task { #create-a-task-with-sub-tasks }

Un elenco non sta in un'opzione: invia la richiesta intera come JSON, qui dallo standard input.

```bash
echo '{"title": "Prepare the drill", "subTasks": [{"description": "Book the room"}, {"description": "Warn the staff"}]}' \
    | pynteracta tasks create 21269 --json - --assignee-user 1099 --expiration 2026-12-31T18:00
```

## Come funzionano i comandi dei task { #how-the-task-commands-work }

Un task appartiene a un post (`post_id`); `--web-url` porta al **post a cui appartiene**, perché i
task non hanno una pagina propria nell'applicazione web.

La tabella predefinita mostra i campi selezionati: `id`, `post_id`, `title`, `state`, `priority`,
`description` (`descriptionPlainText` troncato), `attachments_count`, `creation_timestamp`.
`descriptionDelta` (JSON rich text di Quill) e i dati dei sondaggi (`surveyData`,
`surveyDataCommentsInfo`) si raggiungono solo con `--full` o `--fields`.

## `tasks get TASK_ID` { #tasks-get-task_id }

Legge un singolo task dato il suo id.

```bash
pynteracta tasks get 7001
pynteracta tasks get 7001 --output json
pynteracta tasks get 7001 --output json --full
pynteracta tasks get 7001 --web-url        # comprende l'URL del post a cui appartiene
pynteracta tasks get 7001 --fields id,title,state
pynteracta tasks get 7001 --export tasks.csv
```

`creation_timestamp` compare come data e ora UTC in tabella e come epoch-ms in JSON/YAML, come in
`posts get`.

**`state` o `currentWorkflowState`:** `state` è un codice intero che rappresenta il ciclo di vita
del task (aperto, chiuso e così via). `currentWorkflowState` è il DTO dello stato del workflow del
post e compare solo con `--full`.

## `tasks create POST_ID` { #tasks-create-post_id }

Crea un task su un post. I campi semplici vengono dalle opzioni; sotto-task e allegati
(riferimenti a file che il server conosce già) vengono da `--json FILE`, oppure da `--json -` per
leggere il body da stdin. Le opzioni prevalgono sulle chiavi del body JSON. **Vengono inviati solo
i campi che indichi.**

```bash
pynteracta tasks create 21269 --title "Prepare the quarterly report" --priority 2 \
    --assignee-user 1042 --watcher-user 1042 --watcher-user 1099 \
    --expiration 2026-12-31T18:00 --timezone Europe/Rome
pynteracta tasks create 21269 --json body.json            # body completo della richiesta da un file
echo '{"title": "From stdin", "subTasks": [{"description": "Step 1"}]}' \
    | pynteracta tasks create 21269 --json -
pynteracta tasks create 21269 --title T --output json --full   # risposta completa, nextOccToken compreso
```

| Opzione | Campo della richiesta |
|---|---|
| `--title` | `title` |
| `--description` | `descriptionPlainText` |
| `--expiration`, `--timezone` | `expiration` (`{datetime, timezone}`) |
| `--priority` | `priority` |
| `--assignee-user`, `--assignee-group` | `assigneeUserId`, `assigneeGroupId` |
| `--watcher-user`, `--watcher-group` (ripetibili) | `watcherUserIds`, `watcherGroupIds` |
| `--client-uid` | `clientUid` |
| `--attach PATH` (ripetibile) | `attachments` (file caricato, dopo quelli di `--json`) |
| `--json FILE\|-` | qualunque campo di `CreateTaskRequestDTO` (le chiavi sconosciute vengono rifiutate) |

`--expiration` è una data e ora ISO 8601. Senza scostamento viene letta nel fuso di `--timezone`
(nome IANA, predefinito `Europe/Rome`); con uno scostamento esplicito (`2026-12-31T18:00+01:00`)
il valore viene inviato in UTC. La tabella predefinita mostra `id`, `post_id`, `title`, `state`,
`priority`, `expiration`, `assignee`; `--output json --full` restituisce la risposta completa del
server.

## `tasks edit TASK_ID` { #tasks-edit-task_id }

Modifica un task. Stesse opzioni di `tasks create`, più `--remove-watcher-user` e
`--remove-watcher-group` (`--watcher-*` aggiungono osservatori, `--remove-watcher-*` li tolgono).
`--attach PATH` carica un file e lo aggiunge (`addAttachments`); un caricamento fallito termina
con codice **11** e il task non cambia.

Il comando si comporta come una **patch**: i campi che non indichi mantengono il loro valore.
L'endpoint di modifica di Interacta sostituisce l'intero task e svuota tutto ciò che manca nella
richiesta (e rifiuta un task senza assegnatario o senza scadenza), quindi il comando legge prima
il task e rimanda titolo, descrizione formattata, scadenza, priorità, assegnatario e sotto-task,
sostituiti prima da `--json` e poi dalle opzioni. `--description` sostituisce la descrizione
formattata con testo semplice. I sotto-task rimandati in questo modo vengono ricreati dal server
con id nuovi. Osservatori e allegati non vengono rimandati: hanno una propria logica di aggiunta e
rimozione.

```bash
pynteracta tasks edit 7001 --title "Review quarterly report (updated)"
pynteracta tasks edit 7001 --occ-token 3 --priority 1          # invia il token 3 invece di quello letto
pynteracta tasks edit 7001 --watcher-user 1099 --remove-watcher-user 1042
```

Interacta protegge le modifiche con un optimistic concurrency token (`occToken`). Il comando
usa il token che legge; `--occ-token N` invia invece `N` (la lettura avviene comunque, per
conservare gli altri campi). Se il task è cambiato dopo la lettura, il server risponde `409` e il
comando termina con codice **9** e il messaggio `The resource changed since it was read (occToken
mismatch): fetch it again and retry.` Il comando non riprova mai da solo.

## `tasks delete TASK_ID` { #tasks-delete-task_id }

Elimina un task. Il task viene prima letto, e il suo id e il suo titolo compaiono in una richiesta
di conferma (`Delete task 7001 "Review quarterly report"? [y/N]`). `--yes` (`-y`) salta la
conferma. Senza un terminale interattivo `--yes` è **obbligatorio**: il comando si rifiuta (codice
di uscita 2) e non viene eliminato niente.

```bash
pynteracta tasks delete 7001                 # conferma interattiva
pynteracta tasks delete 7001 --yes           # per gli script
pynteracta tasks delete 7001 -y --output json   # {"task_id": 7001, "post_id": 21269}
```
