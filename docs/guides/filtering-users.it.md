# Filtrare e ordinare gli utenti { #filtering-and-sorting-users }

Questa guida copre le possibilità di filtro e di ordinamento di `client.users.list()` e
`client.users.iterate()` (endpoint `POST admin/data/users`, servono permessi di amministratore),
e i loro equivalenti nella CLI su `pynteracta users list`. Ricalca la
[guida sui post](filtering-posts.md).

---

## Ordinamento { #ordering }

```python
from pathlib import Path

from pynteracta.auth import load_service_account_key
from pynteracta.client import InteractaClient

key = load_service_account_key(Path("sa.json"))

with InteractaClient(base_url="https://interacta.example.it", credentials=key) as client:
    # Ordinamento per id di campo, decrescente
    page = client.users.list(order_by="lastName", order_desc=True)

    # Crescente
    page = client.users.list(order_by="lastName", order_desc=False)
```

`order_by` corrisponde al campo della richiesta `orderTypeId`; `order_desc` corrisponde a
`orderDesc`. A differenza dei post, l'endpoint degli utenti **non ha un elenco pubblicato degli
id dei campi di ordinamento**, quindi `order_by` viene passato senza convalida lato client
(decisione Q-v0.8-2). Un valore sconosciuto viene rifiutato dal server con un `ValidationError`
(HTTP 400).

CLI:

```bash
pynteracta users list --order-by lastName --desc
pynteracta users list --order-by lastName --asc
```

---

## Filtri selezionati { #curated-filters }

Tutti gli argomenti di filtro sono facoltativi e corrispondono uno a uno ai campi di
`ListSystemUsersRequestDTO`.

```python
from datetime import datetime, timezone

with InteractaClient(base_url="https://interacta.example.it", credentials=key) as client:
    page = client.users.list(
        # Ricerca testuale su nome, cognome ed email
        full_text_filter="rossi",

        # Id di stato (enum specifico del tenant), workspace, community
        status_filter=[1, 2],
        workspace_ids=[10],
        community_ids=[20, 21],

        # Ruolo
        role="ADMIN",

        # Intervallo della data di creazione (int in epoch-ms, datetime o stringa ISO-8601)
        creation_timestamp_from="2025-01-01T00:00:00+00:00",
        creation_timestamp_to=datetime(2025, 6, 30, tzinfo=timezone.utc),

        # Intervallo dell'ultimo accesso: "chi non accede da …"
        last_access_timestamp_to="2026-01-01",
    )
```

| Argomento | Campo della richiesta | Opzione della CLI |
|---|---|---|
| `full_text_filter` | `fullTextFilter` | `--full-text TEXT` |
| `status_filter` | `statusFilter` | `--status INT` (ripetibile) |
| `workspace_ids` | `workspaceIds` | `--workspace INT` (ripetibile) |
| `community_ids` | `communityIds` | `--community INT` (ripetibile) |
| `role` | `role` | `--role TEXT` |
| `creation_timestamp_from` / `_to` | `creationTimestampFrom` / `To` | `--created-from` / `--created-to` |
| `last_access_timestamp_from` / `_to` | `lastAccessTimestampFrom` / `To` | `--last-access-from` / `--last-access-to` |
| `order_by` | `orderTypeId` | `--order-by TEXT` |
| `order_desc` | `orderDesc` | `--desc` / `--asc` |

### Formati dei filtri sulle date { #date-filter-formats }

I quattro argomenti `*_timestamp_*` accettano le stesse tre forme dell'API dei post:

```python
creation_timestamp_from=1735689600000                                   # int in epoch-ms
creation_timestamp_from=datetime(2025, 1, 1, tzinfo=timezone.utc)       # datetime (senza fuso → UTC)
creation_timestamp_from="2025-01-01T00:00:00+00:00"                     # stringa ISO-8601
```

Nella CLI sono accettati sia stringhe ISO-8601 sia interi in epoch-ms:

```bash
pynteracta users list --created-from 2025-01-01 --created-to 2025-06-30
pynteracta users list --last-access-to 1767225600000
```

---

## Escape hatch { #escape-hatches }

### Passthrough con `**filters` (API Python) { #filters-passthrough-python-api }

Ogni argomento aggiuntivo viene convertito in camelCase e aggiunto al body della richiesta.
Usalo per i campi meno usati di `ListSystemUsersRequestDTO` che non hanno un argomento
esplicito, per esempio `business_unit_ids`, `area_ids`, `manager_ids`, `lang`,
`login_provider_filter`, `people_section_enabled`, `reduced_profile`, o la famiglia
`*_prefix_full_text_filter`:

```python
client.users.list(
    business_unit_ids=[3],
    login_provider_filter=[2],
    email_prefix_full_text_filter="m.",
)
```

Gli argomenti espliciti e `**filters` vengono uniti in un unico body; un argomento esplicito pari
a `None` viene scartato.

### `--filter KEY=VALUE` nella CLI { #cli-filter-keyvalue }

Il passthrough della CLI converte le chiavi da `snake_case` a `camelCase` e dà un tipo al
valore: `true`/`false` diventano booleani, i letterali interi diventano interi, tutto il resto
resta una stringa. I campi che contengono liste (`business_unit_ids`, `login_provider_filter`, …)
non si possono esprimere con `--filter`; usa le opzioni ripetibili dedicate, dove esistono.

```bash
pynteracta users list --filter external_id_full_text_filter=EXT-1
pynteracta users list --filter reduced_profile=false --filter place=Bologna
```

### `list_raw()` { #list_raw }

Passa una `ListSystemUsersRequestDTO` già costruita per intero:

```python
from pynteracta.models.generated.external_v2 import ListSystemUsersRequestDTO

req = ListSystemUsersRequestDTO(fullTextFilter="rossi", pageSize=50, orderTypeId="lastName")
page = client.users.list_raw(req)
```

---

## Paginazione e conteggio { #pagination-and-counting }

```python
# Una sola pagina
page = client.users.list(page_size=50, status_filter=[1])
for user in page.items_typed:
    print(user.id, user.firstName, user.lastName, user.contactEmail)
print(page.next_page_token)   # None sull'ultima pagina

# Ripresa da un token
page2 = client.users.list(page_size=50, status_filter=[1], page_token=page.next_page_token)

# Tutte le pagine, quando servono: iterate() accetta ogni argomento di list()
for user in client.users.iterate(page_size=100, status_filter=[1]):
    print(user.id)

# Solo il totale
total = client.users.list(page_size=1, calculate_total_items_count=True).total_items_count
```

CLI:

```bash
pynteracta users list --status 1 --page-size 50          # una pagina; il token successivo su stderr
pynteracta users list --status 1 --page-token <TOKEN>    # ripresa
pynteracta users list --status 1 --all                   # tutte le pagine
pynteracta users list --status 1 --count                 # stampa solo il totale
```

Vedi il [riferimento della CLI](../usage/cli/users.md#users-list) per l'elenco completo delle opzioni, le
modalità di output e le opzioni di esportazione.
