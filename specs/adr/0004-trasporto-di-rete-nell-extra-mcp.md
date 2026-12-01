# 0004 – Trasporto di rete del server MCP nell'extra `mcp`

Data: 2026-11-29
Stato: accettato

## Contesto

[ADR 0003](0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md), decisione 1, vuole il
trasporto di rete del server MCP in un extra opzionale distinto, "così chi usa stdio non
installa il server web". Il PRD lo riporta in RF-028 ("il trasporto di rete è un extra
opzionale distinto").

Durante l'intervista della spec 14 (2026-11-29) è emerso che, con fastmcp 4.2.x, la premessa
non regge:

- l'extra `pynteracta[mcp]` porta `fastmcp>=4.2.4,<4.3`, che dipende da
  `fastmcp-slim[client,server]`; l'extra `server` di `fastmcp-slim` porta già `uvicorn`,
  `starlette`, `python-multipart` e `py-key-value-aio[filetree,memory]`, cioè tutto ciò che il
  trasporto HTTP e il proxy OAuth usano;
- `cryptography`, che serve all'archivio cifrato del proxy OAuth, è già una dipendenza di base
  della libreria (con `PyJWT`);
- il ponte (RF-029) usa il client di fastmcp e `keyring`, entrambi già nell'extra `mcp`.

Chi installa `pynteracta[mcp]` per il server stdio ha quindi già il server web. Un extra
separato non aggiungerebbe alcun pacchetto.

## Decisione

1. Il trasporto di rete del server MCP (RF-028) e il ponte (RF-029) stanno nell'extra
   `pynteracta[mcp]`, insieme al server su stdio. Non c'è un extra distinto.
2. Stdio resta il trasporto predefinito di `pynteracta mcp serve`. La rete si sceglie in modo
   esplicito all'avvio.
3. Senza l'extra `mcp`, server di rete e ponte falliscono come il server stdio: codice di
   uscita `2` e un messaggio che nomina `pynteracta[mcp]`.
4. Il resto della decisione 1 di ADR 0003 resta valido: stesso pacchetto, stessi strumenti,
   server nella rete interna dietro TLS, non esposto a internet.

## Alternative considerate

- **Extra alias `mcp-http` con le stesse dipendenze di `mcp`**: scartata. Rispetta la lettera
  di ADR 0003, ma il controllo "senza l'extra esce con `2`" coinciderebbe con quello di `mcp`,
  e due nomi per le stesse dipendenze confondono chi installa.
- **Ridurre l'extra `mcp` a una parte di fastmcp senza server web**: scartata. Il server stdio
  usa la parte `server` di `fastmcp-slim`, che porta `uvicorn` e `starlette`; con fastmcp 4.2.x
  non c'è una combinazione che li escluda.
- **Annotare la deviazione solo nella spec 14**: scartata. Contraddice una decisione di un ADR,
  e il metodo chiede un ADR per questo.

## Conseguenze

- `specs/prd.md`: RF-028 dice che il trasporto di rete sta nell'extra `mcp`; RF-026g ricorda
  che l'extra `mcp` porta anche trasporto di rete e ponte (da realizzare con la spec 14); riga
  nella storia del documento.
- ADR 0003 resta accettato; una nota ne rimanda la decisione 1, per la parte sull'extra, a
  questo ADR.
- `CLAUDE.md`: nessuna modifica con questo ADR. La riga dello "Stack" sull'extra `mcp` la
  aggiorna la spec 14, quando il server di rete esiste.
- Codice: nessuna modifica con questo ADR. La spec 14 non aggiunge extra in `pyproject.toml`.
- Se una versione futura di fastmcp separa il server web dal resto, la questione si riapre con
  un nuovo ADR.
- Diventa più facile: un solo extra da installare e da documentare per tutto ciò che è MCP.
  Diventa più difficile: niente, rispetto a oggi; chi usa solo stdio installa il server web,
  come già succede.
