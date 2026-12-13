# communities API

::: pynteracta.api.communities.CommunitiesAPI
    options:
      show_source: false
      members:
        - list
        - list_by_view_post_capability
        - details
        - details_bulk
        - details_bulk_raw
        - post_definition
        - post_definitions
        - post_definitions_raw

---

## Communities by post-view capability

`list()` returns the communities the caller can **post** in. `list_by_view_post_capability()`
returns those where the caller can **view** posts at a given capability level, in the same
`CommunityList` shape.

```python
from pynteracta.client import InteractaClient
from pynteracta.models.facade.communities import ViewPostCapabilityLevel

with InteractaClient(base_url="https://tenant.example.com", credentials=...) as client:
    everything = client.communities.list_by_view_post_capability()
    public = client.communities.list_by_view_post_capability(ViewPostCapabilityLevel.PUBLIC)
    private = client.communities.list_by_view_post_capability("private")  # case-insensitive
    print([c.name for c in public.items_typed])
```

- `level` is a `ViewPostCapabilityLevel` (`PRIVATE`, `PUBLIC`, `ALL`) or its name as a string,
  in any case. Any other value raises `ValueError` **before** the request.
- Without a level the query parameter is not sent and the answer is the server's choice. On the
  test tenant, with a service account, it matched `ALL`; every level returned the same 15
  communities, while `list()` returned 9.
- A `403` raises `PermissionError`; a timeout raises `TransportError`. One request, never
  retried.

## Workflow of the post definition

`PostDefinition.workflow` is the workflow of the community's post definition, as a
`PostWorkflowDefinition`, or `None` when the community has none. It lists the screen fields,
the states and the transitions; `PostDefinition.workflow_screen_fields` is a shortcut to the
screen fields (an empty list without a workflow).

```python
from pynteracta.client import InteractaClient

with InteractaClient(base_url="https://tenant.example.com", credentials=...) as client:
    definition = client.communities.post_definition(79)
    for field in definition.workflow_screen_fields:
        print(field.id, field.label, field.type)  # type: FieldType, or None if unknown
    workflow = definition.workflow
    if workflow is not None:
        initial = [state.name for state in workflow.states if state.initial]
        for transition in workflow.transitions:
            source = transition.from_state.name if transition.from_state else None
            target = transition.to_state.name if transition.to_state else None
            print(transition.name, source, target, transition.has_screen)
```

- The field `type` uses the same `FieldType` codes as the custom fields; `type_raw` keeps the
  number of a type the library does not know.
- Items that are not objects are skipped; the full elements stay in `.raw`.
- With `validate_with=` (`posts.list_in_community`), `screen_field_filters` are checked against
  these screen fields, `post_field_filters` against the custom fields.

## Facade models

::: pynteracta.models.facade.communities.CommunityList

::: pynteracta.models.facade.communities.Community

::: pynteracta.models.facade.communities.CommunityDetail

::: pynteracta.models.facade.communities.PostDefinition

::: pynteracta.models.facade.communities.PostFieldDefinition

::: pynteracta.models.facade.communities.PostWorkflowDefinition

::: pynteracta.models.facade.communities.WorkflowScreenFieldDefinition

::: pynteracta.models.facade.communities.WorkflowState

::: pynteracta.models.facade.communities.WorkflowTransition

::: pynteracta.models.facade.communities.PostDefinitionMap

::: pynteracta.models.facade.communities.FieldType

::: pynteracta.models.facade.communities.ViewPostCapabilityLevel
