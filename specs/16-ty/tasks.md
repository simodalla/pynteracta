# Task 16 – ty al posto di mypy come verificatore dei tipi

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regole comuni a ogni task:

- I test si scrivono prima del codice o della configurazione. Si eseguono e si annota che sono
  rossi per il motivo giusto: configurazione, regola o file che ancora mancano.
- Ogni test porta `# criterio: 16-Cmm` sulla riga sopra.
- I test nuovi stanno solo in file nuovi: nessun file di test esistente si modifica (16-C12).
- Il commit arriva solo con i controlli bloccanti verdi. **Da T01 a T07** sono quelli di oggi,
  con `uv run mypy src`. **Da T08** `uv run ty check` prende il posto di `uv run mypy src`.
- Nei task di correzione (T04…T07) si annota il numero di segnalazioni di
  `uv run ty check` prima e dopo. Deve calare solo nelle categorie del task.
- Messaggi in Conventional Commits, con la descrizione in italiano e l'id del task (`16-Tnn`)
  nella descrizione. Tipi: `test`, `build`, `refactor`, `ci`, `docs`. Mai `fix` o `feat`: la
  spec non produce una versione.

## Elenco

### [x] T01 – Caratterizzazione di `--token-cache`

- Criteri: 16-C12
- Dipende da: nessuno
- Test: `tests/unit/test_cli_token_cache.py` fissa il comportamento attuale dell'opzione
  globale `--token-cache` della CLI. Con `memory` e con `file` il valore arriva allo stato e al
  profilo risolto. Con un altro valore il comando esce con codice 2 e il messaggio
  `Invalid --token-cache value`.
- Passi:
  1. Scrivere il test e verificare che passa già: è caratterizzazione, nessun codice cambia.
  2. Verificare che `cli/__init__.py:176` ora è coperta (`--cov-report=term-missing`).
  3. Commit: `test: caratterizzazione di --token-cache (16-T01)`.

### [x] T02 – ty nel gruppo dev e configurazione `[tool.ty]`

- Criteri: 16-C02, 16-C03, 16-C04, 16-C05, 16-C06, 16-C08
- Dipende da: nessuno
- Test: `tests/unit/test_type_checking.py`, con l'helper che crea il progetto temporaneo (le
  tabelle `[tool.ty]` e `[tool.ruff]` copiate dal `pyproject.toml` vero) e i campioni del
  piano.
  - 16-C02: generico senza parametri.
  - 16-C03: ritorno `Any`.
  - 16-C04: decoratore `-> Any`.
  - 16-C05: solo un avviso.
  - 16-C06: un `ty: ignore` e un `type: ignore` non usati.
  - 16-C08: errore nei generati, import di `pyarrow`, lo stesso errore fuori dai generati.
- Passi:
  1. Scrivere i test e verificare che sono rossi: il pacchetto `ty` non è installato, poi le
     regole non sono configurate.
  2. `uv add --dev "ty~=1.2.0"` (la forma `~=1.1` scritta all'approvazione non bloccava la
     minore: vedi le Decisioni della spec).
  3. Aggiungere `[tool.ty]` a `pyproject.toml` come nella sezione "Configurazione" del piano,
     con il commento su `pyarrow`.
  4. Test verdi. `uv run ty check` gira e riporta le 71 segnalazioni di oggi, ma non è
     ancora bloccante.
  5. Commit: `build: ty nel gruppo dev e configurazione [tool.ty] (16-T02)`.

### [x] T03 – Regola `ANN` di ruff su `src/`

- Criteri: 16-C07
- Dipende da: T02 (helper del progetto temporaneo)
- Test: `tests/unit/test_type_checking.py` (aggiunto nello stesso file nuovo). Una funzione
  senza annotazioni in `src/pynteracta/` fa fallire ruff con una regola `ANN`. Una funzione con
  `x: Any` passa. La funzione senza annotazioni in `tests/` passa.
- Passi:
  1. Scrivere il test e verificare che è rosso: `ANN` non è selezionata.
  2. In `[tool.ruff.lint]`: `ANN` in `select`, `ignore = ["ANN401"]`, `"tests/**" = ["ANN"]` e
     `"scripts/**" = ["ANN"]` in `per-file-ignores`.
  3. `uv run ruff check .` verde (0 segnalazioni `ANN`). Commit:
     `build: annotazioni obbligatorie con la regola ANN di ruff (16-T03)`.

### [x] T04 – Generici con i parametri

- Criteri: 16-C01 (parziale), 16-C09 (parziale), 16-C12
- Dipende da: T02
- Test: nessun test nuovo. Si verifica così:
  - `uv run ty check` non riporta più `missing-type-argument`;
  - `uv run mypy src` resta verde;
  - la suite resta verde senza modifiche ai test.
- Passi:
  1. Nelle 10 façade (`models/facade/*.py`): `data: dict  # type: ignore[type-arg]` →
     `data: dict[str, Any]`, con `Any` importato dove manca. 40 commenti tolti.
  2. `mcp_server/server.py`: `logging.StreamHandler` → `logging.StreamHandler[TextIO]`, con il
     commento `type-arg` tolto.
  3. Commit: `refactor: generici annotati con i parametri al posto di type: ignore[type-arg] (16-T04)`.

### [x] T05 – Annotazioni `list` ambigue e `@contextmanager`

- Criteri: 16-C01 (parziale), 16-C09 (parziale), 16-C12
- Dipende da: T02
- Test: nessun test nuovo. Si verifica così:
  - `uv run ty check` non riporta più `invalid-type-form` né `deprecated`;
  - mypy e la suite restano verdi.
- Passi:
  1. `api/catalogs.py`, `api/communities.py` e `api/users.py`: le 6 annotazioni `list[...]`
     dentro le classi con un metodo `list` diventano `builtins.list[...]`. Si tolgono i 2
     `# type: ignore[valid-type]` di `communities.py`.
  2. `mcp_server/sources.py` (2) e `mcp_server/server.py` (1): i `@contextmanager` diventano
     `-> Generator[...]`.
  3. Commit: `refactor: annotazioni list non ambigue e contextmanager con Generator (16-T05)`.

### [x] T06 – Punti zittiti per mypy e override del listener

- Criteri: 16-C01 (parziale), 16-C12
- Dipende da: T02
- Test: nessun test nuovo. I test di `test_google_oauth.py` (listener di loopback, RF-026a), di
  `auth` (chiave del service account e firma) e del ponte restano verdi senza modifiche.
  `uv run ty check` non riporta più `invalid-argument-type`, `invalid-assignment` né
  `incompatible-mutable-override`. mypy resta verde.
- Passi:
  1. `auth.py:135-136`: valori letti dopo il controllo dei campi mancanti in una forma non
     `Any | None`, e via i 2 `# type: ignore[arg-type]`. `auth.py:551`:
     `cast("RSAPrivateKey", ...)` con il motivo, al posto di `# type: ignore[assignment]`.
  2. `mcp_server/bridge_client.py:426`: `cast("httpx2.Response", response)` con il motivo, al
     posto di `# type: ignore[arg-type]`.
  3. `mcp_server/server.py:192,194`: si aggiunge `# ty: ignore[invalid-assignment]` con il
     motivo ("riempito da `__post_init__`") dopo il `# type: ignore[assignment]`, che resta
     fino a T08.
  4. `google_oauth.py`: `_Handler` senza `server: _Server`. Una proprietà privata fa
     `cast(_Server, self.server)` e `do_GET` la usa.
  5. Commit: `refactor: tipi espliciti nei punti zittiti per mypy e nel listener di loopback (16-T06)`.

### [x] T07 – Ritorni `Any` tipati

- Criteri: 16-C01 (parziale), 16-C09 (parziale), 16-C12
- Dipende da: T02
- Test: nessun test nuovo. Si verifica così:
  - `uv run ty check` non riporta più `unsound-return`;
  - restano solo le 2 `redundant-cast` di `cli/__init__.py`, che mypy richiede fino a T08;
  - mypy e la suite restano verdi.
- Passi:
  1. CLI (7). `cli/_common.py` e `cli/_write.py`: tipo reso visibile, senza `cast` dove il
     valore è già del tipo. `cli/auth.py` e `cli/users.py` (`_curated_me`):
     `cast("dict[str, object]", ...)` al posto di `# type: ignore[no-any-return]`.
     `cli/posts_event.py` e `cli/posts_write.py` (2): `cast` motivati sui valori letti con
     `getattr` o dal DTO.
  2. `mcp_server/fields.py` (2) e `mcp_server/bridge_client.py:238` (1): espressioni riscritte
     in modo che `bool`, `str` e `dict[str, str]` si vedano; per il ponte, un `cast` motivato
     dopo l'`isinstance`.
  3. `models/facade/attachments.py` e `models/facade/posts_write.py`: `_form_params` annotato
     `dict[str, str]`; in `posts_write.py` la segnalazione è su `parent_comment_id` (non su
     `creationTimestamp`, già `int | None` nel DTO): `_parent_id` annotato `int | None`.
  4. Nessun comportamento cambia: nessun `isinstance` nuovo che apra un ramo raggiungibile.
  5. Commit: `refactor: ritorni tipati al posto dei valori Any (16-T07)`.

### [x] T08 – Sostituzione: ty controllo bloccante, mypy fuori dal progetto

- Criteri: 16-C01, 16-C09, 16-C12
- Dipende da: T03, T04, T05, T06, T07
- Test: in `tests/unit/test_type_checking.py`, 16-C01: `ty check` dalla radice, parametrizzato
  sulle 4 versioni. Nuovo `tests/unit/test_tooling_config.py`, 16-C09: in `src/` nessun
  `type: ignore`, e i `ty: ignore` solo con la regola nominata. Tutti e due rossi prima dei
  passi 2-4.
- Passi:
  1. Scrivere i test e verificare che sono rossi: restano i `type: ignore` e le 2
     `redundant-cast`.
  2. Togliere i commenti per mypy rimasti:
     - `# type: ignore[assignment]` in `mcp_server/server.py`, dove resta solo `# ty: ignore`;
     - `# type: ignore[no-untyped-call]` ×2 in `mcp_server/bridge_client.py`;
     - `# type: ignore[return-value]` in `cli/_common.py:92`.
     Le 2 `cast(Literal[...], ...)` di `cli/__init__.py` diventano assegnazioni dirette.
  3. `uv remove --dev mypy`; togliere `[tool.mypy]` e i suoi `overrides` da `pyproject.toml`.
  4. `CLAUDE.md`, nelle parti che dicono quale controllo è bloccante:
     - "Commands": `uv run ty check  # type-check`;
     - "Before Committing": `uv run ty check` passes;
     - "Controlli bloccanti" della Configurazione SDD: `uv run ty check` al posto di
       `uv run mypy src`.
  5. Controlli bloccanti verdi con `uv run ty check`. Commit:
     `build: ty al posto di mypy come controllo bloccante (16-T08)`.

### [ ] T09 – Pre-commit e CI con ty

- Criteri: 16-C10, 16-C11
- Dipende da: T08
- Test: in `tests/unit/test_tooling_config.py`:
  - 16-C10: nessun `mypy` in `pyproject.toml`, `.pre-commit-config.yaml` e
    `.github/workflows/*.yml`; in `uv.lock` nessun pacchetto `mypy`, né come pacchetto né come
    dipendenza (`mypy-extensions` resta);
  - 16-C11: `ty~=1.2.0` nel gruppo dev, l'hook `astral-sh/ty-pre-commit` a `v1.2.*` con id `ty`,
    il job della CI con la matrice delle 4 versioni e `ty check --python-version`.
  Tutti e due rossi prima dei passi 2-3.
- Passi:
  1. Scrivere i test e verificare che sono rossi: c'è ancora l'hook `mirrors-mypy` e il job
     `uv run mypy src`.
  2. `.pre-commit-config.yaml`: il blocco `mirrors-mypy` diventa `astral-sh/ty-pre-commit` con
     `rev: v1.2.0` e l'hook `ty`. Se il lock ha preso una patch diversa dalla 1.2.0, si
     allinea il `rev` a quella patch.
  3. `.github/workflows/ci.yml`: il job `type-check` in matrice 3.12–3.15 (`fail-fast: false`)
     con `uv sync --frozen` e `uv run ty check --python-version ${{ matrix.python-version }}`.
  4. `uv run pre-commit run --all-files` verde con l'hook nuovo; controlli bloccanti verdi.
  5. Commit: `ci: hook pre-commit e job della CI con ty in matrice (16-T09)`.

### [ ] T10 – Documentazione per chi contribuisce

- Criteri: 16-C13
- Dipende da: T09
- Test: in `tests/unit/test_tooling_config.py`, 16-C13: `mypy src` e `mypy --strict` non
  compaiono in `CLAUDE.md`, `CONTRIBUTING.md`, `WORKFLOW.md` e nei `.md` di `docs/`. Rosso
  prima del passo 2.
- Passi:
  1. Scrivere il test e verificare che è rosso.
  2. `CLAUDE.md`:
     - "Code Conventions": generati esclusi da ruff e ty;
     - mappa dei moduli (`models/generated/`);
     - "Stack": ty al posto di mypy;
     - "Soglie che non scendono": il verificatore è ty con le regole di ADR 0006, senza lo
       stato transitorio.
  3. `CONTRIBUTING.md` (checklist), `WORKFLOW.md` (gate) e `docs/development-workflow.md`
     (gate e nota sull'hook: `uv check` risincronizza `.venv` dal lock, e gli extra si
     recuperano con `uv sync --all-extras`).
  4. `uv run mkdocs build --strict` verde; controlli bloccanti verdi. Commit:
     `docs: ty al posto di mypy nelle guide per chi contribuisce (16-T10)`.

### [ ] T11 – Chiusura: PRD e ROADMAP

- Criteri: nessuno. Si verifica con la rilettura del maintainer e con la verifica.
- Dipende da: T10
- Passi:
  1. PRD, RNF-003: si toglie "La sostituzione di `mypy --strict` con ty è decisa e da
     realizzare…". Si aggiunge che i tipi sono verificati sulla versione minima (3.12) in
     locale e su 3.12–3.15 in CI.
  2. PRD, RNF-006: verifica dei tipi e unit test su 3.12–3.15. "Storia del documento": una
     riga per la spec 16.
  3. `ROADMAP.md`: riga di backlog in "Deferred / future" per `tests/` e `scripts/` sotto ty e
     `ANN` (fuori ambito della spec 16).
  4. Controlli bloccanti verdi. Commit: `docs: chiusura della spec 16, PRD e ROADMAP (16-T11)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 16-C01 | T04, T05, T06, T07 (segnalazioni chiuse), T08 (test) |
| 16-C02 | T02 |
| 16-C03 | T02 |
| 16-C04 | T02 |
| 16-C05 | T02 |
| 16-C06 | T02 |
| 16-C07 | T03 |
| 16-C08 | T02 |
| 16-C09 | T04, T05, T07 (commenti tolti), T08 (test) |
| 16-C10 | T08 (dipendenza e configurazione), T09 (test, pre-commit e CI) |
| 16-C11 | T02 (dipendenza), T09 (test, hook e CI) |
| 16-C12 | T01 (caratterizzazione), T04…T08 (suite verde senza modifiche ai test); il diff di `tests/` lo controlla `verifica` |
| 16-C13 | T10 |
