# Post evento { #event-posts }

I post con una data, un luogo e degli invitati: crearli, modificarli e rispondere all'invito.

## Esempi { #examples }

### Invitare qualcuno a una riunione { #invite-people-to-a-meeting }

Inizio, fine, luogo e almeno un invitato sono obbligatori. Gli orari sono nel fuso
`Europe/Rome`, se non indichi `--timezone`.

```bash
pynteracta posts create-event 79 --title "Quarterly review" --location "Room A" \
    --start 2026-11-05T10:00 --end 2026-11-05T12:00 --invite-user 1042
```

```text
Event post 21290 created in community
                 79
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value            ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ id             │ 21290            │
│ community_id   │ 79               │
│ title          │ Quarterly review │
│ visibility     │ 2                │
│ next_occ_token │ 1                │
└────────────────┴──────────────────┘
```

### Controllare data e luogo { #check-date-and-place }

Gli altri comandi non mostrano i dati dell'evento; questo sì:

```bash
pynteracta posts get-event-for-edit 21290
```

```text
           Event post 21290 (for edit)
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                ┃ Value                     ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ occ_token          │ 5                         │
│ community_id       │ 79                        │
│ custom_id          │                           │
│ title              │ Quarterly review          │
│ start_at           │ 2026-11-05T10:00:00+01:00 │
│ end_at             │ 2026-11-05T12:00:00+01:00 │
│ timezone           │ Europe/Rome               │
│ all_day            │ False                     │
│ location           │ Room A                    │
│ participants_count │ 3                         │
│ visibility         │ 2                         │
└────────────────────┴───────────────────────────┘
```

### Cambiare sala { #change-the-room }

Indica di nuovo gli invitati a ogni modifica, altrimenti il server la rifiuta.

```bash
pynteracta posts edit-event 21290 --location "Room B" --invite-user 1042
```

```text
      Event post 21290 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value            ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ id             │ 21290            │
│ community_id   │ 79               │
│ title          │ Quarterly review │
│ visibility     │ 2                │
│ next_occ_token │ 6                │
└────────────────┴──────────────────┘
```

### Rispondere a un invito { #answer-an-invitation }

```bash
pynteracta posts participate 21290 yes --notes "Arriving late"
```

```text
Participation to post 21290 recorded: yes
```

## Come funzionano i comandi degli eventi { #how-the-event-commands-work }

I post evento (tipo 2) hanno comandi propri. Seguono le regole dei
[comandi dei post personalizzati](posts-write.md#how-the-write-commands-work): una richiesta per scrittura, mai ripetuta, codice di uscita **9** su un `409`, le
opzioni che prevalgono su `--json` e questo sul post letto, `--attach` che carica prima della
scrittura e codice di uscita **11** se un caricamento fallisce. Dentro il blocco `event` l'unione
avviene chiave per chiave; `--invite-user` e `--invite-group` sostituiscono per intero gli utenti
o i gruppi invitati. `--description` invia testo semplice.

**Date.** `--start` ed `--end` accettano una data e ora ISO 8601 (`2026-11-05T10:00`) o una data
(`2026-11-05`, letta come mezzanotte locale), interpretate nel fuso di `--timezone` (nome IANA).
Con uno scostamento esplicito (`2026-11-05T10:00+02:00`) il fuso viene ignorato e la data viene
inviata in UTC. `--all-day` invia `allDay: true` e le date come sole date (`2026-11-05`), senza
fuso orario: il server rifiuta un orario o un fuso sugli eventi di tutto il giorno. Lo stesso
accade ogni volta che il blocco evento risultante dall'unione è di tutto il giorno, anche quando
`allDay` viene da `--json` o dal post letto.

**Invitati.** Il server vuole gli invitati in creazione, modifica e copia, con almeno un ospite:
nessun invitato, o solo collaboratori (`--invite-type 2`), fallisce con codice di uscita **6**
(`REQUIRED_FIELD event.inivations`). Senza `--invite-type` gli invitati sono ospiti.

## `posts create-event COMMUNITY_ID` { #posts-create-event-community_id }

```bash
pynteracta posts create-event 79 --start 2026-11-05T10:00 --end 2026-11-05T12:00 \
    --location "Room A" --invite-user 1042 --invite-group 3 \
    --title "Quarterly review" --description "Agenda attached." --attach agenda.pdf
pynteracta posts create-event 79 --start 2026-11-05 --end 2026-11-06 --all-day \
    --location "Everywhere" --invite-group 3 --title "Company days"
pynteracta posts create-event 79 --json event.json   # event.startAt nel file
```

| Opzione | Campo della richiesta |
|---|---|
| `--start`, `--end`, `--timezone` (predefinito `Europe/Rome`) | `event.startAt`, `event.endAt` (`{localDatetime}`), `event.timezone` |
| `--all-day` | `event.allDay` |
| `--location` | `event.location` |
| `--invite-user`, `--invite-group` (ripetibili) | `event.invitations.users`, `.groups` (elementi `{id}`) |
| `--invite-type` | `typeId` di ogni invitato (`0` ospite, `2` collaboratore); senza, gli invitati sono ospiti |
| `--notify-on-edit` | `event.invitations.sendEditPostNotifications` |
| `--title`, `--description` | `title`, `description` + `descriptionFormat: 2` |
| `--cover PATH` | `coverImageContentRef` (file caricato, prima di `--attach`) |
| `--attach PATH` (ripetibile) | `attachments` |
| `--watcher-user`, `--watcher-group` (ripetibili) | `watcherUserIds`, `watcherGroupIds` |
| `--visibility` | `visibility` (`1` privato, `2` pubblico) |
| `--announcement`, `--pinned`, `--draft` | `announcement`, `pinned`, `draft` (inviati solo se indicati) |
| `--scheduled-publication` | `scheduledPublication` |
| `--client-uid` | `clientUid` |
| `--json FILE\|-` | qualunque campo di `CreateEventPostRequestDTO` (per esempio `linkPreview`, invitati di tipi diversi) |

`--start` è obbligatoria a meno che `--json` non contenga `event.startAt` (altrimenti codice di
uscita 2, nessuna richiesta); il server vuole anche `--end`, `--location` e gli invitati. La
tabella mostra `id`, `community_id`, `title`, `visibility`, `next_occ_token`: le risposte delle
scritture non contengono il blocco evento, quindi leggilo con `posts get-event-for-edit`.

## `posts edit-event POST_ID` { #posts-edit-event-post_id }

Stesse opzioni di `posts create-event` tranne `--announcement` e `--client-uid`, più
`--remove-watcher-user`, `--remove-watcher-group` (`--watcher-user` e `--watcher-group` aggiungono
osservatori) e `--occ-token`. Il comando è una **patch**: legge il post
(`event-post-data-for-edit`) e rimanda titolo, descrizione formattata, visibilità, copertina e
blocco evento (date, fuso orario, indicatore di tutto il giorno, luogo, invitati come
`{id, typeId}`, senza le chiavi di sola lettura), sostituiti prima da `--json` e poi dalle opzioni.
Senza `--timezone`, `--start` ed `--end` sono letti nel fuso dell'evento; con `--timezone` il fuso
dell'evento cambia. `--cover PATH` sostituisce la copertina. Il server sostituisce l'intero post,
ed è per questo che il comando rimanda ciò che ha letto; gli invitati sono l'eccezione, perché il
form li restituisce vuoti: passali di nuovo con `--invite-user`/`--invite-group` (o con
`invitations` in `--json`) a ogni modifica, altrimenti il server rifiuta la modifica.

```bash
pynteracta posts edit-event 21269 --location "Room B" --invite-user 1042
pynteracta posts edit-event 21269 --start 2026-11-06T09:00 --end 2026-11-06T11:00 --invite-user 1042
pynteracta posts edit-event 21269 --invite-user 1042 --invite-user 1099 --notify-on-edit
```

## `posts copy-event POST_ID` { #posts-copy-event-post_id }

Copia un post evento in uno nuovo: stesse opzioni di `posts create-event` più `--occ-token`. Il
post viene letto (`event-post-data-for-copy`) e titolo, descrizione, visibilità, indicatore di
annuncio, copertina e blocco evento vengono copiati, salvo che tu li sostituisca. `--timezone` è
`Europe/Rome` se non indicata. La tabella mostra il post **nuovo**. Come per `edit-event`, passa
di nuovo gli invitati.

```bash
pynteracta posts copy-event 21269 --title "Quarterly review (Q1)" \
    --start 2027-02-04T10:00 --end 2027-02-04T12:00 --invite-user 1042
```

## `posts participate POST_ID yes|maybe|no` { #posts-participate-post_id-yesmaybeno }

Risponde all'invito con l'identità autenticata (l'identità tecnica con un service account,
accettata anche quando non è invitata). `--notes TEXT` aggiunge una nota in testo semplice,
inviata come delta formattato di una riga (l'unico formato che il server accetta). Stampa
`Participation to post 21269 recorded: yes`; `--output json` stampa
`{"post_id", "answer", "type_id"}`. Qualunque altra risposta è un errore d'uso (codice di uscita
2, nessuna richiesta); un post che non esiste o che non è un evento termina con codice **5**.

```bash
pynteracta posts participate 21269 yes --notes "Arriving late"
pynteracta posts participate 21269 no --output json
```

## `posts get-event-for-create`, `posts get-event-for-edit`, `posts get-event-for-copy` { #posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy }

Mostrano i dati che il server prepara per un nuovo post evento (`posts get-event-for-create
COMMUNITY_ID`), per una modifica o per una copia (`POST_ID`). Le tabelle di modifica e copia
cominciano con `occ_token`, poi `title`, `start_at`, `end_at`, `timezone`, `all_day`, `location`
(e `community_id`, `participants_count` per la modifica), `visibility`. `--no-attachments`
tralascia gli allegati; `--output json --full` restituisce la risposta completa.

```bash
pynteracta posts get-event-for-edit 21269
pynteracta posts get-event-for-copy 21269 --no-attachments --output json --full
```
