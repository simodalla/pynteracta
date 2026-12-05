# Piano 16 – ty al posto di mypy come verificatore dei tipi

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il lavoro procede in tre fasi.

1. **Fondamenta.** Entrano `ty~=1.2.0` nel gruppo dev, la configurazione completa in
   `[tool.ty]` di `pyproject.toml` e la regola `ANN` di ruff. ty non è ancora un controllo
   bloccante. Con la configurazione arrivano i test che ne fissano il rigore su file
   campione (16-C02…16-C08).
2. **Correzioni.** Si correggono le segnalazioni di ty in `src/`, un gruppo per volta, con
   `uv run mypy src` sempre verde: ogni correzione va bene a tutti e due gli strumenti.
3. **Sostituzione.** Un solo cambiamento:
   - toglie mypy (dipendenza, `[tool.mypy]`, hook, job della CI);
   - toglie i commenti e i `cast` che servivano solo a mypy;
   - mette l'hook ufficiale di ty e il job ty in matrice;
   - fa diventare `uv run ty check` il controllo bloccante nel `CLAUDE.md`;
   - aggiunge i test sullo stato finale (16-C01, 16-C09…16-C11).

Seguono i documenti (16-C13) e la chiusura di `verifica` (PRD, linea di partenza, PROGRESS,
ROADMAP).

Il comportamento della libreria non cambia. L'unica riga toccata che oggi non è coperta da
un test riceve prima un test di caratterizzazione.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `pyproject.toml` | modificato | Fondamenta: `ty~=1.2.0` nel gruppo dev; `[tool.ty]` (vedi "Configurazione"); `ANN` aggiunta a `select` di ruff, con `ANN401` in `ignore` e `ANN` in `per-file-ignores` per `tests/**` e `scripts/**`. Sostituzione: via `mypy` dal gruppo dev e via `[tool.mypy]` con i suoi `overrides` |
| `uv.lock` | modificato | `uv add --dev "ty~=1.2.0"`, poi `uv remove --dev mypy` |
| `.pre-commit-config.yaml` | modificato | Sostituzione: al posto del blocco `mirrors-mypy` entra `astral-sh/ty-pre-commit` con `rev: v1.2.0` e l'hook `ty`. L'hook esegue `uv check` sul progetto con la configurazione di `[tool.ty]` e non ha dipendenze da elencare |
| `.github/workflows/ci.yml` | modificato | Sostituzione: il job `type-check` diventa una matrice `python-version: ["3.12", "3.13", "3.14", "3.15"]` con `fail-fast: false`. I passi sono `uv sync --frozen` sul Python predefinito, poi `uv run ty check --python-version ${{ matrix.python-version }}`. `needs` del job finale invariato (`type-check`) |
| `src/pynteracta/models/facade/*.py` (10 file) | modificato | 40 `data: dict  # type: ignore[type-arg]` → `data: dict[str, Any]`, senza commento; `Any` importato dove manca |
| `src/pynteracta/mcp_server/server.py` | modificato | `logging.StreamHandler` → `logging.StreamHandler[TextIO]` (commento `type-arg` tolto). Righe 192 e 194: si aggiunge `# ty: ignore[invalid-assignment]` con il motivo ("riempito da `__post_init__`"); il `# type: ignore[assignment]` resta fino alla sostituzione. `@contextmanager` di `session()`: `-> Generator[InteractaClient]` |
| `src/pynteracta/mcp_server/sources.py` | modificato | Due `@contextmanager` annotati `-> Generator[...]` invece di `-> Iterator[...]` |
| `src/pynteracta/api/catalogs.py`, `api/communities.py`, `api/users.py` | modificato | Le 6 annotazioni `list[...]` dentro classi con un metodo `list` diventano `builtins.list[...]`; in `communities.py` cadono i 2 `# type: ignore[valid-type]` |
| `src/pynteracta/auth.py` | modificato | Righe 135-136: dopo il controllo dei campi mancanti, i valori si leggono in una forma che non è più `Any | None` (lettura con indice o variabili annotate); cadono i `# type: ignore[arg-type]`. Riga 551: `cast("RSAPrivateKey", load_pem_private_key(...))` con il motivo (il formato della chiave del service account è RSA), al posto di `# type: ignore[assignment]`. Nessun controllo nuovo: un `isinstance` cambierebbe l'errore su una chiave non RSA |
| `src/pynteracta/mcp_server/bridge_client.py` | modificato | Riga 426: `flow.asend(cast("httpx2.Response", response))` con il motivo (il protocollo vuole `None` al primo passo, come fa fastmcp) al posto di `# type: ignore[arg-type]`. Riga 238 (`unsound-return`): ritorno tipato (`cast("dict[str, str]", data)` motivato dopo il controllo `isinstance`). Sostituzione: cadono i 2 `# type: ignore[no-untyped-call]` di `super().__aenter__()`, che ty non segnala |
| `src/pynteracta/google_oauth.py` | modificato | `_Handler` non ridefinisce più `server: _Server`. Il server tipato si legge con una proprietà privata (`_receiver` o simile) che fa `cast(_Server, self.server)`. `do_GET` usa la proprietà. Il listener risponde come prima (RF-026a) |
| `src/pynteracta/cli/_common.py`, `cli/_write.py`, `cli/auth.py`, `cli/users.py`, `cli/posts_event.py`, `cli/posts_write.py` | modificato | 7 `unsound-return`: variabile annotata o `str()`/`bool()` dove il valore è già di quel tipo (per esempio `isatty()`), `cast` motivato dove il valore viene da `getattr` o da un modello letto in modo dinamico (`_curated_me`: `cast("dict[str, object]", ud.model_dump(...))`, al posto di `# type: ignore[no-any-return]`). Sostituzione: cade il `# type: ignore[return-value]` di `_common.py:92`, che ty non segnala perché restringe `fmt` al `Literal` |
| `src/pynteracta/mcp_server/fields.py` | modificato | 2 `unsound-return` (`_flag`, `_url`): espressioni già vere `bool`/`str` riscritte in modo che il tipo si veda (`value is True` separato dal ramo stringa; `value.strip()` su una variabile già ristretta a `str`) |
| `src/pynteracta/models/facade/attachments.py`, `models/facade/posts_write.py` | modificato | 2 `unsound-return`: `_form_params` annotato `dict[str, str]` alla costruzione; `creationTimestamp` letto con `cast("int | None", ...)` motivato (campo `Any` del DTO generato) |
| `src/pynteracta/cli/__init__.py` | modificato | Sostituzione: i 2 `cast(Literal[...], ...)` che ty segnala come ridondanti diventano assegnazioni dirette. mypy li richiedeva perché non restringe `str` a `Literal` con `in`, per questo cadono solo quando esce mypy |
| `tests/unit/test_cli_token_cache.py` | nuovo | Caratterizzazione di `--token-cache` (vedi sotto), prima di toccare `cli/__init__.py` |
| `tests/unit/test_type_checking.py` | nuovo | 16-C01…16-C08: ty e ruff eseguiti su campioni e sul repository |
| `tests/unit/test_tooling_config.py` | nuovo | 16-C09…16-C11 e 16-C13: lettura di `src/`, `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`, `.github/workflows/*.yml` e dei documenti |
| `CLAUDE.md` | modificato | Sostituzione: comandi (`uv run ty check  # type-check`), "Code Conventions" (generati esclusi da ruff e ty), "Before Committing" (`uv run ty check` passes), "Stack" (ty), controlli bloccanti della Configurazione SDD, regola "Soglie che non scendono" (il verificatore è ty con le regole di ADR 0006, senza lo stato transitorio). La riga del modulo `models/generated/` dice "excluded from ruff and ty" |
| `CONTRIBUTING.md`, `WORKFLOW.md`, `docs/development-workflow.md` | modificato | Checklist, gate e pagina pubblica con `ty check` al posto di `mypy src` |
| `specs/prd.md`, `specs/00-partenza/partenza.md`, `PROGRESS.md`, `ROADMAP.md` | modificato | Chiusura (`verifica`): RNF-003 e RNF-006 come in "Requisiti nuovi" della spec, riga nella storia del documento; nella partenza il controllo bloccante `uv run ty check` con i suoi numeri; sezione M40; riga ✅ e riga di backlog per `tests/` sotto ty |

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

Ordine dei cambiamenti e stato dei controlli a ogni passo:

```text
Fondamenta    ty in dev, [tool.ty], ANN in ruff, test 16-C02…C08 (+ caratterizzazione)
              → mypy verde (bloccante); ruff verde con ANN; ty NON bloccante (71 segnalazioni)
Correzioni    generici (41) → annotazioni ambigue, punti zittiti, override, deprecated (15)
              → ritorni Any (12)
              → mypy verde a ogni passo; segnalazioni di ty in calo
              → restano solo le 2 redundant-cast, che mypy richiede
Sostituzione  via mypy (dep, [tool.mypy], hook, job) + via type: ignore residui e cast ridondanti
              + hook ty + job ty in matrice + CLAUDE.md + test 16-C01, C09…C11
              → `uv run ty check` verde con le 4 versioni; nessun mypy
Documenti     CONTRIBUTING, WORKFLOW, docs/development-workflow + test 16-C13
Chiusura      verifica: PRD, partenza, PROGRESS, ROADMAP
```

Durante le correzioni una riga che serve sia a mypy sia a ty porta i due commenti
(`# type: ignore[assignment]  # ty: ignore[invalid-assignment]`). Succede solo in
`ServerContext`, perché le altre correzioni sono codice che va bene a tutti e due. ty ignora
i `# type: ignore[<codice>]` con codici non suoi (prova del 2026-12-03: nessuna segnalazione
`unused-type-ignore-comment` sui 53 commenti di oggi). Così il commento di mypy non disturba
ty finché la sostituzione non lo toglie.

Come eseguono gli strumenti i test di 16-C02…16-C08:

```text
test → legge pyproject.toml del repository (tomllib)
     → crea in tmp_path un progetto con [project] minimo, [tool.ty] e [tool.ruff] copiati (tomlkit)
       e le cartelle src/pynteracta/…, src/pynteracta/models/generated/, tests/
     → scrive il campione (stringa nel test) al percorso che il criterio richiede
     → subprocess.run([ty.find_ty_bin(), "check", "--output-format", "concise"], cwd=tmp_path)
       oppure [ruff.find_ruff_bin(), "check", "--no-cache", "--output-format", "concise", "."]
     → controlla il codice di uscita e la regola nell'output
```

Nessuna shell e nessun argomento costruito da input esterni. Il binario viene dal pacchetto
installato nel gruppo dev, quindi è la stessa versione bloccata (`~=1.2.0`). Il test di 16-C01
esegue lo stesso binario con `cwd` sulla radice del repository, una volta per versione
(`--python-version`).

## Interfaccia

Nessuna: la CLI, la libreria e il server MCP non cambiano.

## Configurazione

Nessuna variabile d'ambiente. In `pyproject.toml`:

```toml
[tool.ty.environment]
python-version = "3.12"

[tool.ty.src]
include = ["src"]
exclude = ["src/pynteracta/models/generated"]

[tool.ty.rules]
missing-type-argument = "error"
unsound-return = "error"
dynamic-function-decorator-return = "error"
unused-ignore-comment = "error"
unused-type-ignore-comment = "error"

[tool.ty.terminal]
error-on-warning = true

# pyarrow non ha un marcatore py.typed (dalla v25) ed è un extra opzionale, importato in modo
# lazy nel solo export parquet.
[tool.ty.analysis]
allowed-unresolved-imports = ["pyarrow", "pyarrow.**"]
```

Provata il 2026-12-03 su un progetto campione con la stessa struttura. I generati, `tests/` e
`scripts/` sono esclusi. Gli import di `pyarrow` non risolti passano. Un avviso
`redundant-cast` fa finire `ty check` con codice 1.

In ruff: `ANN` in `select`, `ignore = ["ANN401"]`, `"tests/**" = ["ANN"]` e
`"scripts/**" = ["ANN"]` in `per-file-ignores`. La prova del 2026-12-03 dà 0 segnalazioni su
`src/` e 2 su `tests/integration/`, coperte dall'esclusione.

## Sicurezza e dati personali

Nessuna regola non negoziabile è toccata. I campioni dei test sono codice sintetico, senza
credenziali. I sottoprocessi hanno argomenti fissi, senza shell. Le correzioni in `auth.py`,
`google_oauth.py` e `bridge_client.py` cambiano solo i tipi: la redazione dei segreti, la
cache del token e i token nel portachiavi restano coperti dai test di oggi, che non
cambiano (16-C12).

La soglia del verificatore resta quella decisa dall'ADR 0006: è la regola "Soglie che non
scendono", e i test di 16-C02…16-C08 la proteggono.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `cli/__init__.py`, opzione globale `--token-cache` (riga 176, oggi non coperta) | Con `--token-cache memory` e con `--token-cache file` lo stato della CLI porta quel valore fino al profilo risolto. Con un valore diverso esce con codice 2 e il messaggio "Invalid --token-cache value". | `tests/unit/test_cli_token_cache.py`, verde prima della sostituzione, che toglie il `cast` |

Le altre 72 righe toccate sono coperte dai test di oggi. Lo dice la misura del 2026-12-03 sulle
righe delle 71 segnalazioni e dei 53 commenti, con 2833 test verdi. Il listener di loopback
ha i suoi test in `tests/unit/test_google_oauth.py`: redirect, `state` sbagliato, `/favicon.ico`,
seconda connessione e pagina senza segreti. Il nuovo test sta in un file a parte, perché
16-C12 vuole i file di test esistenti senza modifiche.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 16-C01 | `test_type_checking.py`: `ty check` dalla radice del repository, parametrizzato su `--python-version` 3.12, 3.13, 3.14 e 3.15, con codice 0 e nessuna riga di segnalazione nell'output | unitario |
| 16-C02 | Campione in `src/pynteracta/` con `def f(x: dict) -> None` → codice ≠ 0, `missing-type-argument` | unitario |
| 16-C03 | Campione `def g(x: Any) -> int: return x` → codice ≠ 0, `unsound-return` | unitario |
| 16-C04 | Campione con un decoratore `-> Any` applicato a una funzione → codice ≠ 0, `dynamic-function-decorator-return` | unitario |
| 16-C05 | Campione con il solo `cast(int, int("1"))` → codice ≠ 0, una sola segnalazione, di livello `warning` (`redundant-cast`) | unitario |
| 16-C06 | Due campioni: `# ty: ignore[invalid-assignment]` su una riga corretta → `unused-ignore-comment`; `# type: ignore` su una riga corretta → `unused-type-ignore-comment`; codice ≠ 0 in tutti e due | unitario |
| 16-C07 | ruff sul progetto temporaneo: funzione senza annotazioni in `src/pynteracta/` → codice ≠ 0 e una regola `ANN`; funzione con `x: Any` → codice 0; la funzione senza annotazioni in `tests/` → codice 0 | unitario |
| 16-C08 | `x: int = "a"` in `src/pynteracta/models/generated/` → codice 0; `import pyarrow.not_a_module` in `src/pynteracta/` → codice 0; `x: int = "a"` in `src/pynteracta/` → codice ≠ 0 (`invalid-assignment`) | unitario |
| 16-C09 | `test_tooling_config.py`: scansione dei `.py` di `src/` esclusi i generati. Nessuna riga contiene `type: ignore`; ogni `ty: ignore` ha la forma `# ty: ignore[<regola>[, <regola>]]`, con almeno una regola | unitario |
| 16-C10 | `test_tooling_config.py`: `mypy`, senza distinzione tra maiuscole e minuscole, non compare nel testo di `pyproject.toml`, `.pre-commit-config.yaml` e `.github/workflows/*.yml`; in `uv.lock` (`tomllib`) nessun pacchetto ha `name = "mypy"` e nessuna dipendenza di un pacchetto si chiama `mypy` (`mypy-extensions`, dipendenza di black, resta) | unitario |
| 16-C11 | `test_tooling_config.py`. Il gruppo dev (`tomllib`) contiene esattamente `ty~=1.2.0`. In `.pre-commit-config.yaml` (lettura YAML) c'è il repository `https://github.com/astral-sh/ty-pre-commit` con `rev` che inizia per `v1.2.` e l'hook `ty`. In `ci.yml` un job ha una matrice `python-version` che contiene le quattro versioni e un passo `run` con `ty check` e `--python-version` | unitario |
| 16-C12 | Suite unit e contract verdi; copertura totale ≥ 96,81 %. `git diff --name-status main...m40_ty -- tests/` mostra solo file aggiunti (`A`): nessun file di test esistente modificato | unitario (la suite) + manuale (il diff, in `verifica`) |
| 16-C13 | `test_tooling_config.py`: `mypy src` e `mypy --strict` non compaiono in `CLAUDE.md`, `CONTRIBUTING.md`, `WORKFLOW.md` e nei `.md` di `docs/`; `uv run mkdocs build --strict` tra i controlli di verifica aggiuntivi | unitario + controllo di verifica |

I test di 16-C09…16-C11 e 16-C13 entrano con la sostituzione e con i documenti: prima
fallirebbero, perché descrivono lo stato finale. Quelli di 16-C02…16-C08 entrano con le
fondamenta, scritti prima della configurazione, e falliscono finché la configurazione non
c'è. Quello di 16-C01 entra con la sostituzione, quando ty è pulito.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Campioni come stringhe nei test, scritti in `tmp_path` con `[tool.ty]` e `[tool.ruff]` copiati dal `pyproject.toml` vero | File in `tests/fixtures/` | Nessun file con violazioni nel repository, quindi nessuna esclusione da ruff, dal formato e dal pre-commit (decisione del maintainer) |
| ty e ruff eseguiti con `ty.find_ty_bin()` e `ruff.find_ruff_bin()` | `shutil.which`, `uv run ty` | Il binario è quello del pacchetto installato, quindi la versione bloccata. Non dipende dal `PATH` né da uv dentro i test |
| `ServerContext`: due `# ty: ignore[invalid-assignment]` motivati | Campi opzionali con proprietà e `InitVar`; `cast` nel default | Costruttore e test invariati; un `cast` dichiarerebbe un tipo falso, come la soppressione, ma si noterebbe meno (decisione del maintainer). Sono le uniche soppressioni del piano |
| Job ty della CI: un ambiente con il Python predefinito, `--python-version` dalla matrice | Un ambiente per versione | Più veloce; è lo stesso controllo del test locale di 16-C01 (decisione del maintainer) |
| `cast` motivato dove un `isinstance` cambierebbe un ramo raggiungibile (`auth.py:551`, `_curated_me`, `bridge_client.py:426`) | `isinstance` con un errore nuovo | La spec vieta cambiamenti di comportamento; il `cast` dice al verificatore ciò che il codice già garantisce |
| Il `cast` di `google_oauth.py` sta in una proprietà privata di `_Handler` | `isinstance` in `do_GET`; annotazione di `server` sul server con `ClassVar` | Nessun ramo nuovo nel listener; la classe base resta com'è |
| I commenti e i `cast` che servono solo a mypy (`no-untyped-call` ×2, `return-value` ×1, `redundant-cast` ×2, `assignment` ×2) cadono nella sostituzione | Toglierli prima | Fino alla sostituzione mypy è bloccante e li richiede |
| Hook `astral-sh/ty-pre-commit` a `rev: v1.2.0` (ty 1.2.0 esatto) | Hook locale `uv run ty check` | È l'hook ufficiale indicato dall'ADR. Esegue `uv check` con la configurazione del progetto e l'ambiente sincronizzato dal lock, senza dipendenze da elencare. La patch dell'hook e quella del gruppo dev possono differire, ma la minore resta la stessa (16-C11) |
| Commit: `build:` per dipendenze e configurazione, `refactor:` per le correzioni dei tipi, `test:` per la caratterizzazione, `ci:` per il workflow, `docs:` per i documenti | `fix:` | Nessuna versione nuova (decisione della spec) |

## Rischi

- **Una correzione di tipo cambia un comportamento senza volerlo.** Mitigazione: le righe toccate
  sono coperte (una con caratterizzazione); la suite completa gira a ogni task; `cast` invece di
  controlli nuovi.
- **Il passaggio da `Iterator` a `Generator` sui `@contextmanager` rompe mypy.** Mitigazione: con
  `Generator[T]` (parametri predefiniti di 3.13 nei typeshed) mypy strict non dà errori; se
  mypy chiedesse `Generator[T, None, None]` si usa la forma lunga, accettata da tutti e due.
- **`uv check` dell'hook sincronizza `.venv`.** È un effetto voluto: l'hook usa le dipendenze
  del lock. Chi lavora con extra in più nel `.venv` li perde al primo commit e li recupera con
  `uv sync --all-extras`. Va detto in `docs/development-workflow.md`.
- **La copertura del job ty in CI si vede solo sulla pull request.** Mitigazione: test locale di
  16-C01 sulle quattro versioni; `verifica` riporta il link alla run (spec, "Verifica manuale").
- **La patch di ty nel lock (1.2.x) differisce da quella dell'hook (1.2.0).** Le patch di ty
  possono correggere falsi positivi. Se il lock prende una 1.2.y con risultati diversi, si
  allinea il `rev` dell'hook alla stessa patch nello stesso branch.
- **I test che eseguono ty rallentano la suite.** Misura: ty su `src/` ~0,7 s per versione e
  sui campioni pochi millisecondi. Sono una decina di secondi in tutto su una suite di 220 s.
