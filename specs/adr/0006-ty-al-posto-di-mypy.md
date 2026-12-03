# 0006 – ty al posto di mypy come verificatore dei tipi

Data: 2026-12-03
Stato: accettato

## Contesto

RNF-003 e RNF-006 dicono che il codice è verificato con `mypy --strict`. Il CLAUDE.md mette
`uv run mypy src` tra i controlli bloccanti e stabilisce che le regole di ruff e mypy non si
allentano senza un ADR. mypy gira su `src/`, esclude `pynteracta.models.generated.*` e ignora
le import mancanti di `pyarrow`; lo stesso controllo sta nel pre-commit (`mirrors-mypy`, con
l'elenco delle dipendenze da ripetere a mano) e nella CI.

ty è il verificatore dei tipi di Astral, gli stessi autori di ruff e uv già usati dal
progetto. La prova del 2026-12-03 con ty 1.1.0 su `src/`, generati esclusi:

- tempo: circa 0,7 s contro circa 13 s di mypy;
- mypy non trova errori; ty trova 15 errori e 3 avvisi:
  - 6 `invalid-type-form`: nelle classi che hanno un metodo `list` (`api/catalogs.py`,
    `api/communities.py`, `api/users.py`), le annotazioni `list[int]` sono ambigue tra il
    metodo e il tipo predefinito; mypy sceglie il tipo, ty segnala l'ambiguità;
  - 5 punti già zittiti per mypy con `# type: ignore[<codice>]` (`auth.py`,
    `mcp_server/bridge_client.py`, `mcp_server/server.py`): ty non riconosce i codici di
    mypy, solo `# type: ignore` senza codice, `# type: ignore[ty:<regola>]` e
    `# ty: ignore[<regola>]`;
  - 1 errore che mypy non vede: `google_oauth.py` ridefinisce l'attributo `server` della
    classe base con un tipo più stretto (`incompatible-mutable-override`);
  - 3 avvisi `deprecated` (`@contextmanager` annotato con `Iterator` invece di `Generator`)
    e 2 `redundant-cast`;
- ty non ha un `--strict`. Non segnala le funzioni senza annotazioni (la documentazione
  rimanda alle regole `ANN` di ruff) e tiene spente di default `missing-type-argument`
  (generici senza parametri, oggi `disallow_any_generics`), `unsound-return` (oggi
  `warn_return_any`) e `dynamic-function-decorator-return`. Accese, aggiungono 41 + 12
  errori, quasi tutti nei punti zittiti per mypy con `# type: ignore[type-arg]`;
- le regole `ANN` di ruff su `src/` danno solo 152 `ANN401` (uso esplicito di `Any`), che
  `mypy --strict` permette; per il resto il codice è già annotato;
- ty supporta pydantic v2 senza plugin (il progetto non usa il plugin di mypy), ha eccezioni
  per percorso (`[[tool.ty.overrides]]`), le import non risolte ammesse
  (`allowed-unresolved-imports`), un hook pre-commit ufficiale (`astral-sh/ty-pre-commit`) e
  un server LSP; non ha un sistema di plugin. Le versioni minori di ty possono segnalare
  errori nuovi.

## Decisione

1. **ty sostituisce mypy** come verificatore dei tipi del progetto, in CI, nel pre-commit e
   tra i controlli bloccanti. mypy esce dalle dipendenze di sviluppo e dalla configurazione.
   Nessun controllo mypy resta, neanche informativo.
2. **Un'unica spec fa il passaggio**: corregge le segnalazioni di ty, configura ty e ruff
   come ai punti 3 e 4, sostituisce i commenti `# type: ignore[<codice mypy>]` con
   `# ty: ignore[<regola>]` e toglie mypy alla chiusura. Finché la spec non è chiusa, mypy
   resta il controllo bloccante.
3. **Il rigore non scende sotto quello di oggi.** ty controlla `src/` con i generati esclusi,
   come mypy; tutte le regole di ty sono attive con il livello di default, più
   `missing-type-argument`, `unsound-return` e `dynamic-function-decorator-return` come
   errori; gli avvisi fanno fallire il controllo (`--error-on-warning`); i commenti di
   soppressione non usati sono errori. Le import di `pyarrow` restano ammesse non risolte.
4. **Le annotazioni mancanti le controlla ruff**: la regola `ANN` entra nella selezione di
   ruff per `src/` (generati esclusi, come oggi), senza `ANN401`, perché `mypy --strict`
   permette `Any` esplicito. `tests/` e `scripts/` restano fuori da `ANN`, come oggi restano
   fuori da mypy.
5. **ty è bloccato alla versione minore** (`ty ~= 1.1` nel gruppo dev, la stessa minore
   nell'hook pre-commit). Passare a una minore nuova è un cambiamento deliberato, con le
   correzioni che servono nello stesso branch.
6. **RNF-003 promette tipi verificati con ty** con le regole di questo ADR. Chi usa la
   libreria con mypy può incontrare differenze rare, che il progetto non verifica più.

## Alternative considerate

- **Restare con mypy**: scartata. Il controllo dei tipi è il più lento tra quelli
  bloccanti, l'hook pre-commit richiede di ripetere a mano le dipendenze, e ty trova un
  errore reale e sei annotazioni ambigue che mypy accetta.
- **Affiancare ty a mypy per alcune versioni, poi togliere mypy**: scartata dal maintainer
  il 2026-12-03. Raddoppia configurazione e commenti di soppressione per un periodo, e la
  prova ha già mostrato tutto ciò che ty segnala sul codice di oggi.
- **ty con le sole regole di default**: scartata. Perderebbe i controlli su annotazioni
  mancanti, generici senza parametri e ritorni `Any`: un allentamento delle soglie.
- **Tenere mypy come controllo informativo in CI** per chi usa la libreria con mypy:
  scartata dal maintainer il 2026-12-03. Un controllo che nessuno è tenuto a guardare non
  garantisce nulla, e mantiene la configurazione di due strumenti.
- **ty senza vincolo di versione**: scartata. Un rilascio di ty potrebbe rompere la CI
  senza alcuna modifica del codice.
- **pyright o basedpyright**: non valutati in questa occasione; la scelta di ty segue
  l'allineamento con gli altri strumenti Astral già in uso (ruff, uv).

## Conseguenze

- `specs/prd.md`: RNF-003 e RNF-006 dicono ty con le regole di questo ADR al posto di
  `mypy --strict`, con l'indicazione che la sostituzione è decisa e la realizza una spec;
  riga nella storia del documento.
- `CLAUDE.md`: la regola sulle soglie parla del verificatore dei tipi, mypy strict fino alla
  chiusura della spec del passaggio e poi ty con le regole di questo ADR; i comandi,
  le convenzioni, "Before Committing", lo stack e i controlli bloccanti della Configurazione
  SDD restano su mypy finché la spec del passaggio non è chiusa, e li aggiorna quella spec.
- Codice e configurazione (nella spec): `pyproject.toml` (`[tool.ty]`, `ANN` in ruff, via
  `[tool.mypy]` e la dipendenza `mypy`), `.pre-commit-config.yaml`, `.github/workflows/ci.yml`,
  le correzioni ai 18 punti segnalati da ty e i commenti di soppressione convertiti.
- Documenti da aggiornare nella spec: `CONTRIBUTING.md`, `WORKFLOW.md`,
  `docs/development-workflow.md`, la linea di partenza (`specs/00-partenza/partenza.md`,
  controllo bloccante e file controllati); `README.md` e `docs/index.md` solo se citano mypy.
- `ROADMAP.md`: la riga ⏳ si apre con la spec, non con questo ADR.
- Diventa più facile: controllo dei tipi in meno di un secondo, hook pre-commit senza
  dipendenze da elencare, un solo fornitore per lint, formato, tipi e ambienti. Diventa più
  difficile: chi usa la libreria con mypy non ha più una verifica del progetto con il suo
  strumento; gli aggiornamenti di ty vanno seguiti a mano a ogni minore.
