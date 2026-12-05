# 0007 – Titoli Markdown delle scritture MCP in grassetto

Data: 2026-12-05
Stato: accettato

## Contesto

La [spec 15](../15-mcp-scritture-gruppi/spec.md) (RF-031d) converte il Markdown delle
scritture MCP (descrizioni dei post, commenti, campi custom e di screen `DELTA_AREA`) nel
delta di Interacta. Nel sottoinsieme ci sono i titoli di primo e secondo livello: `#` e `##`
diventano l'attributo di riga `header` 1 e 2 (criterio 15-C36). Le prove della spec
(`../bozze/verifiche-spec-15.md`, §3) hanno verificato che Interacta conserva l'attributo e
che la visualizzazione del post nel web lo mostra come titolo. Non hanno provato l'editor.

Le prove del 2026-12-05 sul tenant, con l'identità personale del maintainer:

- il post 24333, creato via MCP alle 11:58 con tre titoli `##`, è stato modificato
  dall'interfaccia web alle 11:59 e alle 12:01; ora il delta non ha più nessun attributo
  `header` e i tre titoli sono righe di testo normale;
- il post 24334, creato via MCP alle 12:03 con lo stesso testo, mostra i titoli nella
  visualizzazione; aperto in "Modifica" (senza salvare), l'editor li mostra già come testo
  normale, e la sua barra non ha un comando per i titoli: emoji, grassetto, corsivo,
  sottolineato, elenchi numerati e puntati, rientri, link, menzioni, hashtag, immagini,
  tabella;
- i post scritti dal web (24331, 24332, 24335) non hanno attributi `header`.

Un titolo scritto via MCP regge quindi finché nessuno tocca il post dal web: alla prima
modifica di una persona sparisce, senza avviso, anche se la persona ha cambiato altro. È il
caso normale dei post di lavoro, che il modello crea e le persone poi aggiornano.

## Decisione

1. **In scrittura i titoli diventano righe in grassetto.** Un titolo Markdown di qualunque
   livello (`#` … `######`) diventa una riga a sé con il suo testo in grassetto: attributo
   `bold` su ogni tratto, nessun attributo di riga. La formattazione in linea del titolo
   (corsivo, link, codice in linea) resta, con il grassetto in più. Vale per descrizioni,
   commenti, campi custom e di screen `DELTA_AREA`, su stdio e in rete. Prima i titoli dal
   terzo livello in giù restavano testo letterale (`### titolo`); ora anche loro sono righe
   in grassetto, perché un modello che scrive `###` vuole un titolo e il grassetto è la resa
   più vicina che l'editor conserva.
2. **In lettura l'attributo `header` resta riconosciuto.** Un delta con `header` 1 o 2 (post
   scritti prima di questo ADR, o da altri client) torna in Markdown come `#` o `##`, senza
   `formatting_lost`: riscritto diventa una riga in grassetto, la stessa resa che l'editor web
   conserverebbe. Un `header` dal terzo livello resta testo con `formatting_lost: true`, come
   oggi.
3. **Andata e ritorno.** Un titolo scritto via MCP rileggendo torna come riga in grassetto
   (`**titolo**`), non come titolo: l'andata e ritorno esatta di 15-C37 vale per il resto
   del sottoinsieme.
4. **Realizzazione.** La modifica tocca la sola conversione (`mcp_server/delta.py`), la frase
   sul Markdown nelle descrizioni degli strumenti e la guida `docs/guides/mcp-server.md`: la
   realizza il branch `bugfix_delta_mcp`, insieme alle correzioni delle righe vuote dopo un
   elenco e dei campi custom che riferiscono post, senza una spec nuova.

## Alternative considerate

- **Lasciare i titoli come attributo `header`**: scartata. La visualizzazione li mostra, ma
  la prima modifica dal web li cancella senza avviso; la persona non sa che il testo che sta
  salvando è diverso da quello che vede in lettura.
- **Togliere i titoli dal sottoinsieme e lasciarli come testo letterale (`## titolo`)**:
  scartata. I cancelletti restano visibili nel post, e il modello, che scrive titoli con
  naturalezza, produrrebbe testo sporco.
- **Riga in grassetto solo per `#` e `##`, dal terzo livello in giù testo letterale come
  oggi**: scartata. Due rese diverse per la stessa cosa, e i `###` restano visibili.
- **Riga in grassetto e sottolineata, per distinguere il titolo da un paragrafo in
  grassetto**: scartata. Il sottolineato non è nel sottoinsieme in lettura (dà
  `formatting_lost`), e nell'interfaccia sembra un link.

## Conseguenze

- `specs/prd.md`: RF-031d dice che i titoli si scrivono come righe in grassetto e che
  `header` è riconosciuto in lettura; riga nella storia del documento.
- `specs/15-mcp-scritture-gruppi/spec.md`, chiusa: una nota sotto la tabella "Testo in
  Markdown" rimanda a questo ADR, che precisa 15-C36 (titoli in grassetto) e 15-C37 (i
  titoli non tornano come titoli). I criteri non si riscrivono: i test che li citano
  cambiano con il branch che realizza la decisione.
- `CLAUDE.md`: nessuna modifica.
- Codice: `markdown_to_delta` scrive i titoli come righe in grassetto; `delta_to_markdown`
  non cambia per `header` 1 e 2. La frase `MARKDOWN` delle descrizioni degli strumenti e la
  guida dicono che i titoli diventano righe in grassetto.
- Post già scritti: nessuna migrazione. I titoli `header` restano finché qualcuno non
  modifica il post dal web o via MCP.
- Diventa più facile: il testo scritto dal modello sopravvive alle modifiche delle persone
  nel web. Diventa più difficile: rileggendo, il modello non distingue un titolo scritto via
  MCP da un paragrafo tutto in grassetto.

## Nota

2026-12-05, dalla revisione del codice del branch `bugfix_delta_mcp`, ricondotta con la
realizzazione di questo ADR nella [spec 16](../16-mcp-correzioni/spec.md): la decisione 2 è
precisata. In lettura un `header` dal primo al
sesto livello torna come `#` … `######` senza `formatting_lost`, perché riscritto diventa la
stessa riga in grassetto dei titoli di primo e secondo livello; solo un `header` non valido
(non intero, fuori dall'intervallo da 1 a 6, o booleano) resta formattazione persa. Un titolo dentro una voce di elenco
o una citazione diventa una riga in grassetto che resta nella voce o nella citazione.
