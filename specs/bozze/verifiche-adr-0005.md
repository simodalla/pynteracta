# Verifiche per l'ADR 0005 – ricerca di utenti e gruppi via MCP

Prove fatte il 2026-12-01 durante l'intervista della spec sulla ricerca di utenti e gruppi
(RF-030, ADR 0003, decisione 6), prima di scriverla. Hanno portato a
[ADR 0005](../adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md) e la spec non è stata
scritta.

Tenant di produzione dell'ente, chiamate di sola lettura dalla libreria (`users.list`,
`groups.list_groups`, `groups.list_members`), pagina di 10. Due identità Google personali:

- **admin**: profilo `default`, utente Interacta 3872, con diritti di amministrazione;
- **ordinario**: profilo `ordinario`, utente Interacta 4477, senza ruoli admin
  (`admin/manage/groups/{id}/edit` risponde `403`), membro di 7 community.

Sono riportati solo esiti e conteggi: nessun nome né email. Una prima esecuzione con il
profilo `ordinario` collegato per errore all'account admin (stesso id utente 3872) è stata
scartata; gli esiti qui sotto vengono dal login rifatto con l'account ordinario.

## Esiti

| Verifica | Admin | Ordinario | Data |
|---|---|---|---|
| `POST admin/data/users` senza filtro | `200`, pagina piena con cursore; i primi 10 sono tutti utenti cancellati | `200`, **zero elementi** | 2026-12-01 |
| `admin/data/users` con `fullTextFilter` sul proprio cognome, nome, email | `200`, trova sé stesso | `200`, **zero elementi**, anche cercando sé stesso | 2026-12-01 |
| `admin/data/users` con `statusFilter` (`[0]`, `[1]`, `[2]`, `[3]`) | `[0]` dà solo utenti attivi; `[1]`, `[2]`, `[3]` danno solo cancellati | `200`, zero elementi | 2026-12-01 |
| `admin/data/users` con `communityIds` delle community visibili | non provato | `400` | 2026-12-01 |
| `POST admin/data/groups` senza filtro e con `fullTextFilter` | `200`, gruppi trovati (id, nome, descrizione, `visible`, `deleted`, `membersCount`, …) | `200`, **zero elementi** | 2026-12-01 |
| `POST admin/data/groups/{id}/members` su cinque gruppi esistenti | `200` (10, 2, 4, 1, 2 membri nella pagina) | `200`, **gli stessi membri**, con nome ed email | 2026-12-01 |
| `admin/data/groups/{id}/members` su un id inesistente | non provato | `404` | 2026-12-01 |

## Semantica di `fullTextFilter` sugli utenti (identità admin)

- Senza distinzione di maiuscole.
- Più parole: tutte devono comparire, in qualunque ordine ("nome cognome" e "cognome nome"
  danno lo stesso risultato).
- Inizio di parola, non sottostringa: le prime tre lettere del cognome trovano, tre lettere
  interne o finali no.
- Email: la parte locale e l'email intera trovano; il solo dominio trova tutti gli utenti
  dell'ente.
- Stringa vuota o di soli spazi: nessun filtro, l'intera anagrafica a pagine.

## Conclusioni

- Per un utente senza ruoli admin la ricerca di persone e di gruppi di Interacta risponde
  `200` e non trova nessuno: non è un `403`, quindi un client non distingue "nessun risultato"
  da "nessun permesso". La prova dell'ADR 0002 ("`admin/data/users` risponde `200` a un
  account ordinario", 2026-11-21) era corretta sullo stato HTTP ma non guardava il contenuto.
- I membri di un gruppo sono leggibili da chiunque conosca l'id del gruppo; provando gli id
  in sequenza si ricostruisce buona parte dell'anagrafica.
- Lo swagger `external_v2` pinnato non ha altri endpoint che cerchino persone: solo
  `admin/data/users` e i dati dell'utente corrente.
