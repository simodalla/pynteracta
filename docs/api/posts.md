# Posts

`client.posts` reads posts (detail, lists, comments, history, visibility) and writes **custom
posts** (type 1), comments and workflow data, and **event posts** (type 2): create, edit, copy and
the answer to the invitation (see [Event posts](#event-posts)).

## Reading a post

`client.posts.get(post_id)` returns a `Post` with `id`, `community_id`, `title`,
`description_plain_text`, `creation_timestamp`, `last_modify_timestamp`, `comments_count`,
`likes_count`, `draft` (`True` for a draft, `False` once published),
`publication_timestamp` (publication time, epoch milliseconds, UTC) and `hashtags`, the hashtags
of the post as a list of `PostHashtag` (`id`, `name`; empty when the tenant sends none). Fields
the tenant does not send are `None`; everything else is on `.raw`.

## Listing the posts of a community

`client.posts.list_in_community(community_id, ...)` and `iterate_in_community(...)` take the
filters described in [Filtering and sorting posts](../guides/filtering-posts.md). Among the
personal filters, `to_manage_standard_tasks=True` keeps only the posts with standard tasks the
current identity has to manage and `to_manage_processes=True` only those with workflow
transitions it has to perform; like the other filters they are sent only when given.

## Writing posts

Every write mirrors the read API: explicit snake_case keyword arguments for every field of the
request DTO, a `*_raw()` variant for callers holding a pre-built DTO, and a facade over the server
response. **Only the fields you pass are sent**, in camelCase. Each call sends **one** request: a
timeout, a network error or a `409` is raised to the caller and never retried by the library.

```python
from datetime import datetime
from zoneinfo import ZoneInfo

from pynteracta.client import InteractaClient
from pynteracta.exceptions import ConcurrencyError, ValidationError

with InteractaClient(base_url="https://tenant.example.com", credentials=...) as client:
    try:
        created = client.posts.create(
            79,
            title="Safety procedures Q4",
            description="New procedures in force from 1 January.",
            description_format=2,  # 2 = plain text, 1 = Quill delta
            custom_data={"1411": 226, "1413": True},
            watcher_user_ids=[1042],
            client_uid="safety-2026-q4",
            scheduled_publication=datetime(2026, 12, 31, 18, 0, tzinfo=ZoneInfo("Europe/Rome")),
        )
    except ValidationError as exc:
        print(exc.response_body)  # e.g. which custom field the server rejected
        raise
    print(created.post_id, created.next_occ_token, created.post.title)

    # Edit replaces the post: read it first, then send back every field that must survive.
    # References (catalog entries, users) are read as objects but written as ids.
    form = client.posts.get_for_edit(created.post_id)
    try:
        edited = client.posts.edit(
            created.post_id,
            form.occ_token,
            title="Safety procedures Q4 (rev. 2)",
            description=form.content_data.descriptionDelta,
            description_format=1,
            custom_data={"1411": 226, "1413": True, "2003": [89]},
            visibility=form.content_data.visibility,
        )
    except ConcurrencyError:
        # the post changed after we read it: re-read and decide — the library never retries
        raise

    client.posts.edit_watchers(created.post_id, add_user_ids=[1099])
    comment = client.posts.add_comment(created.post_id, comment="Read and approved", comment_format=2)

    copy_form = client.posts.get_for_copy(created.post_id)
    copied = client.posts.copy(created.post_id, copy_form.occ_token, title="Safety procedures Q1")

    client.posts.delete(copied.post_id)
```

| Method | Endpoint | Returns |
|---|---|---|
| `get_for_create(community_id)` | `GET …/post-data-for-create/{communityId}` | `PostForCreate` |
| `get_for_edit(post_id, load_attachments=None)` | `GET …/post-data-for-edit/{postId}` | `PostForEdit` (with `occ_token`) |
| `get_for_copy(post_id, load_attachments=None)` | `GET …/post-data-for-copy/{postId}` | `PostForCopy` (with `occ_token`) |
| `create(community_id, …)` / `create_raw` | `POST …/create-post/{communityId}` | `PostWriteResult` |
| `edit(post_id, occ_token, …)` / `edit_raw` | `PUT …/edit-post/{postId}/{occToken}` | `PostWriteResult` |
| `edit_custom_data(post_id, occ_token, …)` / `edit_custom_data_raw` | `PUT …/edit-post-custom-data/{postId}/{occToken}` | `PostWriteResult` |
| `copy(post_id, occ_token, …)` / `copy_raw` | `PUT …/copy-post/{postId}/{occToken}` | `PostWriteResult` (the **new** post) |
| `edit_watchers(post_id, add_user_ids, remove_user_ids)` / `edit_watchers_raw` | `PUT …/edit-post-watchers/{postId}` | `None` |
| `edit_attachments(post_id, add, update, remove_ids)` / `edit_attachments_raw` | `PUT …/edit-post-attachments/{postId}` | `PostAttachmentsWriteResult` |
| `delete(post_id)` | `DELETE …/delete-post/{postId}` | the `postId` |
| `mark_as_erasable(post_id)` | `PUT …/mark-post-as-erasable/{postId}` | the server's `postId` (observed: `0`) |
| `add_comment(post_id, …)` / `add_comment_raw` | `POST …/create-comment/{postId}` | `PostComment` |
| `get_workflow_screen(post_id, operation_id=None)` | `GET …/post-workflow-screen-data-for-edit/{postId}` | `WorkflowScreen` (with `screen_occ_token`) |
| `execute_workflow_operation(post_id, operation_id, …)` / `_raw` | `POST …/execute-post-workflow-operation/{postId}/{opId}` | `WorkflowOperationResult` |
| `edit_workflow_screen(post_id, screen_occ_token, …)` / `_raw` | `PUT …/edit-post-workflow-screen-data/{postId}/{token}` | `WorkflowScreenWriteResult` |

All paths are under `communication/posts/manage/`.

### Concurrency: `occ_token`

The post detail (`get()`) carries no concurrency token. `edit()`, `edit_custom_data()` and
`copy()` take the `occ_token` read with `get_for_edit()` or `get_for_copy()`; the workflow screen
has its own `screen_occ_token`, read with `get_workflow_screen()`. Every successful write returns
the token for the next one (`next_occ_token`, `next_screen_occ_token`). If the post changed in the
meantime the server answers `409`, raised as `ConcurrencyError`: the library does **not** re-read
and retry (ADR 0001). `edit_watchers()`, `edit_attachments()`, `delete()`, `mark_as_erasable()`
and `add_comment()` need no token.

### Custom fields and descriptions

`custom_data` is a dict keyed by custom-field id (`{"1411": 226}`), sent as is: the server
validates it against the community's post definition, and a rejected value raises
`ValidationError` with the server's detail in `exc.response_body`. `description` is sent in the
format given by `description_format`: `1` = Quill delta (the server's default, and the format
`get_for_edit()` returns in `content_data.descriptionDelta`), `2` = plain text. Comments work the
same way with `comment` and `comment_format`.

### Scheduled publication

`scheduled_publication` must be a timezone-aware `datetime`; a naive one raises `ValueError`
before any request. With an IANA zone the local time and the zone name are sent
(`{"datetime": "2026-12-31T18:00:00", "timezone": "Europe/Rome"}`); with a fixed offset the value
is converted to UTC.

### Attachments

`attachments`, `add_attachments`, `update_attachments` and `edit_attachments()` accept files
just uploaded with `client.attachments.upload()` (an `UploadedAttachment`, sent as `name` +
`contentRef`) and attachments the server already knows (`attachmentId`, or `name` +
`contentRef`), as dicts or `InputPostAttachmentDTO1` models. For a new version of an attachment
pass `uploaded.as_version_of(attachment_id)` in `update_attachments` (or `update`). See
[Uploading files](attachments.md#uploading-files).

### `edit()` and `copy()` are replacements

Fields you do not pass are not sent, and the server treats `edit()` as a **replacement**, not a
patch: a missing description counts as empty, so an `edit()` with only a title fails with `400
REQUIRED_FIELD` on `description` (verified against a tenant). Read the post with
`get_for_edit()` (or `get_for_copy()` before a copy) and send back every field that must survive,
as in the example above. `copy()` behaves the same way: the copy does not inherit the fields you
omit, so send back the description, custom data and visibility read with `get_for_copy()`.
`description_format=2` (plain text) is accepted by `edit()` too. The CLI commands `posts edit`,
`posts edit-custom-data` and `posts copy` do all this for you.

### References are written as ids

Custom fields and workflow screen fields that point to catalog entries, users or groups are
**read** as full objects (`"2003": [{"id": 89, "catalogId": 12, "label": "3 - Bassa", …}]`) but
must be **written** as ids (`"2003": [89]`): sending the objects back fails with `400
INVALID_VALUE`. Rich-text (delta) fields are written as Quill delta unless the request sets
`delta_area_format=2`, which applies to every delta field of the request.

### Workflow

`client.posts.capabilities(post_id).workflow_transitions` lists the transitions the caller may
execute as `WorkflowTransition` facades (`id`, `name`, `from_state`, `to_state`, `has_screen`;
the states are `WorkflowState` facades, the generated DTO stays in `.raw`). A transition with a
screen needs its data and token:

```python
from pynteracta.client import InteractaClient

with InteractaClient(base_url="https://tenant.example.com", credentials=...) as client:
    caps = client.posts.capabilities(21269)
    operation = caps.workflow_transitions[0]
    screen = client.posts.get_workflow_screen(21269, operation_id=operation.id)
    # screen.screen_data returns references as objects: write them back as ids
    result = client.posts.execute_workflow_operation(
        21269,
        operation.id,
        screen_data={"5233": [8341], "5237": [3872]},
        screen_occ_token=screen.screen_occ_token,
    )
    print(result.new_state.name, [op.name for op in result.new_transitions])
```

The current state of a post is `workflow_state` on `get_for_edit()` and `get_workflow_screen()`;
the result of a transition carries `new_state` and `new_transitions`. All of them return the
same facades as the workflow of the post definition (`client.communities.post_definition()`).

!!! warning "Deprecated"
    The properties below still work and return the generated DTOs, but emit a
    `DeprecationWarning` and will be removed in a future release. Use the new names:

    | Deprecated | Use instead |
    |---|---|
    | `PostCapabilities.workflow_permitted_operations` | `PostCapabilities.workflow_transitions` |
    | `WorkflowOperationResult.new_permitted_operations` | `WorkflowOperationResult.new_transitions` |
    | `WorkflowOperationResult.new_current_state` | `WorkflowOperationResult.new_state` |
    | `PostForEdit.current_workflow_state` | `PostForEdit.workflow_state` |
    | `WorkflowScreen.current_workflow_state` | `WorkflowScreen.workflow_state` |

    A transition read with the new names uses snake_case attributes (`to_state`, `from_state`,
    `external_id`); the camelCase fields of the DTO are still reachable through `.raw`.

A transition without a screen is executed with no arguments: the server accepts the empty body
(verified against a tenant). `edit_workflow_screen()` changes the screen data of the current state,
with the token read by `get_workflow_screen(post_id)`; all the transitions of a post share that
`screen_occ_token`. When the screen data of the current state are not editable
(`capabilities().can_edit_workflow_screen_data` is `False`), `get_workflow_screen(post_id)`
without `operation_id` raises `PermissionError` (`403`); the screen of a permitted transition can
still be read with `operation_id`.

### Delete and mark as erasable

`delete()` and `mark_as_erasable()` both make the post unreadable through the API (`404` on
every read afterwards). `mark_as_erasable()` also marks it for future physical erasure; its
response carries `postId: 0` on the tenants observed so far, and the method returns that value
as is. The CLI reports the id you asked for.

## Event posts

Event posts have their own create, edit and copy endpoints, a form read for each, and the answer
to the invitation. The event block is built from flat keyword arguments: dates, time zone,
all-day flag, location and invitees. The same rules as for custom posts apply: only the fields
you pass are sent, one request per call, a `409` raised as `ConcurrencyError` and never retried.
Watchers, attachments, delete, mark-as-erasable and comments of an event post use the methods
above (`edit_watchers()`, `edit_attachments()`, `delete()`, …): the endpoints are the same for
every post type.

```python
from datetime import date, datetime
from zoneinfo import ZoneInfo

from pynteracta.client import InteractaClient
from pynteracta.models.facade import ParticipationAnswer

rome = ZoneInfo("Europe/Rome")

with InteractaClient(base_url="https://tenant.example.com", credentials=...) as client:
    created = client.posts.create_event(
        79,
        start_at=datetime(2026, 11, 5, 10, 0, tzinfo=rome),
        end_at=datetime(2026, 11, 5, 12, 0, tzinfo=rome),
        location="Room A",
        invited_user_ids=[1042],  # no invitation_type_id: guests
        title="Quarterly review",
        description="Agenda in the attachment.",
        description_format=2,
        client_uid="review-2026-q4",
    )

    form = client.posts.get_event_for_edit(created.post_id)
    event = form.event  # EventData, or None if the server returns no event block
    content = form.content_data
    print(form.occ_token, event.start_at, event.timezone, event.location, event.my_answer)

    # The server replaces the post: send back everything that must survive.
    client.posts.edit_event(
        created.post_id,
        form.occ_token,
        title=content.title,
        description=content.descriptionDelta,
        description_format=1,
        visibility=content.visibility,
        start_at=event.start_at,
        end_at=event.end_at,
        location="Room B",
        invited_user_ids=[1042],  # the form does not return the invitees
    )
    client.posts.participate(created.post_id, ParticipationAnswer.YES, notes="Arriving late")

    copy_form = client.posts.get_event_for_copy(created.post_id)
    copied = client.posts.copy_event(
        created.post_id,
        copy_form.occ_token,
        title="Quarterly review (Q1)",
        visibility=copy_form.content_data.visibility,
        start_at=datetime(2027, 2, 4, 10, 0, tzinfo=rome),
        end_at=datetime(2027, 2, 4, 12, 0, tzinfo=rome),
        location="Room A",
        invited_user_ids=[1042],
    )

    holiday = client.posts.create_event(
        79,
        start_at=date(2026, 12, 24),
        end_at=date(2026, 12, 26),
        all_day=True,  # dates only, no time zone
        location="Everywhere",
        invited_group_ids=[3],
        title="Office closed",
    )
```

| Method | Endpoint | Returns |
|---|---|---|
| `get_event_for_create(community_id)` | `GET …/event-post-data-for-create/{communityId}` | `EventPostForCreate` |
| `get_event_for_edit(post_id, load_attachments=None)` | `GET …/event-post-data-for-edit/{postId}` | `EventPostForEdit` (with `occ_token` and `event`) |
| `get_event_for_copy(post_id, load_attachments=None)` | `GET …/event-post-data-for-copy/{postId}` | `EventPostForCopy` (with `occ_token` and `event`) |
| `create_event(community_id, *, start_at, …)` / `create_event_raw` | `POST …/create-event-post/{communityId}` | `PostWriteResult` |
| `edit_event(post_id, occ_token, …)` / `edit_event_raw` | `PUT …/edit-event-post/{postId}/{occToken}` | `PostWriteResult` |
| `copy_event(post_id, occ_token, …)` / `copy_event_raw` | `PUT …/copy-event-post/{postId}/{occToken}` | `PostWriteResult` (the **new** post) |
| `participate(post_id, answer, notes=None)` / `participate_raw` | `PUT …/post-event/{postId}/partecipate` | `None` |

### Dates and time zone

`start_at` (required by `create_event()`) and `end_at` are timezone-aware `datetime` objects; a
naive one raises `ValueError` before any request. The library sends each date as a local
date-time without offset (`"startAt": {"localDatetime": "2026-11-05T10:00:00"}`) plus the IANA
name of the zone of `start_at` in `event.timezone`; `end_at` is converted into that zone. With a
fixed offset (no IANA name) both are converted to UTC and `"UTC"` is sent. In `edit_event()` and
`copy_event()`, where `start_at` is optional, the zone comes from `end_at` when `start_at` is
missing. Without a time zone the server falls back to its own (`Europe/Paris` on the tested
tenant).

All-day events take dates only: with `all_day=True` the dates are sent as `"2026-11-05"`, with
no `timezone` key, the only form the server accepts (a time or a time zone is rejected with
`400`). `start_at` and `end_at` can then be `date` objects, or `datetime` objects whose date is
taken in their own zone; a plain `date` without `all_day=True` raises `ValueError`.

`EventData.start_at` and `end_at` are read in the event's IANA zone (`localDatetime` plus
`timezone`), so passing them back to `edit_event()` keeps the event where it is; without a
usable zone they come from `zonedDatetime` (a fixed offset). For all-day events they are `date`
objects. They are `None` when nothing can be read.

### Invitees and answers

`invited_user_ids` and `invited_group_ids` become `event.invitations.users` and `.groups`, as
`{"id": N}` items; with `invitation_type_id` every item also gets `"typeId"` (`0` guest, `2`
collaborator). Without it the server treats the invitees as guests. The server requires
invitees on create, edit and copy, and at least one guest among them: no invitees, or
collaborators only, are rejected with `400 REQUIRED_FIELD event.inivations` (the misspelling is
the server's). Different types per invitee need the `*_raw` variant with a prebuilt DTO.
`send_edit_post_notifications=True` notifies the invitees when the post is edited.
`EventData.invited_users` and `invited_groups` list `EventInvitee` objects (`id`, `name`,
`type_id`, `.raw`), but the tested tenant returns them empty in the forms: keep the invitee ids
on your side and pass them again when you edit or copy.

`participate()` records the answer of the authenticated identity: the technical identity with a
service account (accepted even when it is not invited), the linked user with Google OAuth2.
`answer` is a `ParticipationAnswer` (`YES = 1`, `MAYBE = 2`, `NO = 3`) or its integer value;
anything else raises `ValueError` before the request. `notes` is plain text, sent as a one-line
Quill delta (`[{"insert":"Arriving late\n"}]`) because the server rejects plain text;
`participate_raw()` sends a prebuilt delta as it is. `EventData.my_answer` is the answer
already given, `None` if there is none. The server answers `404` (`NotFoundError`) for a post
that does not exist or is not an event.

### Cover image, watcher groups and pinning

`cover_image_content_ref` is the `contentRef` of an image uploaded with
`client.attachments.upload()` (see [Uploading files](attachments.md#uploading-files)).
`watcher_group_ids` (create) and `add_watcher_group_ids` / `remove_watcher_group_ids` (edit,
copy) work like their user counterparts. `pinned=None` leaves the pin as it is. `link_preview`
is sent as given, in the shape of `LinkPreviewDTO`.

### Omitted fields in `edit_event()` and `copy_event()`

Only the fields you pass are sent, and inside `event` only the keys you pass, but the server
treats edit and copy as a **replacement** of the post, as for custom posts:

- `event` is required, and so are `title`, `event.endAt`, `event.location` and the invitees
  (`400 REQUIRED_FIELD`); `create_event()` requires `event.endAt` and `event.location` too;
- without `visibility` the server answers `500` with no body;
- an omitted description is cleared, an omitted `event.timezone` becomes the server's default.

So read the post with `get_event_for_edit()` (or `get_event_for_copy()`) and send back every
field that must survive, as in the example above. The CLI commands `posts edit-event` and
`posts copy-event` do this for you, except for the invitees. Write responses carry the post in
`postData` without the `event` block: read the form again to see the event as saved.

## API Reference

::: pynteracta.api.posts
    options:
      members:
        - PostsAPI

::: pynteracta.api.posts_write.PostsWriteAPI
    options:
      show_source: false

::: pynteracta.api.posts_event.PostsEventAPI
    options:
      show_source: false

## Facade Reference

::: pynteracta.models.facade.posts_write
    options:
      show_source: false
      members:
        - PostWriteResult
        - PostForCreate
        - PostForEdit
        - PostForCopy
        - PostComment
        - PostAttachmentsWriteResult
        - WorkflowScreen
        - WorkflowOperationResult
        - WorkflowScreenWriteResult

::: pynteracta.models.facade.posts_event
    options:
      show_source: false
      members:
        - EventData
        - EventInvitee
        - EventPostForCreate
        - EventPostForEdit
        - EventPostForCopy
        - ParticipationAnswer
