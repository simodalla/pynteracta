# Filtrare e ordinare i post { #filtering-and-sorting-posts }

Questa guida copre tutte le possibilità di filtro e di ordinamento di
`client.posts.list_in_community()` e `client.posts.iterate_in_community()`.

---

## Ordinamento { #ordering }

```python
from pathlib import Path

from pynteracta.auth import load_service_account_key
from pynteracta.client import InteractaClient

key = load_service_account_key(Path("sa.json"))

with InteractaClient(base_url="https://interacta.example.it", credentials=key) as client:
    # Prima i modificati più di recente (comportamento predefinito dell'API)
    page = client.posts.list_in_community(
        56,
        order_by="postLastModifyAndCommentTimestamp",
        order_desc=True,
    )

    # In ordine alfabetico per titolo, crescente
    page = client.posts.list_in_community(
        56,
        order_by="postTitle",
        order_desc=False,
    )

    # Ordinamento per un campo personalizzato di tipo data e ora
    page = client.posts.list_in_community(
        56,
        order_by="postCustomField-1954",
        order_desc=True,
        pinned_first=True,  # i post fissati compaiono sempre per primi
    )
```

**Valori statici ammessi per `order_by`:**

| Valore | Descrizione |
|---|---|
| `postCustomId` | Id personalizzato o sequenziale del post |
| `postTitle` | Titolo |
| `postCreatorUser` | Utente che ha creato il post |
| `postCreationTimestamp` | Data di creazione |
| `postLastModifyUser` | Autore dell'ultima modifica |
| `postLastModifyTimestamp` | Data dell'ultima modifica |
| `postLastModifyAndCommentTimestamp` | Data dell'ultima modifica o dell'ultimo commento |
| `postViewedByMeTimestamp` | Ultima visualizzazione da parte dell'utente corrente |
| `postModifiedByMeTimestamp` | Ultima modifica da parte dell'utente corrente |
| `postCommentedByMeTimestamp` | Ultimo commento da parte dell'utente corrente |
| `postScheduledPublication` | Data di pubblicazione programmata |
| `postRecency` | Punteggio di recentezza |
| `postCustomField-{id}` | Ordinamento per il campo personalizzato con l'id di colonna indicato |

Un valore non valido solleva subito `ValidationError`, lato client e senza chiamate di rete.

---

## Filtri comuni { #common-filters }

Tutti gli argomenti di filtro corrispondono a campi di `communityPostFilters`. Sono tutti
facoltativi: ometti quelli che non ti servono.

```python
from datetime import datetime, timezone

with InteractaClient(base_url="https://interacta.example.it", credentials=key) as client:
    page = client.posts.list_in_community(
        56,
        # Filtri sul testo
        title="Incident",
        description="firewall",
        contains_text="CVE-2025",

        # Filtri sull'autore
        created_by_user_ids=[101, 102],
        created_by_group_ids=[37],

        # Intervallo di date (accetta int in epoch-ms, datetime o stringa ISO-8601)
        creation_timestamp_from="2025-01-01T00:00:00+00:00",
        creation_timestamp_to=datetime(2025, 6, 30, tzinfo=timezone.utc),

        # Hashtag
        hashtag_ids=[5, 12],
        hashtags_logical_and=True,   # richiede TUTTI gli hashtag (predefinito: OR)

        # Tipo di post: 1=CUSTOM, 2=EVENTO, 3=QUESTIONARIO
        post_types=[1],

        # Workflow
        current_workflow_status_ids=[3, 4],

        # Visibilità: 1=PUBLIC, 2=PRIVATE (verifica l'enum del tuo tenant)
        visibility=1,

        # Filtri personali
        followed_by_me=True,
        mentioned=True,
        to_manage=True,
        to_manage_standard_tasks=True,  # task standard che devo gestire
        to_manage_processes=True,  # transizioni di workflow che devo eseguire
        only_pinned=True,
    )
```

### Formati dei filtri sulle date { #date-filter-formats }

Gli argomenti `*_timestamp_from` / `*_timestamp_to` accettano tre forme equivalenti:

```python
# int in epoch-millisecondi
creation_timestamp_from=1735689600000

# oggetto datetime (senza fuso → si assume UTC)
from datetime import datetime, timezone
creation_timestamp_from=datetime(2025, 1, 1, tzinfo=timezone.utc)

# stringa ISO-8601
creation_timestamp_from="2025-01-01T00:00:00+00:00"
```

---

## Filtri sui campi personalizzati { #custom-field-filters }

I campi personalizzati si filtrano con `post_field_filters` (oppure `screen_field_filters` per i
campi delle schermate di workflow). Ogni voce richiede tre valori:

- `column_id`: l'id numerico del campo, preso dalla definizione dei post della community;
- `type_id`: l'operatore del filtro (vedi l'enum `FilterType`);
- `parameters`: una lista di valori il cui tipo dipende da `type_id`.

### Valori di FilterType { #filtertype-values }

| `FilterType` | int | `parameters` |
|---|---|---|
| `EQUAL` | 1 | `[value]` |
| `INTERVAL` | 2 | `[from_epoch_ms, to_epoch_ms]` |
| `LIKE` | 3 | `["substring"]` |
| `IN` | 4 | `[id1, id2, ...]` |
| `CONTAINS` | 5 | `[value]` |
| `IS_NULL_OR_IN` | 6 | `[id1, ...]` |
| `IS_EMPTY` | 7 | `[]` |

### Corrispondenza tra tipo di campo e operatore (confermata) { #field-type-operator-mapping-confirmed }

| Tipo di campo | `FilterType` consigliato |
|---|---|
| ENUM, ENUM_LIST, HIERARCHICAL_ENUM, GENERIC_ENTITY_LIST | `IN` |
| DATE, DATETIME | `INTERVAL` |
| STRING, TEXT_AREA, DELTA_AREA | `LIKE` |

### Costruire i filtri per id { #building-filters-by-id }

```python
from pynteracta.models.facade.post_filters import FilterType, PostFieldFilter

with InteractaClient(base_url="https://interacta.example.it", credentials=key) as client:
    page = client.posts.list_in_community(
        56,
        post_field_filters=[
            # Campo ENUM "Tipologia" IN [226 "Manutenzione sistemistica"]
            PostFieldFilter(column_id=1411, type_id=FilterType.IN, parameters=[226]),
            # Campo DATETIME "Data e ora inizio" in un intervallo di date
            PostFieldFilter(
                column_id=1954,
                type_id=FilterType.INTERVAL,
                parameters=[1780264800000, 1780955999999],
            ),
            # Campo DELTA_AREA "Causa" LIKE sottostringa
            PostFieldFilter(column_id=1957, type_id=FilterType.LIKE, parameters=["firewall"]),
        ],
    )
```

Sono accettati anche dict semplici, con chiavi sia in `camelCase` sia in `snake_case`:

```python
post_field_filters=[
    {"columnId": 1411, "typeId": 4, "parameters": [226]},
]
```

---

## Scoprire i campi: la definizione dei post { #discovering-fields-the-post-definition }

Per trovare i valori di `column_id` della tua community e i `parameters` ammessi per gli enum,
leggi la definizione dei post della community (esposta già dalla v0.1.0):

```python
pd = client.communities.post_definition(56)

for fd in pd.field_definitions:
    if not fd.searchable:
        continue
    print(f"{fd.id:5}  {fd.type.name if fd.type else '?':20}  {fd.label}")
    for ev in fd.enum_values:
        status = " [deleted]" if ev.deleted else ""
        print(f"         {ev.id:6}  {ev.label}{status}")
```

Esempio di output:

```
 1411  ENUM                 Tipologia
          226  Manutenzione sistemistica (aggiornamenti software, ecc..)
          512  Modifica configurazioni (firewall, console amministrative..)
           28  Generica
           26  Progetto [deleted]
 1954  DATETIME             Data e ora inizio
 1957  DELTA_AREA           Causa
```

---

## Costruire i filtri per etichetta { #building-filters-by-label }

`PostFieldFilterBuilder` risolve l'`externalId` o l'etichetta (`label`) di un campo nel suo `column_id`, e
l'etichetta (`label`) di un valore di enum nel suo `id` numerico, così non devi conoscere gli id
in anticipo.

```python
from pynteracta.models.facade.post_filters import PostFieldFilterBuilder, FilterType

pd = client.communities.post_definition(56)
builder = PostFieldFilterBuilder(pd)

page = client.posts.list_in_community(
    56,
    post_field_filters=[
        # Per externalId del campo + etichetta del valore di enum
        builder.build("assegnatario", [3872]),          # externalId "assegnatario" = col 1415
        builder.build("Tipologia", ["Generica"]),        # l'etichetta si risolve nell'id 28
        builder.build("Tipologia", ["Manutenzione sistemistica (aggiornamenti software, ecc..)"]),

        # Per etichetta del campo + type_id indicato in modo esplicito
        builder.build("Data e ora inizio",
                      [1780264800000, 1780955999999],
                      type_id=FilterType.INTERVAL),

        # Per column_id numerico (tipo dedotto dal tipo del campo)
        builder.build(1957, ["firewall"]),
    ],
)
```

**Regole di risoluzione:**

- `externalId` ha la precedenza su `label`: usalo quando c'è, perché è stabile e univoco.
- I valori di enum eliminati sono **esclusi in modo predefinito**. Per includerli passa
  `include_deleted=True` al costruttore del builder.
- Le etichette duplicate sollevano `ValidationError`: in quel caso usa direttamente l'id
  numerico.

---

## Convalida facoltativa { #opt-in-validation }

Passa `validate_with=` per convalidare i filtri sui campi personalizzati rispetto alla
definizione dei post prima della chiamata di rete. Se un `column_id` non esiste o l'id di un
parametro non è un valore di enum valido, viene sollevato subito `ValidationError`, senza alcuna
richiesta all'API.

```python
pd = client.communities.post_definition(56)

# Solleva subito ValidationError se il column_id 9999 non è nella definizione dei post
page = client.posts.list_in_community(
    56,
    post_field_filters=[
        PostFieldFilter(column_id=9999, type_id=FilterType.IN, parameters=[1]),
    ],
    validate_with=pd,
)
```

Cosa controlla `validate_with`:

1. Che ogni `column_id` esista tra le definizioni dei campi della community.
2. Che, per i campi enum (ENUM / ENUM_LIST / HIERARCHICAL_ENUM), ogni id in `parameters` sia un
   valore di enum valido (non eliminato, in modo predefinito).
3. Che il `type_id` sia compatibile con il tipo del campo per le coppie confermate (per esempio,
   `LIKE` su un campo ENUM solleva un errore). I tipi di campo non confermati vengono saltati
   (controllo permissivo).

L'equivalente nella CLI è `posts list --validate`, che legge la definizione dei post al posto tuo
e applica gli stessi controlli a `--field-filter` e `--screen-field-filter` (codice di uscita 6
in caso di errore):

```bash
pynteracta posts list --community 56 --field-filter 1411:4:226 --validate
```

---

## Escape hatch { #escape-hatches }

### Dict `community_post_filters` già costruito { #pre-built-community_post_filters-dict }

Per i campi meno usati che non hanno un argomento esplicito (per esempio `eventPostFilter`,
`acknowledgeTaskFilter`, `draftType`), passa un dict semplice:

```python
client.posts.list_in_community(
    56,
    community_post_filters={
        "eventPostFilter": {"startDateFrom": 1780264800000},
        "draftType": 1,
    },
)
```

Gli argomenti espliciti e `community_post_filters` vengono uniti; per le chiavi in comune
prevalgono gli argomenti espliciti.

### Passthrough con `**filters` (API Python) { #filters-passthrough-python-api }

Ogni argomento aggiuntivo viene convertito in camelCase e aggiunto al body della richiesta al
**livello principale** (non a `communityPostFilters`). L'unico campo di livello principale di
`ListCommunityPostsFilteredRequestDTO` senza un argomento esplicito è
`communityAttachmentFilters`, un dict con la forma di `CommunityAttachmentFiltersDTO` dello
swagger (`name`, `mimeTypes`, `mimeTypeCategory`, `types`, `createdByUserIds`,
`creationTimestampFrom/To`, …; il modello generato è uno stub opaco, quindi il dict viene
inoltrato così com'è):

```python
client.posts.list_in_community(
    56,
    community_attachment_filters={"mimeTypes": ["application/pdf"]},
)
```

Tutti gli altri campi di livello principale (`pageToken`, `pageSize`,
`calculateTotalItemsCount`, `orderBy`, `orderDesc`, `pinnedFirst`) hanno già un argomento
esplicito.

> **Nota sulla CLI:** `--filter KEY=VALUE` corrisponde a `community_post_filters`, non al livello
> principale del body.

### `list_in_community_raw()` { #list_in_community_raw }

Passa una `ListCommunityPostsFilteredRequestDTO` già costruita per intero:

```python
from pynteracta.models.facade.posts import ListCommunityPostsFilteredRequestDTO

req = ListCommunityPostsFilteredRequestDTO(
    orderBy="postTitle",
    pageSize=50,
)
client.posts.list_in_community_raw(56, req)
```

---

## Paginazione { #pagination }

```python
# Una sola pagina
page = client.posts.list_in_community(56, order_by="postTitle", page_size=50)
for post in page.items_typed:
    print(post.title)

# Tutte le pagine, scaricate quando servono
for post in client.posts.iterate_in_community(
    56,
    order_by="postCreationTimestamp",
    order_desc=False,
    post_types=[1],
    page_size=100,
):
    print(post.title)
```

Tutti gli argomenti accettati da `list_in_community` sono accettati anche da
`iterate_in_community`.
