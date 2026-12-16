# SPDX-License-Identifier: Apache-2.0
"""Patch dei post nel modulo interno condiviso da CLI e server MCP (spec 15, T03)."""

from __future__ import annotations

from api_helpers import load_payload

from pynteracta import _post_patch
from pynteracta.cli import posts_write as cli_posts_write
from pynteracta.models.facade.communities import PostDefinition
from pynteracta.models.facade.posts_write import PostForCopy, PostForEdit, WorkflowScreen

_FOR_EDIT = load_payload("post_for_edit_response.json")
_CONTENT = _FOR_EDIT["contentData"]
_SCREEN = load_payload("workflow_screen_response.json")


# criterio: 15-C42
def test_to_write_value_reduces_references_to_ids() -> None:
    assert _post_patch.to_write_value({"id": 7, "label": "Voce"}) == 7  # noqa: PLR2004
    assert _post_patch.to_write_value([{"id": 1}, {"id": 2}]) == [1, 2]
    assert _post_patch.to_write_value([]) == []
    assert _post_patch.to_write_value("testo") == "testo"
    assert _post_patch.to_write_values(None) == {}


# criterio: 15-C42
def test_edit_base_resends_the_read_content() -> None:
    base = _post_patch.edit_base(PostForEdit.from_dict(_FOR_EDIT))
    assert base["title"] == _CONTENT["title"]
    assert base["description"] == _CONTENT["descriptionDelta"]
    assert base["descriptionFormat"] == _post_patch.DELTA_FORMAT
    assert base["customData"] == {"1411": 226, "1413": True, "2003": [89]}
    assert base["visibility"] == _CONTENT["visibility"]
    assert _post_patch.edit_base(PostForEdit.from_dict({"occToken": 1})) == {}


# criterio: 15-C42
def test_copy_base_adds_the_announcement() -> None:
    form = PostForCopy.from_dict(load_payload("post_for_copy_response.json"))
    base = _post_patch.copy_base(form)
    assert "announcement" in base
    assert base["title"]


# criterio: 15-C42
def test_screen_base_translates_references() -> None:
    base = _post_patch.screen_base(WorkflowScreen.from_dict(_SCREEN))
    assert base == {"screenData": {"5": "a", "6": 1, "5233": [8341], "5237": [3872]}}


# criterio: 15-C42
def test_merge_custom_data_order() -> None:
    merged = _post_patch.merge_custom_data(
        {"customData": {"1": "letto", "2": "letto"}}, {"customData": {"2": "json"}}, {"3": "flag"}
    )
    assert merged == {"1": "letto", "2": "json", "3": "flag"}


# criterio: 15-C42
def test_format_constants() -> None:
    assert _post_patch.DELTA_FORMAT == 1
    assert _post_patch.PLAIN_TEXT_FORMAT == 2  # noqa: PLR2004


# criterio: 15-C42
def test_cli_uses_the_shared_functions() -> None:
    assert cli_posts_write.edit_base is _post_patch.edit_base
    assert cli_posts_write.copy_base is _post_patch.copy_base
    assert cli_posts_write.screen_base is _post_patch.screen_base
    assert cli_posts_write.to_write_values is _post_patch.to_write_values
    assert cli_posts_write.merge_custom_data is _post_patch.merge_custom_data


def _activity_definition() -> PostDefinition:
    return PostDefinition.from_dict(
        {"communityId": 17, "fieldDefinitions": load_payload("post_definition_attivita.json")}
    )


# criterio: 23-C07
# criterio: 23-C11
def test_readonly_fields_of_a_definition() -> None:
    assert _post_patch.readonly_fields(_activity_definition()) == {1412: "Ticket"}
    without_flag = PostDefinition.from_dict(
        {"communityId": 17, "fieldDefinitions": [{"id": 1, "label": "Nota", "type": 11}]}
    )
    assert _post_patch.readonly_fields(without_flag) == {}


# criterio: 23-C07
# criterio: 23-C11
def test_drop_readonly_leaves_the_other_fields() -> None:
    base = {"title": "t", "customData": {"1411": 28, "1412": None, "9999": "x"}}
    assert _post_patch.drop_readonly(base, {1412: "Ticket"}) == {
        "title": "t",
        "customData": {"1411": 28, "9999": "x"},
    }
    assert base["customData"] == {"1411": 28, "1412": None, "9999": "x"}


# criterio: 23-C07
# criterio: 23-C11
def test_drop_readonly_leaves_no_empty_custom_data() -> None:
    base = {"title": "t", "customData": {"1412": "x"}}
    assert _post_patch.drop_readonly(base, {1412: "Ticket"}) == {"title": "t"}
    assert _post_patch.drop_readonly({"title": "t"}, {1412: "Ticket"}) == {"title": "t"}
