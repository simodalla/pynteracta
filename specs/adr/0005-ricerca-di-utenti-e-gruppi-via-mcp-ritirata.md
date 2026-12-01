# 0005 – Ricerca di utenti e gruppi via MCP ritirata

Data: 2026-12-01
Stato: accettato

## Contesto

[ADR 0003](0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md), decisione 6, ha deciso
che il server MCP cerca utenti e gruppi (RF-030): strumenti con una query minima, pagina
piccola e pochi campi, su stdio e in rete, senza elenchi completi. I gruppi e i loro membri
dovevano entrare solo se la prova con un utente ordinario fosse andata bene. Lo scopo era
risolvere una persona per nome: "crea un task su questo post e assegnalo a Mario Rossi".

La premessa veniva da una prova del 2026-11-21 (`../bozze/verifiche-adr-0002.md`):
`admin/data/users` risponde `200` anche a un account senza ruoli admin.

Le prove del 2026-12-01, fatte durante l'intervista della spec che doveva realizzare RF-030
(`../bozze/verifiche-adr-0005.md`), dicono un'altra cosa:

- per un utente ordinario `admin/data/users` e `admin/data/groups` rispondono `200` con zero
  elementi, anche quando l'utente cerca sé stesso; solo un'identità con diritti admin trova
  persone e gruppi. Un client non distingue "nessun risultato" da "nessun permesso";
- `admin/data/groups/{id}/members` risponde anche all'utente ordinario, con nomi ed email dei
  membri, a chiunque conosca o provi l'id del gruppo;
- lo swagger `external_v2` pinnato non ha altri endpoint che cerchino persone.

I colleghi che usano il server di rete sono utenti ordinari: per loro uno strumento di
ricerca non troverebbe mai nessuno. La ricerca dei gruppi non supera la condizione
dell'ADR 0003. I membri di un gruppo la supererebbero, ma il maintainer li esclude: scorrendo
gli id dei gruppi si ricostruisce buona parte dell'anagrafica, cioè proprio l'elenco completo
che l'ADR 0003 vieta.

Il caso guida, però, si risolve per lo più senza ricerca. La persona a cui assegnare un task
su un post compare di solito già nel post: autore, commenti, storia, assegnatari o
osservatori dei task. Gli strumenti di lettura esistenti (RF-027b) restituiscono queste
persone con id, nome ed email, anche a un utente ordinario.

## Decisione

1. **RF-030 è ritirato.** Il server MCP non espone strumenti di ricerca o di elenco di utenti
   e gruppi, né i membri di un gruppo, né su stdio né in rete. Nessun endpoint `admin/*` entra
   nel server MCP. Sostituisce la decisione 6 dell'ADR 0003.
2. **Le persone si risolvono da ciò che il modello già legge.** L'id di un assegnatario si
   prende dalle persone che gli strumenti di lettura restituiscono (autore del post, autori
   dei commenti, persone della storia, assegnatari e osservatori dei task); se la persona non
   compare, il modello chiede l'id a chi lo usa. Le descrizioni di `create_task` ed
   `edit_task` lo dicono; la modifica la fa la spec delle scritture a gruppi (RF-031), che
   tocca comunque le descrizioni degli strumenti di scrittura.
3. **La ricerca si riapre solo con un nuovo ADR**, e solo se cambia l'API: Interacta espone
   una ricerca di persone che risponde agli utenti ordinari, oppure cambia il comportamento
   di `admin/data/users`. Restano fuori, come oggi, gli elenchi completi di utenti e gruppi.

## Alternative considerate

- **`search_users` solo per le identità con diritti admin**, sempre registrato e con il
  limite dichiarato: scartata dal maintainer il 2026-12-01. Servirebbe solo a chi amministra
  il tenant; per i colleghi in rete risponderebbe sempre vuoto, senza che il modello possa
  capire perché.
- **`list_group_members` per id**, l'unico che risponde all'utente ordinario: scartata dal
  maintainer il 2026-12-01. Provando gli id dei gruppi si ricostruisce l'anagrafica.
- **`search_groups`**: scartata. Per l'utente ordinario è vuota, e l'ADR 0003 la condiziona a
  una prova positiva.
- **Ritirare RF-030 senza altro**: scartata. Il modello non saprebbe dove cercare l'id
  dell'assegnatario, che spesso ha già davanti.
- **Sospendere RF-030 in attesa di un endpoint di Interacta**: scartata. Lascerebbe nel PRD
  un requisito deciso che nessuna spec può realizzare; la condizione di riapertura della
  decisione 3 copre lo stesso caso.
- **Costruire un indice dei nomi scorrendo post e commenti**: scartata. Richiede l'iterazione
  automatica su molte pagine, che RF-027b esclude, e tratterebbe dati personali oltre quelli
  della richiesta.

## Conseguenze

- `specs/prd.md`: §1 non dice più la ricerca di utenti e gruppi da realizzare; RF-030 è
  ritirato con il rimando a questo ADR; la nota prima di RF-028 e §6 non la annunciano più;
  §7 aggiunge la ricerca di utenti e gruppi e i membri dei gruppi tra le cose che via MCP
  richiedono un nuovo ADR; riga nella storia del documento.
- `CLAUDE.md`: l'introduzione non cita più la ricerca tra le cose da realizzare; la regola
  sulle scritture a gruppi aggiunge ricerca di utenti e gruppi e membri dei gruppi a ciò che
  non va via MCP senza un nuovo ADR.
- ADR 0003 resta accettato; una nota ne rimanda la decisione 6 a questo ADR.
- `specs/bozze/prompt-spec-mcp-rete.md`: il blocco della ricerca resta come storia, segnato
  come ritirato; la spec delle scritture a gruppi prende il numero 15 e il milestone M39, non
  dipende più dalla ricerca e aggiunge le descrizioni della decisione 2.
- Codice, `docs/` e `README.md`: nessuna modifica con questo ADR. Il server di oggi non ha
  strumenti di ricerca, e guida, home e README non li annunciano.
- `ROADMAP.md`: nessuna riga, perché la spec non è stata aperta.
- Diventa più facile: nessun dato dell'anagrafica arriva al fornitore del modello oltre alle
  persone che compaiono nei contenuti letti; nessun endpoint `admin/*` nel server. Diventa
  più difficile: assegnare un task a una persona che non compare nel post richiede che sia
  chi usa il modello a dare l'id.
