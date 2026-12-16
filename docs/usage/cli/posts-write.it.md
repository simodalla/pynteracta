# Scrivere i post { #writing-posts }

Creare, modificare, copiare, eliminare e commentare i **post personalizzati**, e farne avanzare il
workflow. Le regole comuni a tutti questi comandi sono in
[Come funzionano i comandi di scrittura](#how-the-write-commands-work).

## Esempi { #examples }

### Creare un post con i campi personalizzati { #create-a-post-with-custom-fields }

`--custom-data` accetta `FIELD_ID=VALUE`. Gli id e i valori ammessi si trovano con
[`communities post-definition`](communities.md#find-a-community-and-its-fields).

```bash
pynteracta posts create 79 --title "Evacuation drill: spring" \
    --description "In force from March." --custom-data 1411=300
```

```text
     Post 21290 created in community 79
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21290                    │
│ community_id   │ 79                       │
│ title          │ Evacuation drill: spring │
│ visibility     │ 2                        │
│ current_state  │ Draft                    │
│ next_occ_token │ 1                        │
└────────────────┴──────────────────────────┘
```

### Cambiare solo il titolo { #change-only-the-title }

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
```

```text
                Post 21269 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                         ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                         │
│ community_id   │ 79                            │
│ title          │ Safety procedures Q4 (rev. 2) │
│ visibility     │ 2                             │
│ current_state  │ In review                     │
│ next_occ_token │ 6                             │
└────────────────┴───────────────────────────────┘
```

### Aggiungere un commento { #add-a-comment }

```bash
pynteracta posts comment 21269 --text "Read and approved"
```

```text
    Comment 5503 added to post 21269
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value                   ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id          │ 5503                    │
│ creator     │ Maria Rossi             │
│ text        │ Read and approved       │
│ creation_ts │ 2026-10-15 08:00:00 UTC │
└─────────────┴─────────────────────────┘
```

### Approvare un post { #approve-a-post }

Esegui una transizione del workflow. Il suo id (qui `12`) è nelle `workflow_operations` di
[`posts capabilities`](posts.md#see-what-you-can-do-with-a-post).

```bash
pynteracta posts workflow-execute 21269 12
```

```text
 Workflow operation 12 executed on
             post 21269
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ Key                   ┃ Value    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ new_state             │ Approved │
│ permitted_operations  │          │
│ can_edit_screen_data  │ False    │
│ post_data_has_changed │ True     │
└───────────────────────┴──────────┘
```

### Eliminare un post da uno script { #delete-a-post-from-a-script }

In un terminale il comando chiede conferma; `--yes` salta la domanda. Dopo, il post non si può
più leggere.

```bash
pynteracta posts delete 21275 --yes
```

```text
Post 21275 deleted
```

## Come funzionano i comandi di scrittura { #how-the-write-commands-work }

Crea, modifica, copia, elimina e commenta i **post personalizzati**, e fai avanzare il loro
workflow. Ogni comando di scrittura invia una sola richiesta e non riprova mai: un `409` (`occToken`
non corrispondente) termina con codice **9** e il messaggio `Post POST_ID changed since it was
read: fetch it again and retry.` I campi semplici vengono dalle opzioni; il body completo della
richiesta (allegati, valori non scalari) da `--json FILE`, oppure da `--json -` per stdin. Le
opzioni prevalgono sulle chiavi del body JSON. `--attach PATH` (ripetibile, su `create`,
`comment`, `edit` e `copy`) carica un file e lo allega, dopo gli allegati di `--json`; i
caricamenti avvengono in ordine prima della scrittura, e il primo che fallisce ferma il comando
con codice di uscita **11** senza scrivere niente.

`--custom-data FIELD_ID=VALUE` e `--screen-data FIELD_ID=VALUE` sono ripetibili; `true`/`false` e
gli interi vengono tipizzati, tutto il resto è una stringa (usa `--json` per elenchi e oggetti).
Vengono uniti **campo per campo**: le opzioni prevalgono su `--json`, che prevale sui valori letti
dal server. I valori letti dal server che fanno riferimento a voci di catalogo, utenti o gruppi
vengono rimandati **come id** (il server li restituisce come oggetti ma accetta solo id); i valori
delle opzioni e di `--json` vengono inviati così come sono, quindi anche lì scrivi i riferimenti
come id (`--json` con `{"customData": {"2003": [89]}}`). I campi rich text (delta) letti
dal server vengono rimandati senza modifiche; un nuovo valore per un campo delta deve essere un
JSON **delta di Quill**, perché `deltaAreaFormat` vale per tutti i campi delta della richiesta. Il
testo semplice è possibile solo con `--json` e `"deltaAreaFormat": 2`, e allora anche tutti gli
altri campi delta inviati devono essere testo semplice.
`--description` (e `--text` per i commenti) invia testo semplice (`descriptionFormat` /
`commentFormat` `2`); usa `--json` per un delta di Quill. `--scheduled-publication` è una data e
ora ISO 8601 letta nel fuso di `--timezone` (nome IANA, predefinito `Europe/Rome`), a meno che non
abbia uno scostamento.

## `posts create COMMUNITY_ID` { #posts-create-community_id }

```bash
pynteracta posts create 79 --title "Safety procedures Q4" --description "In force from January." \
    --custom-data 1411=226 --custom-data 1413=true --watcher-user 1042 --visibility 1
pynteracta posts create 79 --title Draft --draft --scheduled-publication 2026-12-31T18:00
pynteracta posts create 79 --json body.json --announcement
```

| Opzione | Campo della richiesta |
|---|---|
| `--title` | `title` |
| `--description` | `description` + `descriptionFormat: 2` |
| `--custom-data ID=VALUE` (ripetibile) | `customData` |
| `--watcher-user` (ripetibile) | `watcherUserIds` |
| `--visibility` | `visibility` (`1` privato, `2` pubblico) |
| `--announcement` | `announcement` (sempre inviato, `false` se non indicato) |
| `--draft` | `draft` |
| `--scheduled-publication`, `--timezone` | `scheduledPublication` (`{datetime, timezone}`) |
| `--workflow-init-state` | `workflowInitStateId` |
| `--client-uid` | `clientUid` (per ritrovare il post con `posts get-by-client-uid`) |
| `--attach PATH` (ripetibile) | `attachments` (file caricato, dopo quelli di `--json`) |
| `--json FILE\|-` | qualunque campo di `CreateCustomPostRequest` (le chiavi sconosciute vengono rifiutate) |

La tabella mostra `id`, `community_id`, `title`, `visibility`, `current_state`, `next_occ_token`.
Un valore personalizzato che il server rifiuta termina con codice **6** e stampa il dettaglio
dato dal server.

## `posts edit POST_ID` { #posts-edit-post_id }

Stesse opzioni di `posts create` tranne `--announcement` e `--client-uid`, più
`--remove-watcher-user` (`--watcher-user` aggiunge osservatori) e `--occ-token`. Il comando è una
**patch**: legge il post (`post-data-for-edit`) e rimanda titolo, descrizione formattata, dati
personalizzati e visibilità, sostituiti prima da `--json` e poi dalle opzioni. `--description`
sostituisce la descrizione con testo semplice. Una bozza resta una bozza: quando il post letto è
una bozza il comando invia `draft: true` (altrimenti Interacta la pubblicherebbe), e una bozza
programmata conserva la sua pubblicazione programmata; per pubblicarla passa `--json` con
`{"draft": false}`. `--attach PATH` carica un file e lo aggiunge (`addAttachments`).
`--occ-token N` invia `N` al posto del token appena letto (la lettura avviene comunque, per
conservare gli altri campi).

I campi personalizzati che la community dichiara di sola lettura non vengono rimandati, perché
Interacta rifiuterebbe l'intera modifica. Per trovarli il comando legge anche la definizione dei
post, e se quella lettura fallisce si ferma senza scrivere. Un campo di sola lettura che passi con
`--custom-data` o `--json` viene inviato così com'è, e decide Interacta.

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
pynteracta posts edit 21269 --custom-data 1411=300 --remove-watcher-user 1042
pynteracta posts edit 21269 --occ-token 5 --visibility 2
```

## `posts edit-custom-data POST_ID` { #posts-edit-custom-data-post_id }

Cambia solo i campi personalizzati: i dati personalizzati letti vengono rimandati con i campi dati
da `--custom-data` o da `--json` sostituiti (serve uno dei due).

I campi personalizzati di sola lettura restano fuori come in `posts edit`.

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

## `posts copy POST_ID` { #posts-copy-post_id }

Copia un post in uno nuovo: stesse opzioni di `posts create` tranne `--client-uid`, più
`--occ-token`. Il post viene letto (`post-data-for-copy`) e titolo, descrizione, dati
personalizzati, visibilità e flag announcement vengono copiati, salvo che tu li sostituisca;
`--attach PATH` aggiunge alla copia un file caricato (`addAttachments`). La tabella mostra il post
**nuovo**.

I campi personalizzati di sola lettura restano fuori come in `posts edit`. Quando uno di loro aveva
un valore la copia riesce comunque, e un avviso sullo standard error nomina i campi senza il loro
valore: `Read-only fields not copied: 1412 (Ticket).` Con `--quiet` l'avviso non c'è.

```bash
pynteracta posts copy 21269 --title "Safety procedures Q1"
```

## `posts edit-watchers POST_ID` { #posts-edit-watchers-post_id }

```bash
pynteracta posts edit-watchers 21269 --add 1099 --remove 1042
pynteracta posts edit-watchers 21269 --add 1099 --output json   # {"post_id", "added_user_ids", "removed_user_ids"}
```

Serve almeno una tra `--add` e `--remove`.

## `posts edit-attachments POST_ID` { #posts-edit-attachments-post_id }

Aggiunge, sostituisce o rimuove gli allegati di un post in una sola richiesta (non serve
`occToken`). `--add PATH` carica un file e lo allega; `--update ID=PATH` carica `PATH` come
**nuova versione** dell'allegato `ID` (il server conserva l'id, incrementa la versione e prende il
nome del nuovo file); `--remove ID` rimuove un allegato. Tutte e tre sono ripetibili e ne serve
almeno una (altrimenti codice di uscita 2). I file vengono caricati per primi, in ordine: se uno
viene rifiutato il comando termina con codice **11** e il post non cambia.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf --remove 9470
```

La tabella mostra `post_id`, `added` e `updated` (come `id nome`) e `removed_ids`;
`--output json --full` restituisce la risposta completa.

## `posts delete POST_ID` e `posts mark-erasable POST_ID` { #posts-delete-post_id-and-posts-mark-erasable-post_id }

`delete` rimuove il post; `mark-erasable` lo rimuove e lo marca per la futura cancellazione
fisica. Dopo l'uno o l'altro comando il post non è più leggibile (`404`). Entrambi stampano l'id
del post che hai chiesto (a `mark-erasable` il server risponde `postId: 0`).
Entrambi leggono prima il post e chiedono conferma con il suo id e il suo titolo
(`Delete post 21269 "Safety procedures Q4"? [y/N]`). `--yes` (`-y`) salta la conferma; senza un
terminale interattivo `--yes` è **obbligatorio** (codice di uscita 2, non viene eliminato niente).

```bash
pynteracta posts delete 21269
pynteracta posts mark-erasable 21269 --yes --output json   # {"post_id": 21269}
```

## `posts comment POST_ID` { #posts-comment-post_id }

```bash
pynteracta posts comment 21269 --text "Read and approved"
pynteracta posts comment 21269 --text "Agreed" --parent 5501 --client-uid reply-1
```

Serve `--text` o `--json`. `--attach PATH` (ripetibile) carica dei file e li allega al commento.
La tabella mostra `id`, `creator`, `text`, `creation_ts`.

```bash
pynteracta posts comment 21269 --text "Signed copy attached" --attach signed.pdf
```

## `posts get-for-create`, `posts get-for-edit`, `posts get-for-copy` { #posts-get-for-create-posts-get-for-edit-posts-get-for-copy }

Mostrano i dati che il server prepara per un form di creazione (`posts get-for-create
COMMUNITY_ID`), per una modifica (`posts get-for-edit POST_ID`) o per una copia
(`posts get-for-copy POST_ID`). Le tabelle di modifica e copia cominciano con `occ_token`, il
concurrency token che serve alla scrittura. `--no-attachments` tralascia gli allegati;
`--output json --full` restituisce la risposta completa.

```bash
pynteracta posts get-for-edit 21269
pynteracta posts get-for-copy 21269 --no-attachments --output json --full
```

## Workflow: `posts workflow-screen`, `posts workflow-execute`, `posts workflow-edit-screen` { #workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen }

`posts capabilities POST_ID` elenca le transizioni consentite (`workflow_operations`, come
`ID nome`). `posts workflow-screen POST_ID [--operation ID]` mostra la schermata dello stato
corrente, o di una transizione, con il suo `screen_occ_token` e una riga per campo
(`screen_data.<id>`).

```bash
pynteracta posts workflow-screen 21269 --operation 12
pynteracta posts workflow-execute 21269 12                         # transizione senza schermata
pynteracta posts workflow-execute 21269 12 --screen-data 5=approved
pynteracta posts workflow-edit-screen 21269 --screen-data 5=reviewed
```

`workflow-execute` senza dati di schermata invia un body vuoto e non legge niente. Con
`--screen-data` o `--json` legge prima la schermata della transizione e rimanda i suoi dati, con i
tuoi campi sostituiti, insieme al `screen_occ_token` appena letto; `--screen-occ-token N` invia
invece `N`. `workflow-edit-screen` fa lo stesso sulla schermata dello stato corrente.
