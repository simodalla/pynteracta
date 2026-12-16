# Gruppi e membri { #groups-and-members }

Elencano i gruppi e i loro membri, e leggono il dettaglio di un gruppo. `groups get` usa
l'endpoint `admin/manage/groups/{groupId}/edit` (restituisce i membri e l'`occToken`).
`--web-url` su `groups get` porta direttamente alla pagina del gruppo nell'area admin.

## Esempi { #examples }

### Vedere i gruppi e chi ne fa parte { #see-the-groups-and-who-belongs-to-them }

```bash
pynteracta groups list
```

```text
                                   Groups
┏━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ id  ┃ name        ┃ email             ┃ members_count ┃ visible ┃ deleted ┃
┡━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ 201 │ QA          │ qa@example.it     │ 2             │ True    │ False   │
│ 202 │ Safety team │ safety@example.it │ 5             │ True    │ False   │
└─────┴─────────────┴───────────────────┴───────────────┴─────────┴─────────┘
```

```bash
pynteracta groups members 201
```

```text
                  Members of group 201
┏━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ first_name ┃ last_name ┃ email                ┃
┡━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ 1042 │ Maria      │ Rossi     │ m.rossi@example.it   │
│ 1099 │ Luca       │ Bianchi   │ l.bianchi@example.it │
└──────┴────────────┴───────────┴──────────────────────┘
```

### Sostituire un membro { #replace-a-member }

Aggiungi e togli con una sola richiesta. Gli id degli utenti si trovano con
[`users list`](users.md#find-the-id-of-a-user).

```bash
pynteracta groups edit-members 201 --add 1107 --remove 1099
```

```text
   Members of group 201 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value         ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━┩
│ group_id       │ 201           │
│ name           │ QA            │
│ email          │ qa@example.it │
│ visible        │ True          │
│ members_count  │ 2             │
│ next_occ_token │ 6             │
└────────────────┴───────────────┘
```

## `groups list` { #groups-list }

```bash
pynteracta groups list
pynteracta groups list --filter engineering
pynteracta groups list --order-by name --order-asc --all
pynteracta groups list --status 1 --status 2 --workspace 10   # filtri ripetibili
pynteracta groups list --web-url                              # aggiunge l'URL del gruppo nell'area admin
pynteracta groups list --output json
```

L'ordinamento passa internamente da `order_type_id`; valori validi di `--order-by`: `name`,
`email`. `--status INT` (→ `statusFilter`) e `--workspace INT` (→ `workspaceIds`) sono
ripetibili. Qui `--filter TEXT` è il filtro **full-text** su nome ed email, non il passaggio
generico `KEY=VALUE` disponibile in `posts list` / `users list`.

## `groups members GROUP_ID` { #groups-members-group_id }

```bash
pynteracta groups members 201
pynteracta groups members 201 --all --page-size 50
pynteracta groups members 201 --output json
```

## `groups get GROUP_ID` { #groups-get-group_id }

```bash
pynteracta groups get 201
pynteracta groups get 201 --web-url     # comprende l'URL del gruppo nell'area admin
pynteracta groups get 201 --output json --full
```

`occ_token` è il concurrency token per `groups edit` e `groups edit-members` (si vede come `occToken` con
`--full` o `--fields`). `creation_timestamp` compare come data e ora UTC in tabella e come
epoch-ms in JSON/YAML, come in `posts get`.

## `groups create` { #groups-create }

Crea un gruppo. **Vengono inviati solo i campi che indichi.**

```bash
pynteracta groups create --name QA --email qa@tenant.example.com --member 1042 --member 1099
pynteracta groups create --name "Service accounts" --system      # visible: false
pynteracta groups create --json body.json --output json --full
```

| Opzione | Campo della richiesta |
|---|---|
| `--name`, `--email`, `--external-id` | `name`, `email`, `externalId` |
| `--visible` / `--system` | `visible` (`true` = utilizzabile nelle menzioni, `false` = gruppo di sistema) |
| `--member ID` (ripetibile) | `memberIds` |
| `--json FILE\|-` | qualunque campo di `CreateGroupRequestDTO` (le chiavi sconosciute vengono rifiutate) |

La tabella predefinita mostra `group_id`, `name`, `email`, `visible`, `members_count`,
`next_occ_token`.

## `groups edit GROUP_ID` { #groups-edit-group_id }

Modifica un gruppo. Stesse opzioni di `groups create` tranne `--member`: i membri si cambiano con
`groups edit-members`, mai qui.

Il comando si comporta come una **patch**: i campi che non indichi mantengono il loro valore.
L'endpoint di modifica di Interacta vuole `name` e svuota l'email, l'id esterno e la visibilità
che mancano nella richiesta, quindi il comando legge prima il form di modifica e rimanda nome,
email, id esterno, visibilità **e l'elenco dei membri così come è stato letto**, sostituiti prima
da `--json` e poi dalle opzioni. `--json` con `memberIds` sostituisce l'intero elenco.

```bash
pynteracta groups edit 201 --name "QA team"
pynteracta groups edit 201 --system --occ-token 6     # invia il token 6 invece di quello letto
```

`409` → codice di uscita **9** con `Group 201 changed since it was read: fetch it again and
retry`; il comando non riprova mai da solo.

## `groups edit-members [GROUP_ID]` { #groups-edit-members-group_id }

Aggiunge e rimuove membri. Con un `GROUP_ID`, `--add ID` e `--remove ID` (ripetibili, almeno uno)
cambiano quel gruppo, con il token letto dal suo form di modifica o con quello di `--occ-token`
(e allora non si legge niente):

```bash
pynteracta groups edit-members 201 --add 1042 --add 1099 --remove 1007
pynteracta groups edit-members 201 --add 1042 --occ-token 6
```

Senza un `GROUP_ID`, `--json FILE|-` modifica più gruppi in una sola richiesta
(`EditMultipleGroupsMembersRequestDTO`: `groupMembers`, un `{id, occToken, addUserIds,
deleteUserIds}` per gruppo). Il server risponde `200` con i gruppi riusciti e quelli cambiati nel
frattempo; l'output ha una riga per gruppo con `result` = `success` o `concurrency_error`, e il
comando termina con codice **9** se almeno un gruppo è in conflitto. Non si riprova niente.

```bash
pynteracta groups edit-members --json members.json
pynteracta groups edit-members --json members.json --output json
```

La tabella predefinita mostra `group_id`, `name`, `members_count`, `next_occ_token` (il token
restituito dal server, valido per la modifica successiva dei membri) e, nella modifica multipla,
`result`.

## `groups delete GROUP_ID` { #groups-delete-group_id }

Elimina un gruppo. Il gruppo viene prima letto, e il suo id e il suo nome compaiono in una
richiesta di conferma (`Delete group 201 "QA"? [y/N]`). `--yes` (`-y`) salta la conferma; senza
un terminale interattivo è **obbligatorio** (codice di uscita 2, non viene eliminato niente).

```bash
pynteracta groups delete 201
pynteracta groups delete 201 --yes --output json   # {"group_id": 201}
```
