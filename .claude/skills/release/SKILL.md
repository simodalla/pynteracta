---
name: release
description: Cut a pynteracta release — phase RELEASE of WORKFLOW.md, after the version's specs are verified (/sddpa:verifica) and merged to main. Flips the ROADMAP row(s) to ✅ Shipped (or adds the row of a maintenance patch), then drives the version bump + tag with python-semantic-release (Option A) and regenerates the CHANGELOG with git-cliff. Works on main or, from an isolated worktree, on a feature_release_* branch pushed to main. Use when finishing/shipping a version ("rilascia vX.Y", "rilascia la X.Y.Z", "chiudi il minor", "release vX.Y.0", "taglia la release"). Never pushes or publishes without an explicit request. Not for planning or implementing (that is the /sddpa:* cycle).
---

# release — taglia la versione (fase RELEASE)

Automatizza la fase **RELEASE** di [`WORKFLOW.md`](../../../WORKFLOW.md) per `pynteracta`. È la
**sola operazione che committa su `main`**: la disciplina dei branch (regola STOP di `CLAUDE.md`,
sezione 5 del metodo `sddpa`) vale per il lavoro delle spec; i commit di release atterrano su `main`
dopo il merge. L'hook `PreToolUse` avvisa che sei su `main` quando modifichi `ROADMAP.md`: qui è
atteso.

In una sessione di Claude Code in un worktree isolato il checkout principale (quello su `main`) non
si modifica: l'app blocca le modifiche fuori dal worktree. La release allora si prepara nel
worktree, su un branch `feature_release_<x_y_z>` creato da `origin/main`: semantic-release lo
accetta perché `[tool.semantic_release.branches.main]` ha `match = "(main|feature_.*)"`. I commit
arrivano su `main` al push (passo 4), che è un fast-forward.

## Posizione nel metodo

Dall'adozione del metodo `sddpa` (CLAUDE.md, "Metodo") le fasi PLAN → LOG sono svolte dal ciclo
`/sddpa:*`. In particolare:

- la spec è una cartella `specs/<nn>-<nome>/` con `spec.md`, `plan.md`, `tasks.md`, `verifica.md`;
- `/sddpa:verifica` chiude la spec (`Stato: chiusa` in `spec.md`), scrive la sezione `M<n>` in
  `PROGRESS.md` e propone il merge `--no-ff` su `main`. **Il congelamento della spec è quello**: la
  release non tocca più le intestazioni delle spec;
- una versione può raccogliere **più spec** (es. 0.10.0 = spec 01 + 02, M27–M28): la riga di
  `ROADMAP.md` le elenca tutte nella colonna Spec.

Questa skill fa solo ciò che resta: ROADMAP → ✅, bump + tag, CHANGELOG.

## Modello di release — Opzione A (guida semantic-release)

La versione del pacchetto è **dinamica**: hatchling legge `__version__` da
`src/pynteracta/__init__.py` (`[tool.hatch.version]`). Chi possiede cosa:

| Cosa | Chi | Note |
|---|---|---|
| Numero di versione + tag git + bump di `__version__` | **python-semantic-release** | Calcolato dai Conventional Commits dall'ultimo tag. `tag_format = "v{version}"`, `major_on_zero = false`, `allow_zero_version = true`. |
| `CHANGELOG.md` | **git-cliff** | Per CLAUDE.md. semantic-release gira con `--no-changelog` così i due non si pestano. |
| Riga/e di ROADMAP | **questa skill** (un commit `docs:`) | Solo `ROADMAP.md`. |

> **Invariante:** tra una release e l'altra `__version__` è uguale all'ultimo tag. semantic-release
> lo ristabilisce a ogni release. Se è andato fuori sincrono, riallinealo prima con un commit
> `chore:`; mai far uscire una build con versione vecchia.

## Pre-flight (abortisci se uno fallisce: riporta, non forzare)

1. **Merge fatto.** I branch delle spec della versione sono già uniti su `main` (`git log main`
   mostra i merge `--no-ff`). Questa skill **non** fa merge.
2. **Su main, o su un branch di release uguale a `origin/main`.** `git branch --show-current` è
   `main`, oppure, in un worktree, `feature_release_<x_y_z>` creato con
   `git fetch origin && git checkout -b feature_release_<x_y_z> origin/main`. Su un branch che non
   corrisponde a `(main|feature_.*)` semantic-release risponde "isn't in any release groups" e non
   fa nulla.
3. **Albero pulito.** `git status --porcelain` vuoto. Se sporco, fermati: mai trascinare modifiche
   estranee nella release.
4. **Spec chiuse.** Per ogni spec elencata nella riga ⏳ di ROADMAP, `spec.md` ha `Stato: chiusa`
   ed esiste `verifica.md` senza problemi aperti. Se una spec è `approvata` o `bozza`, fermati:
   serve prima `/sddpa:verifica <nn>`. Se non c'è nessuna riga ⏳ (patch di manutenzione, o lavoro
   con una riga `—` "ships with the next version"), le spec da controllare sono quelle delle righe
   `—` non ancora rilasciate; la riga della versione la aggiunge il passo 1.
5. **Loggato.** `PROGRESS.md` ha la sezione `M<n>` di **ogni** milestone della riga (le scrive
   `verifica`). Se manca, fermati.
6. **Gate verde.** I controlli bloccanti e quelli di verifica della "Configurazione SDD" di CLAUDE.md:
   ```bash
   uv run ruff check . && uv run ruff format --check . && uv run ty check \
     && uv run pytest -m "not integration and not contract" --cov --cov-fail-under=85 \
     && uv run pytest -m contract \
     && uv run python scripts/docs_site.py build && uv run pre-commit run --all-files
   ```
7. **Invariante di versione.** `__version__` in `src/pynteracta/__init__.py` è uguale all'ultimo
   tag (`git describe --tags --abbrev=0`). Se no, riallinea con un commit `chore:` prima.
8. **Nessuna release precedente lasciata aperta.** Nessun'altra riga ⏳ in ROADMAP il cui tag esiste
   già (`git tag`). Se c'è, chiudila con un commit `docs:` separato prima di procedere.

## Azioni

Calcola la **prossima versione** per prima cosa, mai a occhio:

```bash
uv run semantic-release --noop version --print   # stampa la versione calcolata, senza effetti
```

Usa quel `vX.Y.Z` e la **data di oggi** (YYYY-MM-DD) qui sotto.

Il parser `conventional` fa salire la versione solo con `feat`, `fix` o `perf` (o un
`BREAKING CHANGE`). Se dall'ultimo tag ci sono solo `build`, `chore`, `ci`, `docs`, `refactor`,
`test`, semantic-release non calcola nessuna versione nuova: dillo al maintainer. Solo se chiede
esplicitamente una patch (es. "rilascia la 0.19.2" dopo ty e gli aggiornamenti delle dipendenze)
aggiungi `--patch`, qui e al passo 2, e controlla che stampi la versione chiesta.

### 1. Commit documentale: ROADMAP → ✅ (un solo file)

- Nella tabella **Versions** di [`ROADMAP.md`](../../../ROADMAP.md) cambia solo la cella Status
  della riga di questa versione: `⏳ In progress` → `✅ Shipped <oggi>`. Nessun'altra riga.
- Se la versione non ha una riga ⏳ (patch di manutenzione), aggiungila sotto l'ultima, in inglese
  come le altre: `| **X.Y.Z** | Maintenance patch: … No user-visible change | — | ✅ Shipped <oggi> | <spec> |`,
  citando le righe `—` che porta con sé (es. 0.19.2 con la spec 16, ty). Il testo lo concordi col
  maintainer. Le righe `—` restano come sono.
- Aggiorna, se serve, la nota sotto la tabella ("last used: M<n>").
- **Non toccare** `specs/`: le spec sono già chiuse da `verifica` e non si modificano.
- Commit su `main` (o sul branch di release), con il solo file indicato (percorso esplicito, mai
  `git add -A`):
  ```
  docs: release vX.Y.Z, riga di ROADMAP a shipped
  ```
  seguito dalla riga `Co-Authored-By` prevista dall'ambiente.

### 2. Bump + tag (semantic-release)

```bash
SKIP=conventional-pre-commit uv run semantic-release version --no-changelog --no-push --no-vcs-release --skip-build
```

- `SKIP=conventional-pre-commit` → il messaggio del commit di versione è il solo numero (`X.Y.Z`),
  che l'hook `commit-msg` rifiuta se gli hook di pre-commit sono installati nel clone. Si salta
  solo quell'hook e solo per questo comando: gli altri girano, e i commit dei passi 1 e 3 passano
  da tutti. Mai `--no-verify`.
- `--no-changelog` → `CHANGELOG.md` è di git-cliff (passo 3), non di semantic-release.
- `--no-push --no-vcs-release` → **niente esce dalla macchina**; il push è un passo separato.
- `--skip-build` → la wheel la costruisce la CI.

Bumpa `__version__`, crea il proprio commit di versione (messaggio `X.Y.Z`) e il tag annotato
`vX.Y.Z`. Verifica con `git show --stat HEAD` e `git tag --points-at HEAD`.

Se il comando fallisce con "Failed to commit changes", un hook ha bloccato il commit: il tag non
c'è, ma `__version__` resta modificato e in stage. Ripristinalo con
`git restore --staged --worktree src/pynteracta/__init__.py`, leggi quale hook è fallito e
fermati se non è quello dei messaggi.

### 3. CHANGELOG (git-cliff)

Rigenera e committa a parte, mai a mano:

```bash
uv run git-cliff --tag vX.Y.Z -o CHANGELOG.md
git commit -m "docs: aggiornamento del CHANGELOG per vX.Y.Z" CHANGELOG.md
```

L'avviso "There is already a tag (vX.Y.Z)" è atteso. git-cliff può anche spostare sotto la
versione precedente commit che stanno vicino al tag nell'ordine della storia (con la 0.19.2 è
successo a quattro commit della spec 16 sotto la 0.19.1): è il suo risultato, non si corregge a mano.

(Il changelog è stato a volte rigenerato a **lotti** per più versioni: se è l'intento, dillo e
fai un commit solo.)

### 4. Consegna

Riporta lo SHA del commit documentale, il commit di versione + tag di semantic-release e il commit
del changelog. **Non fare push e non creare release remote** senza richiesta esplicita; su richiesta:

```bash
git fetch origin && git merge-base --is-ancestor origin/main HEAD   # main non è andato avanti
git push origin main --follow-tags                                  # da main
git push origin feature_release_<x_y_z>:main --follow-tags          # dal branch di release
```

Il tag è annotato, quindi `--follow-tags` lo porta con sé; se non compare su `origin`, pushalo a
parte con `git push origin vX.Y.Z`.

Il push del tag avvia `release.yml` (build, poi GitHub Release e PyPI con trusted publishing).
Verifica che entrambi siano atterrati prima di annunciare la versione:

- run: `gh run list --workflow release.yml --limit 1`, poi aspetta che `gh run view <id> --json
  status` dica `completed` e leggi l'esito dei job. `gh run watch --exit-status` può uscire prima
  della fine mentre i job di pubblicazione sono ancora in corso: non fidarti del suo codice d'uscita;
- GitHub Release: `gh release view vX.Y.Z` con wheel e sdist tra gli asset;
- PyPI: `https://pypi.org/pypi/pynteracta/X.Y.Z/json`. La pagina generale
  (`/pypi/pynteracta/json`) può mostrare per qualche minuto la versione precedente per la cache.

Poi:

- dal branch di release: riallinea il checkout principale con
  `git -C <checkout principale> pull --ff-only origin main` e cancella il branch;
- lo specchio GitLab si aggiorna con `scripts/mirror_to_gitlab.sh` dal checkout principale. Lo
  lancia il maintainer dal proprio terminale: l'host GitLab è interno e la sandbox dei comandi di
  Claude non ne risolve il nome.

## Guardrail

- Il commit documentale = **esattamente un file** (`ROADMAP.md`). Il bump è il commit separato di
  semantic-release: mai fonderli.
- Mai `semantic-release version` senza `--no-push --no-vcs-release` se non su richiesta di
  pubblicare: il comportamento di default pusha e crea la release remota.
- Mai modificare a mano `CHANGELOG.md`; mai modificare una spec chiusa o una spec in `specs/legacy/`.
- Commit su `main` (o sul branch di release che vi arriva in fast-forward) solo per i commit di
  release; tutto il resto su branch.
- Mai `--patch`, `--minor` o `--major` di propria iniziativa: solo se il maintainer chiede quella
  versione.
- Messaggi di commit: Conventional Commits con descrizione in italiano (deroga della
  Configurazione SDD).
