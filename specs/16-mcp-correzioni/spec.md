# 16 – Correzioni del server MCP del 2026-12-05

Stato: approvata
Branch: `m40_mcp_correzioni`
Requisiti del PRD: RF-027b, RF-027d, RF-031d, RF-021, RF-021e
Dipende da: 11, 15; [ADR 0007](../adr/0007-titoli-markdown-delle-scritture-mcp-in-grassetto.md)

## Scopo

Fa entrare nel metodo le quattro correzioni del server MCP del 2026-12-05, nate fuori da una spec
sui branch `bugfix_nome_persona`, `bugfix_delta_mcp`, `bugfix_errori_validazione_campi` e
`bugfix_revisione_delta`. Ogni comportamento corretto ha criteri, test con marker e una prova che
il test fallisce sul codice di prima. Il PRD cita la spec al posto dei branch. Non si aggiunge
comportamento nuovo.

## Comportamento attuale

Sul branch principale, dopo le correzioni già unite (`bugfix_nome_persona`, `bugfix_delta_mcp`):

- **Persone.** Il nome di una persona è nome e cognome; la caption, che in Interacta è la riga
  sotto il nome (spesso l'ufficio), vale solo se mancano entrambi. Prima della correzione
  `get_current_identity` mostrava la caption ("Servizio Informativo Associato") al posto del nome.
  La regola vale negli strumenti MCP, nella colonna `creator` dei commenti della CLI e negli
  invitati dei post evento. I test esistenti coprono solo gli strumenti MCP.
- **Titoli Markdown.** Diventano righe in grassetto (ADR 0007). Una riga vuota subito dopo un
  titolo non crea una riga vuota nel delta. In lettura un `header` 1 o 2 torna come `#` o `##`;
  dal terzo livello in su è formattazione persa.
- **Post collegati.** In `get_post` un post collegato in un campo custom torna come `id`, `title`
  e `custom_id`. È riconosciuto solo se ha `title` e `communityId`; senza `communityId` torna con
  tutti i suoi campi, compresi i metadati del workflow.
- **Errori di validazione.** Un `400` di Interacta con `validationErrors` arriva al modello come
  "Validation failed", senza il campo da correggere.

Sul branch `bugfix_errori_validazione_campi` (commit `cf30df0`, non unito) il messaggio riporta
codice e campo. Su questo branch, non committate, ci sono le correzioni della revisione del codice
di `bugfix_delta_mcp`. Leggono `header` fino al sesto livello. Tengono un titolo dentro un elenco o
una citazione. Conservano la riga vuota prima del codice indentato. Segnalano come formattazione
persa il rientro tolto. Riconoscono i post collegati senza `customId` né `communityId`, con stato
ed eliminazione.

## Comportamento

**Persone.** Chi legge una persona, via MCP o nella CLI, vede nome e cognome. Se mancano tutti e
due vede la caption; se manca anche quella, nessun nome. Vale per l'identità corrente, gli autori e
gli assegnatari restituiti dagli strumenti MCP, la colonna `creator` dei commenti della CLI e gli
invitati utente dei post evento. Gli invitati gruppo mostrano il nome del gruppo, come oggi.

**Markdown → delta.** Un titolo `#` … `######` diventa una riga a sé con tutto il testo in
grassetto e nessun attributo di riga. La formattazione in linea del titolo resta, con il grassetto
in più. Un titolo dentro una voce di elenco o una citazione resta una riga della voce o della
citazione. Una riga vuota subito dopo un titolo non aggiunge una riga vuota, tranne quando il
blocco successivo è codice indentato, che ne ha bisogno per restare codice. Le righe vuote tra due
paragrafi restano. Vale per descrizioni, commenti, campi custom e di screen `DELTA_AREA`, su stdio
e in rete.

**Delta → Markdown.** Un `header` dal primo al sesto livello torna come `#` … `######`, senza
`formatting_lost`. Un `header` non valido (non intero, o oltre il sesto) torna come testo con
`formatting_lost: true`. Una riga a cui la lettura toglie il rientro iniziale dà
`formatting_lost: true`. Un titolo scritto via MCP rileggendo torna come `**titolo**`, e
riscritto resta uguale.

**Post collegati.** In `get_post` un post collegato in un campo custom torna con:

- `id` e `title`;
- `custom_id`, se Interacta lo dà;
- `state` con `id` e `name`, se ha uno stato del workflow;
- `deleted: true`, se è eliminato.

Nessun altro metadato del workflow, nessun link. Un valore è un post collegato se ha `title` e
almeno uno tra `communityId`, `customId` e `currentWorkflowState`.

**Errori di validazione.** Un rifiuto `400` di Interacta con `validationErrors` arriva al modello
con il messaggio della libreria seguito dalle voci, separate da `; `. Ogni voce è
`<CODICE> on field <campo>`: `<campo>` è `customFieldId`, l'id che il modello usa in
`custom_fields` e `screen_fields`, oppure `field` se `customFieldId` manca. Una voce senza codice
usa `REJECTED`. Una voce senza campo riporta il solo codice. Entrano le prime cinque voci; se ce ne
sono di più, il messaggio finisce con `; and <N> more`. Si accetta il body con l'involucro
(`{"validationErrors": {"list": [...]}}`) e la lista senza. Il resto dell'errore (categoria,
suggerimento, stato, `request_id`) non cambia.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 16-C01 | Quando una persona ha nome, cognome e una caption diversa, gli strumenti MCP che la restituiscono (`get_current_identity`, autori e assegnatari) producono `name` = "Nome Cognome", non la caption. | RF-027b |
| 16-C02 | Quando una persona ha solo la caption, lo strumento MCP produce `name` = la caption; quando non ha nome, cognome né caption, produce `name: null`. | RF-027b |
| 16-C03 | Quando l'autore di un commento ha nome, cognome e una caption diversa, la tabella dei commenti della CLI mostra nella colonna `creator` nome e cognome. | RF-021 |
| 16-C04 | Quando un invitato utente di un post evento ha nome, cognome e caption, il suo nome è "Nome Cognome"; con la sola caption è la caption. | RF-021e |
| 16-C05 | Quando il Markdown contiene un titolo di livello da 1 a 6, il delta prodotto ha una riga a sé con ogni tratto in grassetto, nessun attributo `header` e la formattazione in linea del titolo conservata. | RF-031d |
| 16-C06 | Quando un titolo scritto in Markdown viene convertito in delta e riletto, il Markdown è `**titolo**` senza `formatting_lost`; convertito di nuovo, dà lo stesso delta. | RF-031d |
| 16-C07 | Quando un delta ha `header` da 1 a 6, la lettura dà `#` … `######` senza `formatting_lost`; con `header` 7 o non intero dà il testo della riga con `formatting_lost: true`. | RF-031d |
| 16-C08 | Quando una riga vuota segue un titolo, il delta non ha una riga vuota in più. Quando il blocco successivo è codice indentato, la riga vuota resta. Due paragrafi separati da una riga vuota restano separati da una riga vuota. | RF-031d |
| 16-C09 | Quando un titolo sta in una voce di elenco o in una citazione, il delta ha una riga in grassetto con l'attributo di riga della voce o della citazione. | RF-031d |
| 16-C10 | Quando la lettura toglie il rientro iniziale di una riga del delta, il risultato ha `formatting_lost: true`. | RF-031d |
| 16-C11 | Quando un campo custom di un post contiene un post collegato, `get_post` lo restituisce con `id` e `title`, con `custom_id` se c'è, `state` `{id, name}` se c'è uno stato e `deleted: true` se è eliminato, senza altri campi. Lo stesso vale per un post collegato senza `customId` né `communityId`. | RF-027b |
| 16-C12 | Quando Interacta rifiuta una scrittura con `400` e `validationErrors`, l'errore al modello contiene `<CODICE> on field <customFieldId>`, oppure `<CODICE> on field <field>` senza `customFieldId`, per le prime cinque voci, seguite da `; and <N> more` se sono di più. Vale anche per `create_post`. | RF-027d |
| 16-C13 | Quando le voci di `validationErrors` contengono valori, `defaultMessage`, `args` o parti senza forma di identificatore, queste non compaiono nell'errore. Quando il body non ha voci utili, o l'errore non è di validazione, il messaggio è quello di prima della correzione. | RF-027d |

## Casi limite

- Persona senza nome, cognome né caption → `name: null` (16-C02).
- Invitato gruppo di un post evento → nome del gruppo, invariato (16-C04).
- Titolo con link o corsivo → link e corsivo restano, con il grassetto in più (16-C05).
- Titolo seguito da codice indentato → la riga vuota resta (16-C08).
- Due titoli consecutivi separati da una riga vuota → nessuna riga vuota tra le due righe in grassetto (16-C08).
- `header` 7, `header` stringa → formattazione persa (16-C07).
- Post collegato con solo `id`, `title` e `currentWorkflowState` → riconosciuto, con `state` (16-C11).
- Oggetto con `title` ma senza i campi propri di un post → ridotto come oggi, senza link (16-C11).
- Body di validazione come lista senza involucro → stesse voci (16-C12).
- Voce con `customFieldId` booleano o `field` con spazi o caratteri non ammessi → la parte è scartata (16-C13).
- Più di cinque voci → cinque più `; and <N> more` (16-C12).

## Dati personali e segreti

Nulla di nuovo. Il nome delle persone era già restituito; cambia solo quale dato è il nome. Gli
errori di validazione portano solo codici e id o nomi tecnici dei campi, mai valori, messaggi o
argomenti di Interacta: nessun contenuto dei post né dato personale. I post collegati restituiscono
meno campi di prima. Nessun log, audit o segreto toccato.

## Requisiti nuovi

Nessuno. Il task di chiusura precisa nel PRD:

- RF-027b: il nome di una persona è nome e cognome, con la caption come ripiego; la forma del post
  collegato in un campo custom (16-C01, 16-C02, 16-C11);
- RF-021 e RF-021e: la stessa regola del nome per l'autore dei commenti nella CLI e per gli invitati
  dei post evento (16-C03, 16-C04);
- RF-027d e RF-031d: le precisazioni già scritte, attribuite alla spec 16 al posto dei branch
  `bugfix_errori_validazione_campi` e `bugfix_revisione_delta`.

Nella storia del PRD una sola riga per la spec 16 sostituisce le due righe dei branch; la riga di
ADR 0007 resta.

## Fuori ambito

- I bugfix senza spec precedenti (`bugfix_cli_edit_bozza`, `bugfix_double_log`,
  `bugfix_login_profilo_nuovo`): sono rilasciati e toccano CLI e log, non il server MCP.
- Migrare i post già scritti con l'attributo `header`: restano finché qualcuno non li modifica
  (ADR 0007).
- Cambiare la regola del metodo sui bugfix senza spec: resta com'è.
- Strumenti, opzioni o campi nuovi.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Una spec cumulativa per le quattro correzioni | Una spec per correzione (16–19) | Stessa area (server MCP), stessa giornata, nessun rilascio in mezzo: quattro cicli completi costerebbero più delle correzioni. |
| Il PRD e la nota di ADR 0007 citano la spec 16 | Lasciare i nomi dei branch | La spec è il riferimento tracciabile del metodo; i branch spariscono dopo il merge. |
| La prova del "test prima del codice" si fa in verifica: i test dei criteri girano sul codice precedente a ogni correzione (`54d0faa` per i nomi, `0f6a2bc` per titoli e post collegati, `9aaed7f` per errori di validazione e revisione) e l'esito va in `verifica.md` | Dichiarare nelle Decisioni che i test sono stati scritti prima, sui branch | Una prova eseguita vale più di una dichiarazione, e costa una sola esecuzione per correzione. |
| CLI e post evento entrano con criteri e test propri (16-C03, 16-C04) | Limitare la spec agli strumenti MCP | La correzione li ha cambiati senza test: è codice toccato senza copertura del comportamento. |
| `bugfix_errori_validazione_campi` entra con un merge `--no-ff` | Cherry-pick di `cf30df0` | Conserva il commit `fix:` e la sua storia; il branch si elimina dopo. |
| RF-027b, RF-021 e RF-021e precisati, nessun requisito nuovo | Lasciare le regole solo nella spec | Il PRD prometteva "nome" senza dire quale dato; la correzione lo rende esplicito. |
| Riga ⏳ 0.19.1 in `ROADMAP.md`, milestone M40 | Riga senza versione | Le correzioni sono commit `fix:`: semantic-release taglia una patch. |

## Verifica manuale

Nessuna per i criteri: sono tutti dimostrati da test automatici. In più, come prova del "test prima
del codice", `verifica` esegue i test dei criteri sul codice precedente a ogni correzione
(Decisioni) e ne registra l'esito.

## Domande aperte

Nessuna.
