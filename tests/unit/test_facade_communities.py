# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLR2004
"""Tests for communities and catalogs facade models."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pynteracta.models.facade.catalogs import CatalogEntryList, CatalogList
from pynteracta.models.facade.communities import (
    CommunityDetail,
    CommunityList,
    FieldEnumValue,
    FieldType,
    PostDefinition,
    PostDefinitionMap,
    PostFieldDefinition,
    ViewPostCapabilityLevel,
    WorkflowScreenFieldDefinition,
    WorkflowState,
    WorkflowTransition,
)
from pynteracta.models.generated import external_v2 as generated

_UNKNOWN_TYPE = 999
_COMMUNITY_ID_A = 10
_COMMUNITY_ID_B = 20
_CATALOG_ID_A = 5
_CATALOG_ENTRY_ID = 100
_CATALOG_ENTRY_TOTAL = 10
_PAYLOADS = Path(__file__).resolve().parent.parent / "fixtures" / "payloads"


def _workflow_payload() -> dict[str, Any]:
    """La definizione dei post finta con workflow (spec 20)."""
    path = _PAYLOADS / "post_definition_workflow.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _screen_field(data: dict[str, Any]) -> WorkflowScreenFieldDefinition:
    return WorkflowScreenFieldDefinition.from_raw(
        generated.PostWorkflowDefinitionScreenFieldDTO1.model_validate(data)
    )


def _state(data: dict[str, Any]) -> WorkflowState:
    return WorkflowState.from_raw(generated.PostWorkflowDefinitionStateDTO1.model_validate(data))


def _transition(data: dict[str, Any]) -> WorkflowTransition:
    return WorkflowTransition.from_raw(
        generated.PostWorkflowDefinitionTransitionDTO1.model_validate(data)
    )


class TestFieldType:
    def test_all_values_defined(self) -> None:
        expected = {
            FieldType.INT: "INT",
            FieldType.BIGINT: "BIGINT",
            FieldType.DECIMAL: "DECIMAL",
            FieldType.DATE: "DATE",
            FieldType.DATETIME: "DATETIME",
            FieldType.STRING: "STRING",
            FieldType.ENUM: "ENUM",
            FieldType.ENUM_LIST: "ENUM_LIST",
            FieldType.TEXT_AREA: "TEXT_AREA",
            FieldType.FLAG: "FLAG",
            FieldType.DELTA_AREA: "DELTA_AREA",
            FieldType.FEEDBACK: "FEEDBACK",
            FieldType.HIERARCHICAL_ENUM: "HIERARCHICAL_ENUM",
            FieldType.LINK: "LINK",
            FieldType.GENERIC_ENTITY_LIST: "GENERIC_ENTITY_LIST",
        }
        for ft, name in expected.items():
            assert ft.name == name

    def test_unknown_type_returns_none_via_facade(self) -> None:
        raw = generated.PostFieldDefinitionDTO1(id=1, name="x", label="X", type=_UNKNOWN_TYPE)
        fd = PostFieldDefinition(raw)
        assert fd.type is None
        assert fd.type_raw == _UNKNOWN_TYPE

    def test_none_type_returns_none(self) -> None:
        raw = generated.PostFieldDefinitionDTO1(id=1, name="x", label="X", type=None)
        fd = PostFieldDefinition(raw)
        assert fd.type is None
        assert fd.type_raw is None

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(FieldType.FEEDBACK, FieldType.FEEDBACK), (FieldType.ENUM, FieldType.ENUM)],
    )
    def test_typed_field_type(self, value: FieldType, expected: FieldType) -> None:
        raw = generated.PostFieldDefinitionDTO1(id=1, name="x", label="X", type=value.value)
        fd = PostFieldDefinition(raw)
        assert fd.type == expected


class TestCommunityList:
    def test_from_dict_empty(self) -> None:
        result = CommunityList.from_dict({"communities": []})
        assert result.items_typed == []

    def test_from_dict_with_items(self) -> None:
        data = {"communities": [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]}
        result = CommunityList.from_dict(data)
        assert len(result.items_typed) == 2
        assert result.items_typed[0].id == 1
        assert result.items_typed[1].name == "B"

    def test_items_typed_raw_accessible(self) -> None:
        data = {"communities": [{"id": _CATALOG_ID_A, "name": "X", "description": "desc"}]}
        result = CommunityList.from_dict(data)
        community = result.items_typed[0]
        assert community.raw.id == _CATALOG_ID_A


class TestCommunityDetail:
    def test_from_dict_with_community(self) -> None:
        data = {
            "community": {
                "id": _COMMUNITY_ID_A,
                "name": "Engineering",
                "description": "Eng team",
            }
        }
        result = CommunityDetail.from_dict(data)
        assert result.community is not None
        assert result.community.id == _COMMUNITY_ID_A

    def test_from_dict_null_community(self) -> None:
        result = CommunityDetail.from_dict({"community": None})
        assert result.community is None


class TestPostDefinition:
    def test_field_definitions_typed(self) -> None:
        data = {
            "communityId": _COMMUNITY_ID_A,
            "fieldDefinitions": [
                {"id": 1, "name": "col_1", "label": "Field 1", "type": 6, "required": False}
            ],
            "hashtags": [],
        }
        defn = PostDefinition.from_dict(data)
        assert defn.community_id == _COMMUNITY_ID_A
        assert len(defn.field_definitions) == 1
        fd = defn.field_definitions[0]
        assert fd.label == "Field 1"
        assert fd.type == FieldType.STRING

    def test_hashtags_typed(self) -> None:
        data = {
            "communityId": _COMMUNITY_ID_A,
            "fieldDefinitions": [],
            "hashtags": [{"id": 1, "name": "tag1", "deleted": False}],
        }
        defn = PostDefinition.from_dict(data)
        hashtags = defn.hashtags
        assert hashtags is not None
        assert hashtags[0].name == "tag1"

    def test_empty_hashtags_returns_none(self) -> None:
        data = {"communityId": _COMMUNITY_ID_A, "fieldDefinitions": [], "hashtags": []}
        defn = PostDefinition.from_dict(data)
        assert defn.hashtags is None


class TestPostDefinitionMap:
    def test_integer_keys(self) -> None:
        data = {
            "communityPostDefinitionMap": {
                "10": {"communityId": _COMMUNITY_ID_A, "fieldDefinitions": [], "hashtags": []},
                "20": {"communityId": _COMMUNITY_ID_B, "fieldDefinitions": [], "hashtags": []},
            }
        }
        defn_map = PostDefinitionMap.from_dict(data)
        defs = defn_map.definitions
        assert _COMMUNITY_ID_A in defs
        assert _COMMUNITY_ID_B in defs
        assert isinstance(next(iter(defs.keys())), int)

    def test_empty_map(self) -> None:
        defn_map = PostDefinitionMap.from_dict({"communityPostDefinitionMap": None})
        assert defn_map.definitions == {}


class TestCatalogFacades:
    def test_catalog_list_from_dict(self) -> None:
        data = {
            "catalogs": [
                {"id": _CATALOG_ID_A, "name": "Departments", "paged": False},
                {"id": 8, "name": "Locations", "paged": True},
            ]
        }
        result = CatalogList.from_dict(data)
        assert len(result.items_typed) == 2
        assert result.items_typed[0].id == _CATALOG_ID_A
        assert result.items_typed[1].paged is True

    def test_catalog_entry_list_pagination(self) -> None:
        data = {
            "items": [{"id": _CATALOG_ENTRY_ID, "label": "Eng", "externalId": "ENG"}],
            "nextPageToken": "tok",
            "totalItemsCount": _CATALOG_ENTRY_TOTAL,
        }
        result = CatalogEntryList.from_dict(data)
        assert result.next_page_token == "tok"
        assert result.total_items_count == _CATALOG_ENTRY_TOTAL
        assert len(result.items_typed) == 1
        entry = result.items_typed[0]
        assert entry.id == _CATALOG_ENTRY_ID
        assert entry.label == "Eng"
        assert entry.external_id == "ENG"

    def test_catalog_entry_list_empty(self) -> None:
        result = CatalogEntryList.from_dict({"items": [], "nextPageToken": None})
        assert result.items_typed == []
        assert result.next_page_token is None


class TestViewPostCapabilityLevel:
    # criterio: 09-C03
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("private", ViewPostCapabilityLevel.PRIVATE),
            ("Private", ViewPostCapabilityLevel.PRIVATE),
            ("PRIVATE", ViewPostCapabilityLevel.PRIVATE),
            ("public", ViewPostCapabilityLevel.PUBLIC),
            ("all", ViewPostCapabilityLevel.ALL),
            (ViewPostCapabilityLevel.ALL, ViewPostCapabilityLevel.ALL),
        ],
    )
    def test_accepted_values(self, value: object, expected: ViewPostCapabilityLevel) -> None:
        assert ViewPostCapabilityLevel(value) is expected
        assert expected.value == expected.name

    # criterio: 09-C04
    @pytest.mark.parametrize("value", ["privato", "", 42, None])
    def test_invalid_values_raise(self, value: object) -> None:
        with pytest.raises(ValueError, match="is not a valid ViewPostCapabilityLevel"):
            ViewPostCapabilityLevel(value)


class TestWorkflowScreenFieldDefinition:
    # criterio: 20-C02
    def test_known_type_and_enum_values(self) -> None:
        field = _screen_field(_workflow_payload()["workflowDefinition"]["screenFieldMetadatas"][0])
        assert field.id == 2201
        assert field.label == "Esito"
        assert field.type is FieldType.ENUM
        assert field.type_raw == 7
        assert isinstance(field.raw, generated.PostWorkflowDefinitionScreenFieldDTO1)
        values = field.enum_values
        assert all(isinstance(value, FieldEnumValue) for value in values)
        assert [value.id for value in values] == [601, 602, 603]
        assert values[0].label == "Approvato"
        assert values[0].external_id == "ok"
        assert values[2].parent_ids == [601]
        assert [value.deleted for value in values] == [False, False, True]

    # criterio: 20-C02
    def test_unknown_type_keeps_raw_value(self) -> None:
        field = _screen_field(_workflow_payload()["workflowDefinition"]["screenFieldMetadatas"][2])
        assert field.type is None
        assert field.type_raw == 99
        assert field.enum_values == []

    # criterio: 20-C02
    def test_missing_type(self) -> None:
        field = _screen_field({"id": 1, "label": "Senza tipo"})
        assert field.type is None
        assert field.type_raw is None
        assert field.enum_values == []


class TestWorkflowState:
    # criterio: 20-C03
    def test_all_properties(self) -> None:
        state = _state(_workflow_payload()["workflowDefinition"]["states"][0])
        assert state.id == 31
        assert state.name == "Bozza"
        assert state.external_id == "bozza"
        assert state.initial is True
        assert state.terminal is False
        assert state.deleted is False
        assert state.metadata == {"colore": "grigio"}
        assert isinstance(state.raw, generated.PostWorkflowDefinitionStateDTO1)

    # criterio: 20-C03
    def test_minimal_state(self) -> None:
        state = _state({"id": 1})
        assert state.id == 1
        assert state.name is None
        assert state.external_id is None
        assert state.initial is None
        assert state.terminal is None
        assert state.deleted is None
        assert state.metadata is None


class TestWorkflowTransition:
    # criterio: 20-C04
    def test_with_states_and_screen(self) -> None:
        transition = _transition(_workflow_payload()["workflowDefinition"]["transitions"][0])
        assert transition.id == 41
        assert transition.name == "Invia in revisione"
        assert transition.external_id == "invia"
        assert isinstance(transition.from_state, WorkflowState)
        assert isinstance(transition.to_state, WorkflowState)
        assert (transition.from_state.id, transition.from_state.name) == (31, "Bozza")
        assert (transition.to_state.id, transition.to_state.name) == (32, "In revisione")
        assert transition.has_screen is True
        assert isinstance(transition.raw, generated.PostWorkflowDefinitionTransitionDTO1)

    # criterio: 20-C04
    def test_without_from_state_and_null_screen(self) -> None:
        transition = _transition(_workflow_payload()["workflowDefinition"]["transitions"][2])
        assert transition.from_state is None
        assert transition.to_state is not None
        assert transition.to_state.name == "Chiuso"
        assert transition.has_screen is False

    # criterio: 20-C04
    def test_without_screen_key(self) -> None:
        transition = _transition({"id": 9, "name": "Senza screen"})
        assert transition.from_state is None
        assert transition.to_state is None
        assert transition.has_screen is False
