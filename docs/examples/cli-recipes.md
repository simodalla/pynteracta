# CLI recipes

Complete jobs done with a few commands. Names, ids and addresses are invented; every command is
explained in the [CLI Reference](../usage/cli/index.md).

## Export the posts of a community to a spreadsheet

Find the id of the community:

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

Check how many posts match, before downloading them all:

```bash
pynteracta posts list --community 79 --created-from 2026-10-01 --count
```

```text
3
```

Export only the columns you need. `--all` walks every page:

```bash
pynteracta posts list --community 79 --created-from 2026-10-01 --all \
    --fields id,title,creatorUser.lastName,commentsCount --export posts.csv
```

```text
Wrote 3 records to posts.csv (csv)
```

```bash
cat posts.csv
```

```text
id,title,creatorUser.lastName,commentsCount
21281,New badge rules,Bianchi,0
21275,Evacuation drill: results,Bianchi,4
21269,Safety procedures Q4,Rossi,2
```

## Change a custom field and check the result

Find the id of the field and of the value:

```bash
pynteracta communities post-definition 79 --fields id,label,enumValues --output json
```

```text
[
  {
    "id": 1411,
    "label": "Procedure type",
    "enumValues": [
      {
        "id": 226,
        "label": "Operating procedure",
        "parentIds": [],
        "deleted": false
      },
      {
        "id": 300,
        "label": "Emergency plan",
        "parentIds": [],
        "deleted": false
      }
    ]
  },
  {
    "id": 1413,
    "label": "Mandatory reading",
    "enumValues": []
  }
]
```

Set "Procedure type" (`1411`) to "Emergency plan" (`300`):

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

```text
    Custom data of post 21269 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                │
│ community_id   │ 79                   │
│ title          │ Safety procedures Q4 │
│ visibility     │ 2                    │
│ current_state  │ In review            │
│ next_occ_token │ 6                    │
└────────────────┴──────────────────────┘
```

Read the post again:

```bash
pynteracta posts get 21269 --fields id,title,customData
```

```text
                        Post 21269
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                ┃ customData               ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21269 │ Safety procedures Q4 │ {"1411":300,"1413":true} │
└───────┴──────────────────────┴──────────────────────────┘
```

## Review and approve a post

See which posts are waiting. `32` is the state "In review", from
`pynteracta communities workflow 79 --show states`:

```bash
pynteracta posts list --community 79 --workflow-status 32 --all --fields id,title
```

```text
        Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │
│ 21275 │ Evacuation drill: results │
│ 21269 │ Safety procedures Q4      │
└───────┴───────────────────────────┘
```

Find the id of the transition, in `workflow_operations`:

```bash
pynteracta posts capabilities 21281
```

```text
                 Capabilities (post 21281)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                           ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ can_view_detail               │ True                     │
│ can_modify                    │ True                     │
│ can_delete                    │ True                     │
│ can_view_comment              │ True                     │
│ can_add_comment               │ True                     │
│ can_edit_like                 │ True                     │
│ can_edit_follow               │ True                     │
│ can_copy                      │ True                     │
│ can_edit_attachments          │ True                     │
│ can_edit_workflow_screen_data │ False                    │
│ workflow_operations           │ 12 Approve, 13 Send back │
└───────────────────────────────┴──────────────────────────┘
```

Leave a comment and approve:

```bash
pynteracta posts comment 21281 --text "Read and approved"
```

```text
    Comment 5503 added to post 21281
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value                   ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id          │ 5503                    │
│ creator     │ Maria Rossi             │
│ text        │ Read and approved       │
│ creation_ts │ 2026-10-15 08:00:00 UTC │
└─────────────┴─────────────────────────┘
```

```bash
pynteracta posts workflow-execute 21281 12
```

```text
 Workflow operation 12 executed on
             post 21281
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ Key                   ┃ Value    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ new_state             │ Approved │
│ permitted_operations  │          │
│ can_edit_screen_data  │ False    │
│ post_data_has_changed │ True     │
└───────────────────────┴──────────┘
```

## Publish a document and assign the follow-up

Create the post with the file attached:

```bash
pynteracta posts create 79 --title "Evacuation drill: spring" \
    --description "In force from March." --custom-data 1411=300 --attach report.pdf
```

```text
     Post 21290 created in community 79
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21290                    │
│ community_id   │ 79                       │
│ title          │ Evacuation drill: spring │
│ visibility     │ 2                        │
│ current_state  │ Draft                    │
│ next_occ_token │ 1                        │
└────────────────┴──────────────────────────┘
```

Then create the task, on the id just printed:

```bash
pynteracta tasks create 21290 --title "Update the floor plan" \
    --assignee-user 1099 --expiration 2026-12-31T18:00
```

```text
     Task 7002 created on post 21290
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21290                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │                           │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

## Repeat a command on many posts

With `--output json` the list can be read by [`jq`](https://jqlang.org/), and its ids passed to
another command. This comments every post found:

```bash
pynteracta posts list --community 79 --title drill --all --output json \
    | jq -r '.[].id' \
    | while read -r id; do
        pynteracta posts comment "$id" --text "Please confirm by Friday"
      done
```

Run the first two lines alone first, to see which posts will be changed.

## Handle errors in a script

Each kind of error has its own [exit code](../usage/cli/index.md#exit-codes). Writes are never
repeated on their own: after a timeout check the post before trying again, because the change may
have been made.

```bash
pynteracta --quiet posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
case $? in
  0) echo "Updated" ;;
  5) echo "The post does not exist" ;;
  7) echo "Network error: check the post before trying again" ;;
  9) echo "Someone changed the post in the meantime: read it and try again" ;;
  *) echo "Failed" ;;
esac
```

## Compare two tenants

Keep one profile for each tenant and choose it with `--profile`:

```bash
pynteracta --profile production communities list --export production.csv
pynteracta --profile staging communities list --export staging.csv
diff production.csv staging.csv
```
