# SPDX-License-Identifier: Apache-2.0
"""Tests for new M15 post facade classes."""

from __future__ import annotations

import json
import re
import warnings
from pathlib import Path

import pytest

from pynteracta.models.facade.communities import WorkflowTransition
from pynteracta.models.facade.posts import (
    GlobalPostStream,
    Post,
    PostCapabilities,
    PostHashtag,
    PostHistoryEventList,
    VisibilityResult,
)
from pynteracta.models.generated import external_v2 as generated

_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "payloads"

_POST_ID = 21269
_POST_ID2 = 21270
_HISTORY_COUNT = 2
_TYPE_CREATED = 1
_TYPE_MODIFIED = 2
_PUBLICATION_TS = 1760000000000


def load(name: str) -> dict:  # type: ignore[type-arg]
    return json.loads((_FIXTURES / name).read_text(encoding="utf-8"))


class TestPostCapabilities:
    def test_from_dict(self) -> None:
        data = load("get_post_capabilities_response.json")
        caps = PostCapabilities.from_dict(data)
        assert caps.can_view_detail is True
        assert caps.can_modify is False
        assert caps.can_delete is False
        assert caps.can_view_comment is True
        assert caps.can_add_comment is True
        assert caps.can_edit_like is True
        assert caps.can_edit_follow is True
        assert caps.raw.canEditComment == 1

    def test_raw_escape_hatch(self) -> None:
        data = load("get_post_capabilities_response.json")
        caps = PostCapabilities.from_dict(data)
        assert caps.raw.canEditWorkflowScreenData is False

    # criterio: 03-C15
    def test_capabilities_exposes_write_flags_and_operations(self) -> None:
        caps = PostCapabilities.from_dict(load("get_post_capabilities_response.json"))
        assert caps.can_copy is True
        assert caps.can_edit_attachments is False
        assert caps.can_edit_workflow_screen_data is False
        ops = caps.workflow_transitions
        assert [(op.id, op.name) for op in ops] == [(12, "Approva"), (13, "Rifiuta")]
        assert ops[0].to_state is not None

    def test_capabilities_without_operations(self) -> None:
        caps = PostCapabilities.from_dict({"canViewDetail": True})
        assert caps.workflow_transitions == []


_OLD_OPERATIONS = re.escape("use PostCapabilities.workflow_transitions")
_MIXED_OPERATIONS = {
    "workflowPermittedOperations": [
        {"id": 1, "name": "Prima"},
        None,
        7,
        {"id": 2, "name": "Seconda", "toState": {"id": 9, "name": "Fine"}},
    ]
}


class TestPostCapabilitiesTransitions:
    # criterio: 21-C01
    def test_transitions_as_facades(self) -> None:
        caps = PostCapabilities.from_dict(load("get_post_capabilities_response.json"))
        transitions = caps.workflow_transitions
        assert all(isinstance(item, WorkflowTransition) for item in transitions)
        rows = [
            (
                item.id,
                item.name,
                item.from_state.name if item.from_state else None,
                item.to_state.name if item.to_state else None,
                item.has_screen,
            )
            for item in transitions
        ]
        assert rows == [
            (12, "Approva", "In revisione", "Approvato", False),
            (13, "Rifiuta", "In revisione", "Bozza", False),
        ]

    # criterio: 21-C01
    @pytest.mark.parametrize("data", [{}, {"workflowPermittedOperations": None}])
    def test_without_transitions(self, data: dict[str, object]) -> None:
        assert PostCapabilities.from_dict(data).workflow_transitions == []

    # criterio: 21-C04
    def test_old_property_warns_and_keeps_dtos(self) -> None:
        caps = PostCapabilities.from_dict(load("get_post_capabilities_response.json"))
        with pytest.warns(DeprecationWarning, match=_OLD_OPERATIONS) as record:
            ops = caps.workflow_permitted_operations
        assert record[0].filename == __file__
        assert all(isinstance(op, generated.PostWorkflowDefinitionTransitionDTO1) for op in ops)
        assert [op.id for op in ops] == [12, 13]
        assert ops[0].toState is not None

    # criterio: 21-C05
    def test_new_property_matches_old_without_warning(self) -> None:
        caps = PostCapabilities.from_dict(_MIXED_OPERATIONS)
        with warnings.catch_warnings(record=True) as record:
            warnings.simplefilter("always")
            transitions = caps.workflow_transitions
        assert record == []
        with pytest.warns(DeprecationWarning, match=_OLD_OPERATIONS):
            ops = caps.workflow_permitted_operations
        assert [item.id for item in transitions] == [op.id for op in ops] == [1, 2]
        assert [item.raw for item in transitions] == ops

    # criterio: 21-C08
    def test_old_property_without_warns_is_an_error(self) -> None:
        caps = PostCapabilities.from_dict(_MIXED_OPERATIONS)
        with pytest.raises(DeprecationWarning, match=_OLD_OPERATIONS):
            _ = caps.workflow_permitted_operations


class TestPostHistoryEventList:
    def test_from_dict(self) -> None:
        data = load("list_post_history_response.json")
        history = PostHistoryEventList.from_dict(data)
        assert history.next_page_token is None
        assert history.total_items_count == _HISTORY_COUNT
        items = history.items_typed
        assert len(items) == _HISTORY_COUNT
        assert items[0].typeId == _TYPE_CREATED
        assert items[0].typeDescription == "Creato post"
        assert items[1].typeId == _TYPE_MODIFIED

    def test_raw_escape_hatch(self) -> None:
        data = load("list_post_history_response.json")
        history = PostHistoryEventList.from_dict(data)
        assert history.raw.totalItemsCount == _HISTORY_COUNT


class TestVisibilityResult:
    def test_from_dict(self) -> None:
        data = load("check_visibility_response.json")
        result = VisibilityResult.from_dict(data)
        posts = result.posts_typed
        assert len(posts) == _HISTORY_COUNT
        assert posts[0].id == _POST_ID
        assert posts[0].canViewComments is True
        assert posts[1].id == _POST_ID2
        assert posts[1].canViewComments is False

    def test_empty_posts(self) -> None:
        result = VisibilityResult.from_dict({"posts": None})
        assert result.posts_typed == []

    def test_raw_escape_hatch(self) -> None:
        data = load("check_visibility_response.json")
        result = VisibilityResult.from_dict(data)
        assert result.raw.posts is not None


class TestGlobalPostStream:
    def test_from_dict(self) -> None:
        data = load("global_stream_response.json")
        stream = GlobalPostStream.from_dict(data)
        assert stream.next_page_token is None
        assert stream.next_sync_token == "sync_abc123"
        items = stream.items_typed
        assert len(items) == 1
        assert items[0].id == _POST_ID
        assert items[0].title == "Stream Post One"

    def test_empty_items(self) -> None:
        stream = GlobalPostStream.from_dict({"items": None, "nextSyncToken": None})
        assert stream.items_typed == []


class TestPostDraftAndPublication:
    # criterio: 09-C08
    def test_fields_from_fixture(self) -> None:
        post = Post.from_dict(load("get_post_detail_response.json"))
        assert post.draft is False
        assert post.publication_timestamp == _PUBLICATION_TS

    # criterio: 09-C08
    def test_draft_true(self) -> None:
        post = Post.from_dict({"id": _POST_ID, "draft": True, "publicationTimestamp": 1})
        assert post.draft is True
        assert post.publication_timestamp == 1

    # criterio: 09-C08
    def test_absent_fields_are_none(self) -> None:
        post = Post.from_dict({"id": _POST_ID})
        assert post.draft is None
        assert post.publication_timestamp is None


class TestPostHashtags:
    # criterio: 11-C36
    def test_hashtags_expose_id_and_name(self) -> None:
        post = Post.from_dict(
            {
                "id": _POST_ID,
                "hashtags": [
                    {"id": 11, "name": "bilancio", "externalId": "x", "deleted": False},
                    {"id": 12, "name": "urgente"},
                ],
            }
        )
        assert [(h.id, h.name) for h in post.hashtags] == [(11, "bilancio"), (12, "urgente")]
        assert all(isinstance(h, PostHashtag) for h in post.hashtags)
        assert post.hashtags[0].raw["externalId"] == "x"

    # criterio: 11-C36
    def test_hashtags_empty_when_absent_or_empty(self) -> None:
        assert Post.from_dict({"id": _POST_ID}).hashtags == []
        assert Post.from_dict(load("get_post_detail_response.json")).hashtags == []
