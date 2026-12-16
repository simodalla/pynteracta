# Global options and output

Options that work with every command: which tenant and profile to use, how to show the result and
how to save it to a file.

## Examples

### The same data as a table or as JSON

The table is for reading; JSON is for scripts and other programs.

```bash
pynteracta communities list
```

```text
         Communities
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id ┃ name                  ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━━━┩
│ 79 │ Safety and procedures │
│ 85 │ Company news          │
└────┴───────────────────────┘
```

```bash
pynteracta communities list --output json
```

```text
[
  {
    "id": 79,
    "name": "Safety and procedures"
  },
  {
    "id": 85,
    "name": "Company news"
  }
]
```

### Only the columns you need

`--fields` takes the names of the API fields, in camelCase. To see all the names available for a
command, run it once with `--full`.

```bash
pynteracta posts list --community 79 --fields id,title,commentsCount
```

```text
                Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ commentsCount ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │ 0             │
│ 21275 │ Evacuation drill: results │ 4             │
│ 21269 │ Safety procedures Q4      │ 2             │
└───────┴───────────────────────────┴───────────────┘
```

### Save the result to a spreadsheet

With `--export` the file extension decides the format. `.csv` opens in Excel and Google Sheets.

```bash
pynteracta posts list --community 79 --all --fields id,title,commentsCount --export posts.csv
```

```text
Wrote 3 records to posts.csv (csv)
```

```bash
cat posts.csv
```

```text
id,title,commentsCount
21281,New badge rules,0
21275,Evacuation drill: results,4
21269,Safety procedures Q4,2
```

### Use another profile for one command

Global options go **before** the command. This reads from the `staging` profile without changing
the current one:

```bash
pynteracta --profile staging communities list
```

## Global options

```
pynteracta [OPTIONS] COMMAND [ARGS]...

Options:
  --version, -V                Print the pynteracta version and exit
  --profile TEXT               Profile name from config file
  --config-file PATH           Override config file path
  --base-url TEXT              Interacta tenant URL
  --base-path TEXT             URL base path (default: /portal)
  --api-version INTEGER        API version (default: 2)
  --service-account-key PATH   Path to service-account key JSON
  --token-cache TEXT           Token cache backend: file or memory (validated, exit 2 otherwise)
  --token-cache-dir PATH       Override token cache directory
  --timeout FLOAT              HTTP timeout in seconds
  --output [table|json|yaml]   Output format (default: table)
  --log-level TEXT             DEBUG, INFO, WARNING or ERROR (default: profile/env value, else INFO)
  --no-color                   Disable rich color output
  --quiet                      Suppress non-essential output
  --audit-log                  Enable API call audit logging
  --audit-log-file PATH        Path for rotating JSON-lines audit log file
  --audit-bodies               Include request/response bodies in audit log
  --audit-raw                  Bypass redaction (unsafe — never use in production)
  --audit-max-bytes INTEGER    Max bytes per audit log file before rotation (default: 10000000)
  --audit-backups INTEGER      Number of rotated audit log files to keep (default: 5)
```

See [Audit Logging](../logging.md) for full details on redaction guarantees, file format, and security considerations.

## Output format

`--output` controls the rendering format. It can be placed either **before** the command path
(global position) or **after** a data-emitting command (per-command position). The short form
`-o` exists **only** in the per-command position. When both are supplied the command-level value
wins.

```bash
# Global position (before the command path)
pynteracta --output json communities list

# Per-command position (after the command name)
pynteracta communities details 79 --output json

# Short flag works too
pynteracta communities details 79 -o yaml
```

Every data-emitting command (`auth whoami`, `auth status` and all sub-commands of `users`, `posts`,
`communities`, `catalogs`, `attachments`, `tasks`, `groups`, `hashtags`, `admin-manage`) accepts
`--output` / `-o` directly, together with `--full`, `--fields`, `--export` and `--export-format`.
Configuration meta-commands (`config set`, `config get`, etc.) do not; use the global form if you
need to control their output format.

## `--full` — emit all DTO fields

`--full` is a **per-command** flag available on all data-emitting commands (written after the
command, like `--web-url`). It dumps the complete field set of the underlying API DTO using
`model_dump(by_alias=True, mode="json", exclude_none=True)` — API-native camelCase keys, nested
structure preserved, null/absent fields omitted.

```bash
pynteracta users list --full --output json
pynteracta posts get 21269 --full
pynteracta communities list --full --output yaml
```

With `--output table`, `--full` switches to a **vertical per-record layout**: each record is
printed as its own key/value table (Field | Value), records visually separated. Nested values
are rendered as compact JSON inside the cell.

## `--fields <csv>` — emit selected fields

`--fields` is a **per-command** flag accepting a comma-separated list of field names in
camelCase (the keys of the full dump). Dotted paths are supported for nested values
(e.g. `attachments.0.name`, `customData.123`).

```bash
pynteracta users list --fields id,firstName,contactEmail
pynteracta posts get 21269 --output json --fields id,title,communityId
```

- **Null handling**: fields requested via `--fields` are always present in the output, even if
  their value is null (rendered as empty string in table, `null` in JSON/YAML).
- **Unknown field**: if a requested top-level field does not exist in the full dump, the command
  exits with code 2 (`EXIT_CONFIG`) and prints a message listing valid top-level keys.

## Mutual exclusion

`--full` and `--fields` cannot be used together. Providing both exits with code 2 (`EXIT_CONFIG`)
and an explanatory message.

## Interaction with `--output` and `--web-url`

`--full` / `--fields` compose with `--output` and `--web-url`:

| flags | `--output table` | `--output json/yaml` |
|-------|------------------|----------------------|
| neither | curated columns (default) | curated dict/list |
| `--full` | vertical per-record layout | complete nested dump |
| `--fields a,b` | narrow table (selected columns) | object(s) with selected keys |

When `--web-url` is set the computed URL is appended as an extra field, `web_url`. With `--fields`
you also have to name it: `--web-url --fields id,title,web_url`.

## `--export PATH` — write output to a file

`--export` is a **per-command** flag available on all data-emitting commands. It writes the
resolved data to an external file instead of printing it to the console. A one-line summary is
printed to stdout (`Wrote N records to <path> (<format>)`), suppressed by `--quiet`.

```bash
pynteracta posts list --community 79 --export posts.json
pynteracta users list --full --export users.csv
pynteracta posts get 21269 --export post.yaml
```

**Format inference** — the format is inferred from the file extension:

| Extension | Format |
|-----------|--------|
| `.csv` | CSV |
| `.json` | JSON |
| `.yaml`, `.yml` | YAML |
| `.parquet` | Parquet |

If the extension is unknown or absent use `--export-format` to specify the format explicitly:

```bash
pynteracta posts list --community 79 --export data.out --export-format csv
```

Providing an unknown extension without `--export-format` exits with code 2 (`EXIT_CONFIG`).
Providing an unknown `--export-format` value also exits with code 2. `--export-format` without
`--export` is silently ignored.

**Composition with `--full` / `--fields` / `--web-url`** — export honours all three flags with
the same semantics as console output. The file content is always driven by the export format;
`--output` does not affect the file (it controls console rendering only, and when `--export` is
set the data is not rendered to the console at all).

**Single vs list shape** — single-object commands (e.g. `posts get`, `users me`) export exactly
one record. For JSON and YAML the file contains a single object (not wrapped in an array). List
commands (e.g. `posts list`, `users list`) always export an array.

**CSV / Parquet specifics** — both formats are always row-oriented (single-object → header + 1
row). Column set = ordered union of all record keys (first-seen order). Nested values (dicts /
lists) are serialised as compact JSON strings in the cell. Missing keys in a given row → empty
cell. `None` → empty string (CSV) or `null` (Parquet).

**File creation** — existing files are overwritten (shell-redirect semantics). Missing parent
directories are created automatically.

## `--export-format {csv,json,yaml,parquet}` — explicit format override

Optional per-command flag to override the format inferred from the file extension. See
`--export` above for the full rules.
