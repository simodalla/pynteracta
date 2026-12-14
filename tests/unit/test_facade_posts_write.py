# SPDX-License-Identifier: Apache-2.0
"""Test delle façade di scrittura dei post (spec 03, T03)."""

from __future__ import annotations

import re
import warnings

import pytest
from api_helpers import load_payload

from pynteracta.models.facade.communities import WorkflowState, WorkflowTransition
from pynteracta.models.facade.posts_write import (
    PostAttachmentsWriteResult,
    PostComment,
    PostForCopy,
    PostForCreate,
    PostForEdit,
    PostWriteResult,
    WorkflowOperationResult,
    WorkflowScreen,
    WorkflowScreenWriteResult,
)
from pynteracta.models.generated import external_v2 as generated

_POST_ID = 21269
_NEW_POST_ID = 21270
_COPY_POST_ID = 21271
_COMMUNITY_ID = 79
_OCC_TOKEN = 5
_NEXT_OCC_TOKEN_EDIT = 6
_SCREEN_OCC_TOKEN = 3
_NEXT_SCREEN_OCC_TOKEN = 4
_COMMENT_ID = 5601
_PARENT_COMMENT_ID = 5
_CREATOR_ID = 1042
_ADDED_ATTACHMENT_ID = 4
_REMOVED_ATTACHMENT_ID = 3
_OPERATION_ID = 12


class TestPostWriteResult:
    # criterio: 03-C29
    def test_from_create(self) -> None:
        result = PostWriteResult.from_create(load_payload("create_post_response.json"))
        assert isinstance(result.raw, generated.CreatePostResponseDTO)
        assert result.post_id == _NEW_POST_ID
        assert result.next_occ_token == 1
        assert isinstance(result.post, generated.PostDetailDTO1)
        assert result.post.title == "Procedura di prova"
        assert result.post.customData == {"1411": 226, "1413": True}

    # criterio: 03-C29
    def test_from_edit_takes_post_id_from_post_data(self) -> None:
        result = PostWriteResult.from_edit(load_payload("edit_post_response.json"))
        assert result.post_id == _POST_ID
        assert result.next_occ_token == _NEXT_OCC_TOKEN_EDIT
        assert result.post is not None
        assert result.post.title == "Procedura di prova (rev. 2)"

    # criterio: 03-C29
    def test_from_copy(self) -> None:
        result = PostWriteResult.from_copy(load_payload("copy_post_response.json"))
        assert result.post_id == _COPY_POST_ID
        assert result.post is not None
        assert result.post.title == "Copia della procedura"

    def test_without_post_data(self) -> None:
        result = PostWriteResult.from_edit({"nextOccToken": 2})
        assert result.post is None
        assert result.post_id is None
        assert result.next_occ_token == 2  # noqa: PLR2004


class TestPostForms:
    # criterio: 03-C29
    def test_for_create(self) -> None:
        form = PostForCreate.from_dict(load_payload("post_for_create_response.json"))
        assert isinstance(form.raw, generated.GetCustomPostForCreateResponseDTO)
        assert isinstance(form.content_data, generated.PostEditableContentDataDTO1)
        assert form.content_data.customData == {}

    # criterio: 03-C29
    def test_for_edit(self) -> None:
        form = PostForEdit.from_dict(load_payload("post_for_edit_response.json"))
        assert form.occ_token == _OCC_TOKEN
        assert form.community_id == _COMMUNITY_ID
        assert form.custom_id == "POST-21269"
        assert form.workflow_state is not None
        assert form.workflow_state.name == "In revisione"
        assert form.content_data is not None
        assert form.content_data.title == "Procedura di prova"
        expected = load_payload("post_for_edit_response.json")["contentData"]["customData"]
        assert form.content_data.customData == expected

    # criterio: 03-C29
    def test_for_copy(self) -> None:
        form = PostForCopy.from_dict(load_payload("post_for_copy_response.json"))
        assert form.occ_token == _OCC_TOKEN
        assert form.content_data is not None
        assert form.content_data.visibility == 1

    def test_missing_nested_data_is_none(self) -> None:
        form = PostForEdit.from_dict({"occToken": 1})
        assert form.content_data is None
        assert form.workflow_state is None
        assert PostForCreate.from_dict({}).content_data is None


class TestPostComment:
    # criterio: 03-C29
    def test_from_dict(self) -> None:
        comment = PostComment.from_dict(load_payload("create_post_comment_response.json"))
        assert isinstance(comment.raw, generated.CreatePostCommentResponseDTO)
        assert comment.id == _COMMENT_ID
        assert comment.comment_plain_text == "Ciao"
        assert comment.comment_delta is not None
        assert comment.creator_user is not None
        assert comment.creator_user.id == _CREATOR_ID
        assert comment.creation_timestamp == 1748002000000  # noqa: PLR2004
        assert comment.parent_comment_id == _PARENT_COMMENT_ID

    def test_without_parent_or_comment(self) -> None:
        payload = load_payload("create_post_comment_response.json")
        payload["comment"]["parentComment"] = None
        assert PostComment.from_dict(payload).parent_comment_id is None
        empty = PostComment.from_dict({})
        assert empty.id is None
        assert empty.creator_user is None
        assert empty.parent_comment_id is None


class TestPostAttachmentsWriteResult:
    # criterio: 03-C29
    def test_from_dict(self) -> None:
        result = PostAttachmentsWriteResult.from_dict(
            load_payload("edit_post_attachments_response.json")
        )
        assert result.post_id == _POST_ID
        assert [a.id for a in result.added] == [_ADDED_ATTACHMENT_ID]
        assert result.updated == []
        assert result.removed_ids == [_REMOVED_ATTACHMENT_ID]

    def test_empty(self) -> None:
        result = PostAttachmentsWriteResult.from_dict({})
        assert result.added == []
        assert result.updated == []
        assert result.removed_ids == []


class TestWorkflowFacades:
    # criterio: 03-C29
    def test_screen(self) -> None:
        screen = WorkflowScreen.from_dict(load_payload("workflow_screen_response.json"))
        assert screen.screen_data == load_payload("workflow_screen_response.json")["screenData"]
        assert screen.screen_occ_token == _SCREEN_OCC_TOKEN
        assert screen.screen is not None
        assert screen.screen.name == "Approvazione"
        assert screen.workflow_state is not None
        assert screen.workflow_state.name == "In revisione"

    # criterio: 03-C29
    def test_operation_result(self) -> None:
        payload = load_payload("execute_workflow_operation_response.json")
        payload["newCurrentWorkflowPermittedOperations"] = [{"id": _OPERATION_ID, "name": "Riapri"}]
        result = WorkflowOperationResult.from_dict(payload)
        assert result.new_state is not None
        assert result.new_state.name == "Approvato"
        assert result.new_screen_data == {"5": "x", "6": 1}
        assert [op.id for op in result.new_transitions] == [_OPERATION_ID]
        assert result.new_can_edit_workflow_screen_data is False
        assert result.post_data_has_changed is True

    # criterio: 03-C29
    def test_screen_write_result(self) -> None:
        result = WorkflowScreenWriteResult.from_dict(
            load_payload("edit_workflow_screen_response.json")
        )
        assert result.next_screen_occ_token == _NEXT_SCREEN_OCC_TOKEN
        assert result.new_screen_data == {"5": "x", "6": 1}
        assert result.post_data_has_changed is False

    @pytest.mark.parametrize("cls", [WorkflowScreen, WorkflowOperationResult])
    def test_empty_workflow_payloads(self, cls: type) -> None:
        facade = cls.from_dict({})  # type: ignore[attr-defined]
        assert facade.raw is not None
        if isinstance(facade, WorkflowScreen):
            assert facade.screen is None
            assert facade.workflow_state is None
        else:
            assert facade.new_state is None
            assert facade.new_transitions == []


_MIXED_TRANSITIONS = [
    {"id": 14, "name": "Riapri", "toState": {"id": 31, "name": "Bozza"}},
    None,
    7,
    {"id": 15, "name": "Archivia"},
]


def _result(**changes: object) -> WorkflowOperationResult:
    payload = load_payload("execute_workflow_operation_response.json")
    payload.update(changes)
    return WorkflowOperationResult.from_dict(payload)


class TestWorkflowOperationResultFacades:
    # criterio: 21-C02
    def test_new_state_and_transitions(self) -> None:
        result = _result(newCurrentWorkflowPermittedOperations=_MIXED_TRANSITIONS)
        assert isinstance(result.new_state, WorkflowState)
        assert (result.new_state.id, result.new_state.name) == (33, "Approvato")
        transitions = result.new_transitions
        assert all(isinstance(item, WorkflowTransition) for item in transitions)
        assert [(item.id, item.name) for item in transitions] == [
            (14, "Riapri"),
            (15, "Archivia"),
        ]
        assert transitions[0].to_state is not None
        assert transitions[0].to_state.name == "Bozza"

    # criterio: 21-C02
    @pytest.mark.parametrize("value", [None, "missing"])
    def test_without_state_and_transitions(self, value: object) -> None:
        payload = load_payload("execute_workflow_operation_response.json")
        for key in ("newCurrentState", "newCurrentWorkflowPermittedOperations"):
            if value == "missing":
                payload.pop(key)
            else:
                payload[key] = value
        result = WorkflowOperationResult.from_dict(payload)
        assert result.new_state is None
        assert result.new_transitions == []

    # criterio: 21-C04
    def test_old_state_warns_and_keeps_dto(self) -> None:
        result = _result()
        with pytest.warns(
            DeprecationWarning, match=re.escape("use WorkflowOperationResult.new_state")
        ) as record:
            state = result.new_current_state
        assert record[0].filename == __file__
        assert isinstance(state, generated.PostWorkflowDefinitionStateDTO1)
        assert state.name == "Approvato"

    # criterio: 21-C04
    def test_old_transitions_warn_and_keep_dtos(self) -> None:
        result = _result(newCurrentWorkflowPermittedOperations=_MIXED_TRANSITIONS)
        with pytest.warns(
            DeprecationWarning, match=re.escape("use WorkflowOperationResult.new_transitions")
        ) as record:
            ops = result.new_permitted_operations
        assert record[0].filename == __file__
        assert all(isinstance(op, generated.PostWorkflowDefinitionTransitionDTO1) for op in ops)
        assert [op.id for op in ops] == [14, 15]

    # criterio: 21-C05
    def test_new_properties_match_old_without_warning(self) -> None:
        result = _result(newCurrentWorkflowPermittedOperations=_MIXED_TRANSITIONS)
        with warnings.catch_warnings(record=True) as record:
            warnings.simplefilter("always")
            state = result.new_state
            transitions = result.new_transitions
        assert record == []
        with pytest.warns(DeprecationWarning, match="pynteracta"):
            old_state = result.new_current_state
        with pytest.warns(DeprecationWarning, match="pynteracta"):
            old_ops = result.new_permitted_operations
        assert state is not None
        assert state.raw == old_state
        assert [item.raw for item in transitions] == old_ops


def _state_facade(cls: type, payload: dict[str, object]) -> PostForEdit | WorkflowScreen:
    return cls.from_dict(payload)  # type: ignore[attr-defined]


_STATE_PAYLOADS = [
    (PostForEdit, "post_for_edit_response.json", "PostForEdit"),
    (WorkflowScreen, "workflow_screen_response.json", "WorkflowScreen"),
]


class TestWorkflowStateFacades:
    # criterio: 21-C03
    @pytest.mark.parametrize(("cls", "fixture", "_name"), _STATE_PAYLOADS)
    def test_workflow_state(self, cls: type, fixture: str, _name: str) -> None:
        state = _state_facade(cls, load_payload(fixture)).workflow_state
        assert isinstance(state, WorkflowState)
        assert state.name == "In revisione"
        assert state.id == load_payload(fixture)["currentWorkflowState"]["id"]

    # criterio: 21-C03
    @pytest.mark.parametrize(("cls", "fixture", "_name"), _STATE_PAYLOADS)
    def test_without_state(self, cls: type, fixture: str, _name: str) -> None:
        payload = load_payload(fixture)
        payload.pop("currentWorkflowState")
        assert _state_facade(cls, payload).workflow_state is None

    # criterio: 21-C04
    @pytest.mark.parametrize(("cls", "fixture", "name"), _STATE_PAYLOADS)
    def test_old_state_warns_and_keeps_dto(self, cls: type, fixture: str, name: str) -> None:
        facade = _state_facade(cls, load_payload(fixture))
        with pytest.warns(
            DeprecationWarning, match=re.escape(f"use {name}.workflow_state")
        ) as record:
            state = facade.current_workflow_state
        assert record[0].filename == __file__
        assert isinstance(state, generated.PostWorkflowDefinitionStateDTO1)
        assert state.name == "In revisione"

    # criterio: 21-C05
    @pytest.mark.parametrize(("cls", "fixture", "_name"), _STATE_PAYLOADS)
    def test_new_state_matches_old_without_warning(
        self, cls: type, fixture: str, _name: str
    ) -> None:
        facade = _state_facade(cls, load_payload(fixture))
        with warnings.catch_warnings(record=True) as record:
            warnings.simplefilter("always")
            state = facade.workflow_state
        assert record == []
        with pytest.warns(DeprecationWarning, match="pynteracta"):
            old_state = facade.current_workflow_state
        assert state is not None
        assert state.raw == old_state
