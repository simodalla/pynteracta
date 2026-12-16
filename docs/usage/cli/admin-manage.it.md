# Moduli di amministrazione e workspace { #admin-forms-and-workspaces }

Per chi amministra: i dati modificabili di workspace, cataloghi e credenziali degli utenti, e la
modifica di un workspace.

## Esempi { #examples }

### Guardare un workspace { #look-at-a-workspace }

```bash
pynteracta admin-manage workspace 88
```

```text
            Workspace 88
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Key                 ┃ Value      ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ id                  │ 88         │
│ name                │ Operations │
│ admin_users_count   │ 3          │
│ member_users_count  │ 25         │
│ admin_groups_count  │ 1          │
│ member_groups_count │ 4          │
└─────────────────────┴────────────┘
```

### Aggiungere una persona a un workspace { #add-a-person-to-a-workspace }

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1107
```

```text
        Workspace 88 updated
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Key                 ┃ Value      ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ id                  │ 88         │
│ name                │ Operations │
│ admin_users_count   │ 3          │
│ member_users_count  │ 26         │
│ admin_groups_count  │ 1          │
│ member_groups_count │ 4          │
│ occ_token           │ 17         │
└─────────────────────┴────────────┘
```

### Salvare lo stato prima di una modifica { #save-the-state-before-a-change }

Tieni una copia del modulo intero, per confrontarlo o per ripristinare un valore in seguito:

```bash
pynteracta admin-manage workspace 88 --full --export workspace-88.json
```

```text
Wrote 1 record to workspace-88.json (json)
```

## Come funzionano i comandi di amministrazione { #how-the-admin-commands-work }

Comandi di **lettura dei form**, solo per amministratori: ognuno legge lo stato modificabile di
un'entità (gli endpoint `GET admin/manage/.../edit`) insieme a un `occToken` per le operazioni di
scrittura. Le credenziali degli utenti si scrivono con `users edit-credentials`, cataloghi e voci
con i comandi di scrittura di `catalogs`, il workspace con `admin-manage edit-workspace`.

L'`occToken` **non** compare nella tabella predefinita dei comandi di lettura; si raggiunge con
`--full` o `--fields occToken`, in tutti i formati di output. Questi comandi non hanno l'opzione
`--web-url` (sono form dell'area admin, non pagine per gli utenti).

## `admin-manage workspace WORKSPACE_ID` { #admin-manage-workspace-workspace_id }

```bash
pynteracta admin-manage workspace 88
pynteracta admin-manage workspace 88 --output json --full
pynteracta admin-manage workspace 88 --fields id,name
```

Tabella predefinita: `id`, `name`, `admin_users_count`, `member_users_count`,
`admin_groups_count`, `member_groups_count`. Il blocco modificabile `contentData` (nome,
descrizione, membri) si vede con `--full`.

## `admin-manage catalog CATALOG_ID` { #admin-manage-catalog-catalog_id }

```bash
pynteracta admin-manage catalog 5
pynteracta admin-manage catalog 5 --output json
```

Tabella predefinita: `id`, `name` (mappa per lingua), `deleted`, `community_associations_count`.

## `admin-manage catalog-entry CATALOG_ID ENTRY_ID` { #admin-manage-catalog-entry-catalog_id-entry_id }

```bash
pynteracta admin-manage catalog-entry 5 100
pynteracta admin-manage catalog-entry 5 100 --output json --full
```

Tabella predefinita: `id`, `label` (mappa per lingua), `external_id`, `deleted`, `parents_count`.

## `admin-manage user-credentials USER_ID` { #admin-manage-user-credentials-user_id }

```bash
pynteracta admin-manage user-credentials 1042
pynteracta admin-manage user-credentials 1042 --output json
```

Tabella predefinita: `has_google_credentials`, `has_microsoft_credentials`,
`has_custom_credentials`, `custom_username`, `custom_active`. La configurazione completa per
provider si vede con `--full`; `occ_token` è il token per `users edit-credentials --occ-token`.

## `admin-manage edit-workspace WORKSPACE_ID` { #admin-manage-edit-workspace-workspace_id }

Modifica un workspace: nome, descrizione, membri, ruoli, immagine di copertina e logo.

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1042 --remove-group 7
pynteracta admin-manage edit-workspace 88 --name "Operations" --description it="Spazio operazioni"
pynteracta admin-manage edit-workspace 88 --add-user-role 1042=4 --remove-role-association 9
pynteracta admin-manage edit-workspace 88 --cover cover.png --logo logo.png
```

Il comando è una **patch**: Interacta vuole il nome a ogni modifica (altrimenti
`400 REQUIRED_FIELD`), quindi il comando legge prima il form di modifica e rimanda nome,
traduzioni e descrizione così come sono stati letti, aggiornati da `--name`,
`--description LANG=TEXT` (ripetibile) e `--json` (mappe unite una lingua alla volta), insieme ai
membri e ai ruoli che aggiungi o rimuovi. `--add-user-role USER_ID=ROLE_ID` e
`--add-group-role GROUP_ID=ROLE_ID` sono ripetibili; una coppia malformata termina con codice
**2**. Le traduzioni del nome passano da `--json`. Senza alcuna opzione e senza `--json` il
comando termina con codice **2** e non invia niente.

`--cover PATH` e `--logo PATH` caricano prima i file (in quest'ordine, con il meccanismo di
`attachments upload`) e si fermano al primo caricamento fallito con codice di uscita **11**,
prima dell'invio della modifica. Il concurrency token è quello appena letto, oppure
`--occ-token`. Dopo la modifica il form viene letto di nuovo e mostrato, perché la risposta della
modifica non ha i conteggi dei membri (se quella lettura fallisce, la modifica resta fatta: un
avviso, la risposta della modifica e codice di uscita 0).

Tabella: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`, `occ_token`. `409` → codice di uscita **9** con `Workspace 88 changed
since it was read: fetch it again and retry`; non si riprova niente.
