# Task 25 – Schemi ammessi nei link Markdown

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

## Elenco

### [ ] T01 – Schemi ammessi in scrittura

- Criteri: 25-C01, 25-C02, 25-C03, 25-C04, 25-C05
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_delta.py`, delta prodotto dai link ammessi, non ammessi e senza schema
- Passi:
  1. Scrivere i test e vederli fallire.
  2. Aggiungere il controllo dello schema e `https://` davanti a `www.`.
  3. Scrivere il testo letterale per i link non ammessi.

### [ ] T02 – Lettura dei link non ammessi

- Criteri: 25-C06, 25-C07
- Dipende da: T01
- Test: `tests/unit/test_mcp_delta.py`, lettura e riscrittura, anche con enfasi non rappresentabile
- Passi:
  1. Scrivere i test; quelli di 25-C06 si eseguono anche sul codice precedente a T01.
  2. Segnare `formatting_lost` e adeguare il confronto della rilettura.

### [ ] T03 – Strumenti e descrizioni

- Criteri: 25-C08, 25-C09
- Dipende da: T01
- Test: `tests/unit/test_mcp_server_posts.py`, corpo delle richieste e descrizioni; 25-C08 si esegue
  anche sul codice precedente a T01
- Passi:
  1. Scrivere i test.
  2. Aggiornare la frase `MARKDOWN` e gli snapshot.

### [ ] T04 – Guide del server MCP

- Criteri: nessuno (documentazione di 25-C01…C07)
- Dipende da: T01, T02
- Test: `uv run python scripts/docs_site.py build`
- Passi:
  1. Aggiornare "Markdown and lost formatting" in inglese e in italiano.

### [ ] T05 – Prova sul tenant (manuale)

- Criteri: nessuno (verifica manuale della spec)
- Dipende da: T01, T02
- Chi: maintainer, o la sessione con la sua conferma prima di ogni scrittura
- Cosa fare: i due punti di "Verifica manuale" della spec, poi eliminare i post di prova
- Esito:

### [ ] T06 – Chiusura

- Criteri: tutti (documentazione)
- Dipende da: T01, T02, T03, T04, T05
- Test: rilettura; controlli bloccanti
- Passi:
  1. Precisare RF-031d nel PRD, con la riga nella storia.
  2. Sezione M49 in `PROGRESS.md`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 25-C01 | T01 |
| 25-C02 | T01 |
| 25-C03 | T01 |
| 25-C04 | T01 |
| 25-C05 | T01 |
| 25-C06 | T02 |
| 25-C07 | T02 |
| 25-C08 | T03 |
| 25-C09 | T03 |
