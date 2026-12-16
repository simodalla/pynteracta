# Files and attachments

List the attachments of a post, look at one, and upload files.

## Examples

### See the attachments of a post

```bash
pynteracta attachments list --post 21269
```

```text
                  Attachments (post 21269)
┏━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━┓
┃ id   ┃ name           ┃ content_mime_type ┃ size   ┃ type ┃
┡━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━┩
│ 9466 │ report.pdf     │ application/pdf   │ 204800 │ 1    │
│ 9470 │ floor-plan.png │ image/png         │ 512000 │ 1    │
└──────┴────────────────┴───────────────────┴────────┴──────┘
```

### Attach a file and remove an old one

To attach a file to an existing post you do not need `attachments upload`: the
[`posts edit-attachments`](posts-write.md#posts-edit-attachments-post_id) command uploads and
attaches in one go.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf --remove 9470
```

```text
Attachments of post 21269 updated
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value            ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ post_id     │ 21269            │
│ added       │ 9481 minutes.pdf │
│ updated     │                  │
│ removed_ids │ 9470             │
└─────────────┴──────────────────┘
```

### Replace a file with a new version

`9466` is the id of the attachment, from the list above: it stays the same.

```bash
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf
```

```text
 Attachments of post 21269 updated
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value              ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ post_id     │ 21269              │
│ added       │                    │
│ updated     │ 9466 report-v2.pdf │
│ removed_ids │                    │
└─────────────┴────────────────────┘
```

### Get the download links

The links are temporary and are not in the default table:

```bash
pynteracta attachments list --post 21269 --fields name,temporaryContentDownloadLink --output json
```

## How the attachment commands work

Retrieve attachment metadata, single attachment detail, and visibility checks.

> **Resource grouping note:** All three attachment endpoints live under the
> `attachments` CLI group even though `attachments get` calls an API path under
> `communication/posts/data/attachment-detail-by-id/{id}`.  The URL prefix is a server-side
> implementation detail; the resource group is `attachments`.

> **`--web-url` is intentionally absent:** Bare attachments have no canonical
> deep-link URL in the Interacta web app.  `--output`, `--full`, `--fields`, and `--export`
> all compose as usual.

> **Default table = metadata only:** The default table shows `id`, `name`,
> `content_mime_type`, `size`, and `type` (use the camelCase `contentMimeType` with `--fields`).  Short-lived `temporaryContent*Link` download and
> preview URLs are exposed only via `--full` or `--fields`, in every output format.

## `attachments list`

List all attachments for a given post.

```bash
pynteracta attachments list --post 21269
pynteracta attachments list --post 21269 --all --page-size 50
pynteracta attachments list --post 21269 --output json --full
pynteracta attachments list --post 21269 --type 1 --mime-category multimedia
pynteracta attachments list --post 21269 --order-by name --order-asc
```

Filter options:

| Flag | Description |
|---|---|
| `--type INT` | Filter by attachment type (1=STORAGE, 2=DRIVE). Repeatable. |
| `--entity-type INT` | Filter by entity type (1=POST, 2=TASK, 3=COMMENT, 4=POST_FILE_PICKER, 5=SCREEN_FILE_PICKER). Repeatable. |
| `--mime-type TEXT` | Filter by MIME type string. Repeatable. |
| `--mime-category TEXT` | Filter by MIME category: `multimedia` or `other`. |
| `--order-by TEXT` | Sort field: `name`, `mimeType`, `size`, `creatorUserId`, `creationTimestamp`, `entityType`. |
| `--order-desc / --order-asc` | Sort direction (default: descending). |

Niche filters (`aiSupportedFilter`, `postFilePickerFieldId`, `wfScreenFilePickerFieldId`,
`language`) are not surfaced as CLI flags; use the Python API `list_for_post_raw(req)` for
those.

## `attachments get ATTACHMENT_ID`

Fetch a single attachment by ID.

```bash
pynteracta attachments get 3001
pynteracta attachments get 3001 --output json --full
```

The response includes the parent post's basic info (`post_id` in the curated table).
Temporary content links are shown with `--full` or `--fields`.

## `attachments check-visibility ATTACHMENT_ID...`

Check which of the supplied attachment IDs are visible to the current principal.

```bash
pynteracta attachments check-visibility 3001 3002
pynteracta attachments check-visibility 3001 --output json
```

## `attachments upload PATH`

Upload a file to the tenant's temporary storage and print its reference: `name`, `content_ref`
and `temporary_download_url` (a signed link that expires). The reference can be attached with
`--json` (`{"attachments": [{"name": …, "contentRef": …}]}`); `--attach` on the write commands
does the upload for you. `--name` uploads the file under another name. A file rejected by the
storage exits with code **11**; nothing is retried.

```bash
pynteracta attachments upload report.pdf
pynteracta attachments upload report.pdf --name "Q4 report.pdf" --output json
```

`--output json --full` prints the whole server response, including the fields of the signed
upload policy: they are temporary credentials, keep that output private.
