# 16 – ty al posto di mypy come verificatore dei tipi

Stato: approvata
Branch: `m40_ty`
Requisiti del PRD: RNF-003, RNF-006, come riscritti da
[ADR 0006](../adr/0006-ty-al-posto-di-mypy.md); RF-026a solo come vincolo (il listener di
loopback non cambia comportamento). §4 (RNF-003, RNF-006) riconfermata dal maintainer il
2026-12-03 con le precisazioni di "Requisiti nuovi"
Dipende da: [ADR 0006](../adr/0006-ty-al-posto-di-mypy.md) (accettato); nessuna spec

## Scopo

Il controllo dei tipi del progetto passa da mypy a ty. Il controllo bloccante gira in meno di
un secondo invece che in circa 13. L'hook pre-commit non richiede più di elencare a mano le
dipendenze. Lint, formato, tipi e ambienti vengono da un solo fornitore (Astral). Il rigore
resta almeno quello di `mypy --strict` di oggi. Alla chiusura della spec mypy esce dal
progetto, senza lasciare nessun controllo, nemmeno informativo.

## Comportamento attuale

Chi usa la libreria e la CLI non vede nulla di questo ambito. Per chi ci lavora:

- il controllo bloccante dei tipi è `uv run mypy src`, in modalità strict con
  `disallow_any_generics` e `warn_return_any`. I modelli generati sono esclusi e le import
  mancanti di `pyarrow` sono ignorate. Oggi è verde su 90 file, in circa 13 s;
- lo stesso controllo gira nel pre-commit (`mirrors-mypy`, con 14 dipendenze ripetute a mano)
  e in un job della CI, su una sola versione di Python (3.12);
- in `src/`, generati esclusi, ci sono 53 commenti `# type: ignore[<codice mypy>]` in 17 file.
  Di questi, 40 sono `type-arg`, sui `data: dict` delle façade;
- ruff non controlla le annotazioni: le funzioni senza annotazioni le segnala mypy strict.

Prova del 2026-12-03 con ty 1.1.0 su `src/`, generati esclusi. Il risultato è identico
con Python 3.12, 3.13, 3.14 e 3.15. Ripetuta il 2026-12-05 con ty 1.2.0 e la configurazione
del piano: stesse 71 segnalazioni, su tutte e quattro le versioni.

- **Con le regole predefinite: 15 errori e 3 avvisi.**
  - 6 `invalid-type-form`: annotazioni `list[...]` dentro classi che hanno un metodo `list`,
    in `api/catalogs.py`, `api/communities.py` e `api/users.py`.
  - 5 errori nei punti zittiti per mypy con un codice che ty non riconosce: `auth.py`, due
    in `mcp_server/server.py` e `mcp_server/bridge_client.py`.
  - 1 `incompatible-mutable-override` in `google_oauth.py`.
  - 3 avvisi `deprecated` (`@contextmanager` annotato con `Iterator`).
  - 2 `redundant-cast` in `cli/__init__.py`.
- **Con le tre regole in più dell'ADR, altre 53 segnalazioni.**
  - 41 `missing-type-argument`.
  - 12 `unsound-return`.
- **`ruff check src --select ANN`:** solo 152 `ANN401`, che l'ADR esclude.

## Comportamento

### Per chi usa la libreria e la CLI

Non cambia nulla. Le correzioni toccano solo annotazioni, `cast` e restringimenti di tipo
dove un valore `Any` passava per un tipo preciso. Il comportamento osservabile resta uguale,
compreso quello del listener di loopback del login Google (RF-026a). I test esistenti passano
senza modifiche.

### Per chi lavora sul progetto

1. **Controllo bloccante dei tipi: `uv run ty check`**, senza argomenti. Tutta la
   configurazione sta nel file di progetto. Il controllo copre `src/` esclusi i modelli
   generati, assume Python 3.12 (il minimo supportato) e finisce senza errori né avvisi.
2. **Il controllo è severo almeno quanto `mypy --strict`**, come decide l'ADR 0006:
   - tutte le regole di ty sono attive al livello predefinito;
   - in più, come errori: i generici senza parametri, i ritorni `Any` dove la funzione
     promette un tipo preciso e i decoratori che ritornano `Any`;
   - un avviso fa fallire il controllo;
   - un commento di soppressione che non sopprime nulla fa fallire il controllo;
   - le import di `pyarrow` non risolte sono ammesse, perché è un extra opzionale.
3. **Annotazioni obbligatorie con ruff:** su `src/` (generati esclusi) `ruff check .` segnala
   le funzioni e i parametri senza annotazioni (regole `ANN`). Un `Any` esplicito resta
   ammesso (`ANN401` esclusa). `tests/` e `scripts/` restano fuori da `ANN`.
4. **Soppressioni:** in `src/` l'unica forma ammessa è `# ty: ignore[<regola>]`, con la
   regola nominata. Non resta nessun `# type: ignore`, né senza codice, né con un codice di
   mypy, né nella forma `[ty:...]`. Le soppressioni sono l'eccezione: le segnalazioni di oggi
   si chiudono correggendo i tipi.
   - Generici senza parametri: annotazione esplicita (`dict[str, Any]`).
   - Ritorni `Any`: tipo esplicito, `cast` con un commento che lo motiva, oppure controllo
     del tipo dove il valore viene da JSON.
   - Annotazioni `list[...]` ambigue: forma che non si confonde con il metodo `list`.
   - Override di `google_oauth.py`: senza ridefinire l'attributo della classe base.
5. **Pre-commit:** l'hook dei tipi è quello ufficiale di ty (`astral-sh/ty-pre-commit`),
   bloccato alla minore 1.2, senza elenco di dipendenze.
6. **CI:** il job dei tipi esegue `uv run ty check --python-version <v>` in una matrice
   3.12, 3.13, 3.14 e 3.15, come quella degli unit test. Il codice deve passare pulito su
   tutte le versioni, senza soppressioni valide su una versione sola. Dove serve davvero un
   ramo per versione si usa `sys.version_info`.
7. **Versione di ty:** `ty~=1.2.0` nel gruppo dev (cioè `>=1.2.0,<1.3`) e la stessa minore
   nell'hook. Passare a una minore nuova è un cambiamento deliberato, con le correzioni nello
   stesso branch (ADR 0006, decisione 5).
8. **Uscita di mypy:** spariscono la dipendenza di sviluppo, `[tool.mypy]`, l'hook
   `mirrors-mypy` e il job della CI. Non resta nessun controllo mypy.
9. **Transizione:** finché il task che sostituisce il controllo non è fatto, `uv run mypy src`
   resta il controllo bloccante e deve restare verde a ogni task. Le correzioni dei tipi
   devono quindi andare bene a tutti e due gli strumenti finché convivono.
10. **Documenti:** `CLAUDE.md` (comandi, "Code Conventions", "Before Committing", "Stack",
    controlli bloccanti della Configurazione SDD e la regola "Soglie che non scendono", che
    non cita più mypy come stato transitorio), `CONTRIBUTING.md`, `WORKFLOW.md` e
    `docs/development-workflow.md` parlano di ty. `README.md` e `docs/index.md` non citano
    mypy e non cambiano.

## Criteri di accettazione

I criteri sul rigore (da 16-C02 a 16-C08) si dimostrano con unit test che eseguono ty e ruff,
con la configurazione del progetto, su file campione scritti per il test. Così una modifica
futura della configurazione che allenta il rigore fa fallire un test.

| Id | Criterio | Requisiti |
|---|---|---|
| 16-C01 | Sul codice della spec chiusa, `uv run ty check` dalla radice del repository finisce con codice 0 e nessuna segnalazione (né errori né avvisi). Lo stesso comando con `--python-version` 3.12, 3.13, 3.14 e 3.15 finisce con codice 0 e nessuna segnalazione. | RNF-003, RNF-006 |
| 16-C02 | Quando un file controllato con la configurazione del progetto annota un parametro con un generico senza parametri (`dict`), ty finisce con codice diverso da 0 e riporta `missing-type-argument`. | RNF-003 |
| 16-C03 | Quando una funzione annotata con un tipo preciso ritorna un valore `Any`, ty finisce con codice diverso da 0 e riporta `unsound-return`. | RNF-003 |
| 16-C04 | Quando una funzione è decorata con un decoratore che ritorna `Any`, ty finisce con codice diverso da 0 e riporta `dynamic-function-decorator-return`. | RNF-003 |
| 16-C05 | Quando un file produce solo una segnalazione di livello avviso (per esempio `redundant-cast`), ty finisce con codice diverso da 0. | RNF-003, RNF-006 |
| 16-C06 | Quando un file contiene un `# ty: ignore[<regola>]` su una riga senza errori, ty finisce con codice diverso da 0 e riporta il commento inutile. Lo stesso vale per un `# type: ignore` su una riga senza errori. | RNF-003 |
| 16-C07 | Quando una funzione senza annotazioni sta sotto `src/`, `ruff check` con la configurazione del progetto finisce con codice diverso da 0 e riporta una regola `ANN`. Una funzione annotata con un `Any` esplicito sotto `src/` passa. La stessa funzione senza annotazioni sotto `tests/` passa. | RNF-003 |
| 16-C08 | Un errore di tipo in un file sotto `src/pynteracta/models/generated/` non fa fallire ty. Un'import non risolta di un modulo `pyarrow` non fa fallire ty. Lo stesso errore di tipo fuori dai generati fa fallire ty. | RNF-003 |
| 16-C09 | In `src/`, generati esclusi, nessuna riga contiene `type: ignore`. Ogni commento di soppressione ha la forma `# ty: ignore[<regola>]`, con almeno una regola nominata. | RNF-003 |
| 16-C10 | La parola `mypy` non compare in `pyproject.toml`, `.pre-commit-config.yaml` e nei file di `.github/workflows/`. In `uv.lock` nessun pacchetto si chiama `mypy` e nessun pacchetto lo richiede come dipendenza. | RNF-003, RNF-006 |
| 16-C11 | Il gruppo dev di `pyproject.toml` richiede `ty~=1.2.0`. `.pre-commit-config.yaml` ha l'hook `astral-sh/ty-pre-commit` con un `rev` della minore 1.2. Il workflow della CI ha un job che esegue `ty check` con `--python-version` su una matrice che contiene 3.12, 3.13, 3.14 e 3.15. | RNF-003, RNF-006 |
| 16-C12 | Sul codice della spec chiusa, i test unit e contract esistenti all'apertura della spec passano senza modifiche ai loro file, compresi quelli del listener di loopback (RF-026a). La copertura totale non scende sotto la linea di partenza (96,81 %). | RNF-006, RF-026a |
| 16-C13 | Le stringhe `mypy src` e `mypy --strict` non compaiono in `CLAUDE.md`, `CONTRIBUTING.md`, `WORKFLOW.md` e nei file di `docs/`; `uv run mkdocs build --strict` finisce senza errori. | RNF-006 |

## Casi limite

- ty non è installato nell'ambiente di sviluppo: è nel gruppo dev, quindi `uv sync` lo
  installa. I test di 16-C02…16-C08 falliscono invece di essere saltati, perché il rigore
  deve essere dimostrato (16-C02…16-C08).
- Una versione della matrice segnala qualcosa che le altre non segnalano: il job di quella
  versione fallisce. Si corregge con codice valido per tutte, o con `sys.version_info`, mai
  con una soppressione che sulle altre versioni risulterebbe inutile (16-C01, 16-C06).
- Una minore nuova di ty (1.3) esce con regole nuove: non entra da sola, perché la versione è
  bloccata (16-C11).
- `pyarrow` non è installato (pre-commit senza extra, ambiente minimo): le import non risolte
  di `pyarrow` non fanno fallire il controllo (16-C08).
- Un modulo generato viene rigenerato con errori di tipo: non fa fallire il controllo
  (16-C08).
- Durante la transizione una correzione accettata da ty ma rifiutata da mypy, o il contrario:
  finché il task di sostituzione non è fatto, il controllo bloccante resta mypy, e la
  correzione va bene a tutti e due (Comportamento, punto 9; 16-C12).
- Il listener di loopback del login Google dopo la correzione dell'override: risponde come
  prima al redirect, a `/favicon.ico` e allo `state` sbagliato (16-C12).
- Un commento `# ty: ignore` senza regola nominata: non è ammesso (16-C09).

## Dati personali e segreti

Nessun dato personale passa in quest'ambito. I file campione dei test sono codice sintetico,
senza credenziali. Le correzioni non toccano la redazione dei segreti nei log: i test che la
proteggono restano invariati (16-C12).

## Requisiti nuovi

Nessun requisito nuovo. RNF-003 e RNF-006 si precisano nel task di chiusura, come riconfermato
dal maintainer il 2026-12-03:

- RNF-003: si toglie "La sostituzione di `mypy --strict` con ty è decisa e da realizzare: fino
  alla chiusura della spec che la realizza resta `mypy --strict`". Si aggiunge che i tipi sono
  verificati sulla versione minima (3.12) in locale e su tutte le versioni supportate in CI.
- RNF-006: la verifica dei tipi gira in CI su 3.12–3.15, e gli unit test su 3.12–3.15 (oggi il
  testo dice "3.12 e 3.13", mentre la matrice della CI va da 3.12 a 3.15).
- Storia del documento: una riga per la spec 16.

## Fuori ambito

- `tests/` e `scripts/` sotto ty, e `tests/` e `scripts/` sotto `ANN`: restano fuori, come
  decide l'ADR 0006. Eventualmente in una spec futura, con una riga di backlog in `ROADMAP.md`
  aggiunta alla chiusura.
- Passare a minori di ty successive alla 1.2.
- pyright o basedpyright.
- Qualunque cambiamento di comportamento della libreria, della CLI o del server MCP.
- Un controllo mypy informativo per chi usa la libreria con mypy (escluso dall'ADR 0006).
- Rigenerazione dei modelli: il swagger pinnato non cambia.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Le 41 `missing-type-argument` si chiudono con l'annotazione esplicita (`dict[str, Any]`), e i 40 `# type: ignore[type-arg]` spariscono | Convertirli in `# ty: ignore[missing-type-argument]` | Il tipo si può scrivere: una soppressione nasconderebbe solo un'annotazione mancante |
| Le 12 `unsound-return` si chiudono correggendo il codice (tipo esplicito, `cast` motivato, controllo del tipo sui valori da JSON) | `# ty: ignore[unsound-return]`; scelta caso per caso | Ogni soppressione lascia un `Any` che passa per un tipo preciso, cioè proprio ciò che la regola deve impedire |
| In `src/` è ammessa solo `# ty: ignore[<regola>]`, e nessun `# type: ignore` | Ammettere anche `# type: ignore[ty:<regola>]` | Una forma sola si controlla con un test (16-C09); la regola nominata dice cosa si sta zittendo |
| L'override di `google_oauth.py` si corregge senza cambiare comportamento; commit `refactor` | Trattarlo come fix (`fix:`, patch 0.19.1) | Il codice funziona: ty segnala un tipo che si potrebbe violare, non un difetto visibile (RF-026a invariato) |
| Tutta la configurazione di ty sta nel file di progetto; il comando bloccante è `uv run ty check` | Una parte delle opzioni sulla riga di comando | CI, pre-commit ed editor (LSP) leggono la stessa configurazione |
| La configurazione assume Python 3.12; la CI gira in matrice 3.12–3.15 con `--python-version` | Solo 3.12 anche in CI; nessuna versione in configurazione | Il locale controlla il minimo supportato con un risultato stabile; la matrice prende ciò che cambia nelle versioni nuove, come fanno gli unit test |
| Il codice deve passare pulito su tutte le versioni della matrice, con `sys.version_info` dove serve | Job non bloccanti oltre il minimo | Un job non bloccante sarebbe un controllo informativo, che l'ADR esclude; una soppressione per versione risulterebbe inutile sulle altre |
| Commit `refactor:`, `build:`, `ci:` e `docs:`; nessuna versione nuova; la riga M40 in `ROADMAP.md` senza numero di versione | Un `fix:` che produce la 0.19.1 | Chi usa la libreria non vede nulla di nuovo; il lavoro esce con la prossima minore |
| Il rigore si dimostra con unit test che eseguono ty e ruff su file campione con la configurazione del progetto | Verifica manuale in `verifica.md` | Un test protegge dalle modifiche future di `[tool.ty]` e da una minore nuova di ty |
| L'uscita di mypy e il blocco della versione di ty si dimostrano con un unit test sui file di configurazione | Grep manuale alla verifica | Lo stesso motivo: una regressione fa fallire un test |
| `tests/` resta fuori da ty; RNF-006 si allinea a 3.12–3.15 anche per gli unit test | Lasciare RNF-006 com'è | RNF-006 si riscrive comunque in questa spec: la frase sulle versioni è sbagliata già oggi |
| 16-C10 vieta in `uv.lock` il pacchetto `mypy`, non la parola (decisione del maintainer del 2026-12-05, durante T08) | Togliere `uv.lock` dal criterio; la parola vietata anche nel lock, come scritto all'approvazione | `mypy-extensions` resta nel lock come dipendenza di black, che arriva con `datamodel-code-generator` del gruppo dev: con la parola vietata il criterio non si potrebbe soddisfare. Il pacchetto `mypy` invece esce dal lock |
| ty 1.2 al posto di 1.1, con il vincolo `ty~=1.2.0` e l'hook a `v1.2.0` (decisione del maintainer del 2026-12-05, durante T02) | `ty~=1.1.0`, che blocca la 1.1; `ty~=1.1` come scritto all'approvazione | Per PEP 440 `~=1.1` vuol dire `>=1.1,<2` e non blocca la minore: `uv add` ha preso la 1.2.0, uscita il 2026-12-04. Sul codice di oggi la 1.2.0 dà le stesse 71 segnalazioni della 1.1.0. È il passaggio deliberato a una minore nuova previsto da ADR 0006 (decisione 5), che resta invariato; la forma `~=X.Y.0` è quella che blocca davvero la minore |

## Verifica manuale

- 16-C01, matrice in CI: i test locali eseguono ty con le quattro versioni, e il test di
  16-C11 controlla che il job della CI esista con la matrice. Che il job giri davvero verde
  su GitHub Actions si vede solo sulla pull request: `verifica` lo riporta con il link alla
  run.
- Velocità (meno di un secondo): non è un criterio, perché dipende dalla macchina. `verifica`
  riporta il tempo misurato, per confronto con i 13 s di mypy.

## Domande aperte

Nessuna.
