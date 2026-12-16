# Leggere i post { #reading-posts }

I comandi `posts` che leggono: cercare i post di una community, aprirne uno, vederne i commenti,
la cronologia e che cosa puoi farci. Per creare e modificare i post vedi
[Scrivere i post](posts-write.md) e [Post evento](events.md).

## Esempi { #examples }

### Cercare i post di una community { #search-the-posts-of-a-community }

`--community` è obbligatoria; l'id si trova con
[`communities list`](communities.md#find-a-community-and-its-fields).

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

Restringi la ricerca con i filtri, che si possono combinare:

```bash
pynteracta posts list --community 79 --title drill --created-from 2026-10-01
```

```text
                             Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ community_id ┃ creation_ts             ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21275 │ Evacuation drill: results │ 79           │ 2026-10-07 08:00:00 UTC │
└───────┴───────────────────────────┴──────────────┴─────────────────────────┘
```

### Contare i post da rivedere { #count-the-posts-to-review }

`--count` stampa solo il numero, pronto per uno script. Qui `32` è l'id dello stato di workflow
"In review", preso da
[`communities workflow`](communities.md#find-the-states-of-a-workflow).

```bash
pynteracta posts list --community 79 --workflow-status 32 --count
```

```text
3
```

### Aprire un post e leggerne i commenti { #open-a-post-and-read-its-comments }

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

```bash
pynteracta posts comments 21269
```

```text
                     Comments (post 21269)
┏━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ text                        ┃ creation_ts             ┃
┡━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 5501 │ Clear, thank you!           │ 2026-10-02 08:00:00 UTC │
│ 5502 │ The floor plan is attached. │ 2026-10-03 08:00:00 UTC │
└──────┴─────────────────────────────┴─────────────────────────┘
```

### Ottenere il link a un post { #get-the-link-to-a-post }

```bash
pynteracta posts get 21269 --web-url --fields id,title,web_url
```

```text
                                   Post 21269
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                ┃ web_url                                        ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21269 │ Safety procedures Q4 │ https://interacta.example.it/portal/post/21269 │
└───────┴──────────────────────┴────────────────────────────────────────────────┘
```

### Vedere che cosa puoi fare con un post { #see-what-you-can-do-with-a-post }

`workflow_operations` elenca le transizioni che puoi eseguire, con l'id che serve a
[`posts workflow-execute`](posts-write.md#approve-a-post).

```bash
pynteracta posts capabilities 21269
```

```text
                 Capabilities (post 21269)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                           ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ can_view_detail               │ True                     │
│ can_modify                    │ True                     │
│ can_delete                    │ True                     │
│ can_view_comment              │ True                     │
│ can_add_comment               │ True                     │
│ can_edit_like                 │ True                     │
│ can_edit_follow               │ True                     │
│ can_copy                      │ True                     │
│ can_edit_attachments          │ True                     │
│ can_edit_workflow_screen_data │ False                    │
│ workflow_operations           │ 12 Approve, 13 Send back │
└───────────────────────────────┴──────────────────────────┘
```

## `posts get` { #posts-get }

Legge un post dato il suo id.

```bash
pynteracta posts get 21269
pynteracta posts get 21269 --web-url --output json
```

La tabella mostra anche `draft` (bozza o pubblicato) e `publication_ts` (momento della
pubblicazione, mostrato come `creation_ts`). Con `--fields` usa i nomi originali:
`--fields draft,publicationTimestamp`.

## `posts list` { #posts-list }

Elenca i post di una community. `--community` è obbligatoria.

```bash
pynteracta posts list --community 79
pynteracta posts list --community 79 --all --web-url
pynteracta posts list --community 79 --page-size 20 --output json

# Ordinamento
pynteracta posts list --community 79 --order-by postLastModifyAndCommentTimestamp --desc
pynteracta posts list --community 79 --order-by postTitle --asc
pynteracta posts list --community 79 --order-by postCustomField-1954 --desc --pinned-first

# Filtri sul testo e sull'autore
pynteracta posts list --community 79 --title "Incident" --contains-text "CVE-2025"
pynteracta posts list --community 79 --created-by 101 --created-by 102

# Intervallo di date (l'API Python accetta ISO-8601, epoch-ms o datetime)
pynteracta posts list --community 79 --created-from 2025-01-01T00:00:00+00:00
pynteracta posts list --community 79 --created-from 2025-01-01 --created-to 2025-06-30

# Filtri per hashtag, tipo di post, workflow
pynteracta posts list --community 79 --hashtag 5 --hashtag 12
pynteracta posts list --community 79 --post-type 1
pynteracta posts list --community 79 --workflow-status 3 --workflow-status 4

# Filtri sui campi personalizzati (COLUMN:TYPEID:VAL[,VAL])
pynteracta posts list --community 79 --field-filter 1411:4:226
pynteracta posts list --community 79 --field-filter "1954:2:1780264800000,1780955999999"
pynteracta posts list --community 79 --field-filter 1957:3:firewall

# Più filtri sui campi personalizzati
pynteracta posts list --community 79 \
    --field-filter 1411:4:226,512 \
    --field-filter 1957:3:error

# Filtri sui campi delle schermate di workflow (stessa grammatica, vanno in screenFieldFilters)
pynteracta posts list --community 79 --screen-field-filter 2001:1:7
pynteracta posts list --community 79 \
    --field-filter 1411:4:226 \
    --screen-field-filter 2001:4:7,9

# Filtri personali e sui post fissati
pynteracta posts list --community 79 --followed-by-me --only-pinned
pynteracta posts list --community 79 --to-manage --mentioned
pynteracta posts list --community 79 --to-manage-standard-tasks --to-manage-processes

# Descrizione, gruppo dell'autore, intervallo della data di modifica, visibilità
pynteracta posts list --community 79 --description "budget" --visibility 1
pynteracta posts list --community 79 --created-by-group 12 --modified-from 2026-01-01
pynteracta posts list --community 79 --hashtag 3 --hashtag 5 --hashtags-and   # AND invece di OR

# Passaggio generico (per i campi meno comuni di communityPostFilters)
pynteracta posts list --community 79 --filter draft_type=1

# Conta i post trovati (stampa solo il numero), riprendi da un page token
pynteracta posts list --community 79 --mentioned --count
pynteracta posts list --community 79 --page-size 50 --page-token eyJwYWdlIjoyfQ
```

**Opzioni di paginazione:**

| Opzione | Descrizione |
|---|---|
| `--page-size INT` | Elementi per pagina. |
| `--all` | Scorre tutte le pagine. Esclude `--page-token` e `--count` (codice 2). |
| `--page-token TEXT` | Legge una pagina precisa. Quando la risposta ha una pagina successiva, `Next page token: <token>` viene stampato su **stderr** (nascosto da `--quiet`); stdout resta il solo contenuto. |
| `--count` | Stampa **solo** il numero totale di elementi trovati (`totalItemsCount`) e termina con 0. Valgono tutte le opzioni di filtro; quelle di presentazione vengono ignorate. Termina con 1 se il server non restituisce il totale. |

**Opzioni di ordinamento:**

| Opzione | Descrizione |
|---|---|
| `--order-by TEXT` | Campo di ordinamento (vedi la tabella qui sotto). |
| `--desc / --asc` | Direzione dell'ordinamento. Il decrescente è il predefinito; `orderBy` (predefinito `postLastModifyAndCommentTimestamp`) e `orderDesc` vengono sempre inviati. |
| `--pinned-first / --no-pinned-first` | I post fissati compaiono prima degli altri. |

Valori validi di `--order-by`: `postCustomId`, `postTitle`, `postCreatorUser`,
`postCreationTimestamp`, `postLastModifyUser`, `postLastModifyTimestamp`,
`postLastModifyAndCommentTimestamp`, `postViewedByMeTimestamp`, `postModifiedByMeTimestamp`,
`postCommentedByMeTimestamp`, `postScheduledPublication`, `postRecency`,
`postCustomField-{id}`. I valori non validi terminano con codice 6 (`EXIT_VALIDATION`).

**Opzioni di filtro:**

| Opzione | Descrizione |
|---|---|
| `--title TEXT` | Filtra per titolo del post (corrispondenza parziale). |
| `--contains-text TEXT` | Ricerca full-text su titolo e corpo. |
| `--created-by INT` | Filtra per id dell'utente autore. Ripetibile. |
| `--hashtag INT` | Filtra per id dell'hashtag. Ripetibile. |
| `--post-type INT` | Filtra per tipo di post (1=CUSTOM, 2=EVENTO, 3=QUESTIONARIO). Ripetibile. |
| `--workflow-status INT` | Filtra per id dello stato del workflow. Ripetibile. |
| `--created-from TEXT` | Limite inferiore della data di creazione (stringa ISO-8601 o intero epoch-ms). |
| `--created-to TEXT` | Limite superiore della data di creazione. |
| `--followed-by-me / --no-followed-by-me` | Solo i post seguiti dall'utente corrente. |
| `--to-manage / --no-to-manage` | Solo i post che l'utente corrente deve gestire. |
| `--to-manage-standard-tasks / --no-to-manage-standard-tasks` | Solo i post con task standard che l'utente corrente deve gestire. |
| `--to-manage-processes / --no-to-manage-processes` | Solo i post con transizioni di workflow che l'utente corrente deve eseguire. |
| `--only-pinned / --no-only-pinned` | Solo i post fissati. |
| `--description TEXT` | Filtra per descrizione del post (corrispondenza parziale). |
| `--created-by-group INT` | Filtra per id del gruppo dell'autore. Ripetibile. |
| `--modified-from TEXT` | Limite inferiore dell'ultima modifica (stringa ISO-8601 o intero epoch-ms). |
| `--modified-to TEXT` | Limite superiore dell'ultima modifica. |
| `--hashtags-and / --no-hashtags-and` | Combina i valori di `--hashtag` in AND (predefinito: OR). |
| `--visibility INT` | Filtra per id della visibilità. |
| `--mentioned / --no-mentioned` | Solo i post in cui l'utente corrente è menzionato. |

**Filtro sui campi personalizzati (`--field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Formato: `COLUMN_ID:TYPE_ID:VALUE[,VALUE]`; tutti e tre i segmenti sono obbligatori.

| `TYPE_ID` | Operatore | `VALUE` |
|---|---|---|
| `1` | EQUAL | valore singolo |
| `2` | INTERVAL | due interi epoch-ms (`from,to`) |
| `3` | LIKE | sottostringa |
| `4` | IN | uno o più id di enum o di entità |
| `5` | CONTAINS | valore singolo |
| `6` | IS_NULL_OR_IN | uno o più id |
| `7` | IS_EMPTY | vuoto, ma il terzo segmento è obbligatorio: `COLUMN:7:` (con i due punti finali) |

I token che sembrano interi diventano `int`; gli altri restano `str`. L'opzione è ripetibile. Un
valore malformato (meno di tre segmenti, oppure `COLUMN`/`TYPE_ID` non interi) termina con codice
1 e indica l'opzione sbagliata; lo stesso vale per `--screen-field-filter`.

**Filtro sui campi delle schermate di workflow (`--screen-field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Stessa grammatica, stesso parser e stessa tabella dei `TYPE_ID` di `--field-filter`, ma le voci
vengono inviate come `screenFieldFilters` (campi delle schermate di workflow) invece che come
`postFieldFilters` (campi personalizzati del post). Le due opzioni si combinano liberamente e sono
entrambe ripetibili. Gli id di colonna dei campi di schermata sono gli id dei campi delle
schermate di workflow definiti nella definizione dei post della community (li elenca
`communities workflow COMMUNITY_ID`). I valori passano senza convalida lato client, come per
`--field-filter`.

**Convalida facoltativa (`--validate`):**

Con `--validate`, il comando legge una volta la definizione dei post della community e controlla
ogni `--field-filter` / `--screen-field-filter` prima dell'invio: l'id di colonna deve esistere
(tra i campi personalizzati per `--field-filter`, tra i campi delle schermate di workflow per
`--screen-field-filter`),
il `TYPE_ID` deve corrispondere al tipo di campo quando l'abbinamento è noto, e i parametri di
tipo enum devono essere id di valori validi. Un controllo fallito termina con codice 6
(`EXIT_VALIDATION`) e la chiamata di elenco non parte. Senza filtri sui campi l'opzione non fa
niente (nessuna richiesta in più).

```bash
pynteracta posts list --community 79 --field-filter 1411:4:226 --validate
```

**Passaggio generico (`--filter KEY=VALUE`):**

Per i campi di `communityPostFilters` che non hanno un'opzione dedicata, passa `KEY=VALUE`. La
chiave viene convertita da `snake_case` a `camelCase`. I valori vengono tipizzati: `true`/`false`
(maiuscole o minuscole) diventano booleani, i letterali interi diventano interi, tutto il resto
resta una stringa. Ripetibile.

Vedi [Filtrare e ordinare i post](../../guides/filtering-posts.md) per una guida completa con esempi,
che copre l'API Python, la scoperta dei campi personalizzati, l'API del costruttore e la convalida
facoltativa.

## `posts get-by-client-uid` { #posts-get-by-client-uid }

Legge un post dato il suo client UID (il campo `customId` impostato da chi usa l'API).

```bash
pynteracta posts get-by-client-uid MY-UID-001
pynteracta posts get-by-client-uid MY-UID-001 --web-url --output json
```

## `posts capabilities` { #posts-capabilities }

Mostra le capacità del principal su un post (vedere, modificare, eliminare,
commentare, mettere like, seguire e così via).

```bash
pynteracta posts capabilities 21269
pynteracta posts capabilities 21269 --output json
```

La tabella selezionata mostra le capacità principali (`can_view_detail`, `can_modify`,
`can_delete`, `can_view_comment`, `can_add_comment`, `can_edit_like`, `can_edit_follow`). Usa
`--full` per vederle tutte, compresi `canEditComment`, `canEditWorkflowScreenData` e così via.

## `posts history` { #posts-history }

Elenca le voci della cronologia delle modifiche e degli eventi di un post.

```bash
pynteracta posts history 21269
pynteracta posts history 21269 --all --page-size 50
pynteracta posts history 21269 --output json
```

## `posts global-stream` { #posts-global-stream }

Flusso della home trasversale alle community. Restituisce i post creati, modificati, toccati o
eliminati in tutte le community a cui il soggetto ha accesso.

```bash
pynteracta posts global-stream
pynteracta posts global-stream --all
pynteracta posts global-stream --sync-token <token>
```

## `posts community-list` { #posts-community-list }

Elenca i post di una community con l'endpoint `data/community-list/{communityId}`
(`ListCommunityPostsRequestDTO`). Il comando della CLI offre **solo la paginazione**
(`--page-size`, `--all`) più `--web-url` e le opzioni di presentazione: non ha opzioni di filtro
né di ordinamento. I filtri propri dell'endpoint (titolo, descrizione, intervalli di date, stato
del workflow, …) si raggiungono da Python con `client.posts.community_list(community_id, **filters)`
o con `community_list_raw()`.

**Differenza da `posts list`:** `posts list` chiama `data/list/community/{communityId}` con
`ListCommunityPostsFilteredRequestDTO` ed è il comando con tutti i filtri e gli ordinamenti
(opzioni selezionate, filtri sui campi personalizzati, `--validate`, `--count`, `--page-token`).
Usa `posts list` ogni volta che devi filtrare; usa `posts community-list` solo per scorrere i post
di una community così come li restituisce l'altro endpoint.

```bash
pynteracta posts community-list --community 79
pynteracta posts community-list --community 79 --all --page-size 50
pynteracta posts community-list --community 79 --output json
```

## `posts check-visibility` { #posts-check-visibility }

Controlla quali dei post richiesti sono visibili al soggetto corrente.
Passa `--with-comments` per conoscere anche la visibilità dei commenti di ogni post.

```bash
pynteracta posts check-visibility 21269 21270
pynteracta posts check-visibility 21269 21270 --with-comments
pynteracta posts check-visibility 21269 --output json
```

## `posts comments` { #posts-comments }

Elenca i commenti di un post.

```bash
pynteracta posts comments 21269
pynteracta posts comments 21269 --all --output json
```
