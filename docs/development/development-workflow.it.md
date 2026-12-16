# Flusso di sviluppo { #development-workflow }

Questa pagina descrive come `pynteracta` viene pianificato, versionato e documentato man mano che
evolve. È la sintesi del processo del progetto pensata per chi legge; la versione completa e di
riferimento sta in
[`WORKFLOW.md`](https://github.com/simodalla/pynteracta/blob/main/WORKFLOW.md)
nella radice del repository.

!!! info "Stato e destinatari"
    `pynteracta` è pre-1.0 e oggi è pensato per **uso interno e automazioni**. L'obiettivo a breve
    termine è **completare la superficie in lettura (GET)** dell'API di Interacta, un gruppo di
    endpoint per ogni release minore, prima di affrontare le operazioni di scrittura, un client
    asincrono o una 1.0 con semver rigoroso.

## Documenti di pianificazione { #planning-documents }

Il progetto tiene in file distinti la *storia*, i *piani futuri*, il *registro dei lavori* e il
*changelog*:

| Documento | Che cos'è |
|---|---|
| **ROADMAP** (`ROADMAP.md`) | Indice vivo: la tabella delle versioni, la politica di versionamento, l'inventario completo della superficie in lettura e il backlog rimandato. Il punto di partenza per sapere "cosa viene dopo". |
| **Spec** (`specs/vX.Y-*.md`) | Una spec per versione, con endpoint, consegne, criteri di accettazione e domande aperte, scritta *prima* del lavoro e **congelata** quando la versione esce. |
| **Spec delle fondamenta** (`specs/legacy/v0.1-foundation.md`) | Il progetto storico, congelato, delle fondamenta uscite come v0.1.0. |
| **Registro dei lavori** (`PROGRESS.md`) | Registro in sola aggiunta di ciò che è stato fatto davvero, delle decisioni prese e dei lavori rimasti in sospeso. La *Version map* in cima riconcilia i numeri delle milestone con i tag rilasciati. |
| **Changelog** (`CHANGELOG.md`) | Rivolto agli utenti, generato da `git-cliff`. |

**Dove guardare:**

- *Cosa è disponibile oggi?* → `CHANGELOG.md` e l'ultima riga rilasciata di `ROADMAP.md`.
- *Cosa arriva dopo?* → `ROADMAP.md` + il file attivo in `specs/`.
- *Come è stato costruito qualcosa, e perché?* → `PROGRESS.md`.

## Integrazione continua { #continuous-integration }

Il progetto è ospitato su [GitHub](https://github.com/simodalla/pynteracta). Ogni push e ogni pull
request eseguono il lint, il controllo rigoroso dei tipi, la matrice dei test unitari (da Python
3.12 a 3.15) con la soglia di copertura dell'85%, i test di contratto, la build della
distribuzione e una build rigorosa della documentazione. I merge su `main` pubblicano questo sito
su GitHub Pages; il push di un tag `v*` costruisce la distribuzione una sola volta e la pubblica
sia come release su GitHub (con wheel e sdist allegati) sia su
[PyPI](https://pypi.org/project/pynteracta/) tramite trusted publishing (OIDC, senza alcun token
API salvato nel repository).

## Politica di versionamento { #versioning-policy }

- **Pre-1.0, semver tollerante.** Ogni funzione è un incremento **minore**; anche le modifiche
  incompatibili incrementano la minore fino alla 1.0.
- **Cadenza:** un gruppo coerente di endpoint (in lettura o in scrittura) per ogni release minore.
  Vedi `ROADMAP.md` per l'obiettivo corrente e il backlog.
- La **1.0 con semver rigoroso** è rimandata a quando la superficie sarà completa e l'API sarà
  rimasta stabile per un po'. La pubblicazione su PyPI *non* dipende da questo: le release sono
  pubblicate dalla v0.9.4 in poi, e il segnale di stabilità è dato da
  `Development Status :: 3 - Alpha`.
- Le versioni sono calcolate dai [Conventional Commits](https://www.conventionalcommits.org/) da
  `python-semantic-release`; il changelog è generato da `git-cliff`.

## Il flusso per versione { #the-per-version-workflow }

1. **Pianificazione**: scegli l'ambito successivo dalla roadmap e scrivi un nuovo
   `specs/vX.Y-<slug>.md` (endpoint e DTO, consegne, criteri di accettazione, domande aperte).
   Aggiungi una riga alla tabella della roadmap con il collegamento alla spec.
2. **Branch**: crea un branch dedicato (`feature_<slug>` / `m<n>_<slug>` / `bugfix_<slug>`).
   Non lavorare mai su `main`.
3. **Implementazione**: modello facade → metodo della risorsa (argomenti espliciti più una
   escape hatch `*_raw`) → comando della CLI → test (unitari + di contratto + una fixture JSON) →
   documentazione. Fai i commit con i Conventional Commits.
4. **Controlli**: `ruff check .`, `ruff format --check .`, `ty check` e
   `pytest --cov --cov-fail-under=85` devono passare tutti. Gli stessi controlli girano su ogni
   pull request attraverso [GitHub Actions](https://github.com/simodalla/pynteracta/actions), dove
   `ty check` gira una volta per ogni versione di Python supportata (da 3.12 a 3.15). L'hook
   pre-commit di ty gira attraverso `uv check`, che risincronizza `.venv` dal lockfile: se lavori
   con degli extra installati, ripristinali con `uv sync --all-extras`.
5. **Registro**: aggiungi una sezione della milestone a `PROGRESS.md` (Done / Decisions /
   Follow-ups) e registra le risposte alle domande aperte della spec.
6. **Release**: merge su `main`; `semantic-release` crea il tag e `git-cliff` aggiorna il
   changelog. Il push del tag avvia il workflow di release, che costruisce wheel e sdist e li
   allega alla release su GitHub. Segna la versione con ✅ nella roadmap e congela la sua spec.

## Aggiungere un nuovo endpoint { #adding-a-new-endpoint }

Rigenera i modelli (solo se lo snapshot dello swagger è cambiato) → scrivi o estendi il modello di
facade (`extra="ignore"`, con `.raw` come escape hatch documentata) → aggiungi il metodo della
risorsa (argomenti espliciti, più una variante `*_raw` per chi ha già un DTO costruito) → aggiungi
test unitari e di contratto più una fixture JSON → esponilo nella CLI attraverso `render_output`,
così `--output`, `--full`, `--fields`, `--web-url` e `--export` si combinano da soli → aggiorna
la pagina del comando in `docs/usage/cli/`, con la sua riga nell'indice, e le pagine
`docs/api/*.md` interessate. La ricetta completa è in `CONTRIBUTING.md`.
