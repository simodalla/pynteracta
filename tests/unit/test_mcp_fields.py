# SPDX-License-Identifier: Apache-2.0
"""Validazione e conversione dei campi custom e di screen del server MCP (spec 15)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pytest
from api_helpers import load_payload

from pynteracta.mcp_server.errors import ArgumentError
from pynteracta.mcp_server.fields import (
    CATALOG_TTL_SECONDS,
    CatalogCache,
    FieldSpec,
    read_input_value,
    require_fields,
    specs_from_definition,
    specs_from_screen,
    to_input_value,
    validate_values,
)
from pynteracta.models.facade.communities import FieldType, PostDefinition

_SECRET = "Valore-riservato-uno"


def _specs() -> dict[int, FieldSpec]:
    return specs_from_definition(
        PostDefinition.from_dict(load_payload("post_definition_all_types.json"))
    )


def _screen() -> dict[str, Any]:
    return {
        "id": 5228,
        "name": "Schermata",
        "fieldMetadatas": [
            {
                "id": 5237,
                "label": "Assegnatari",
                "type": 15,
                "enumValues": [],
                "metadata": {
                    "sends_notifications": "true",
                    "generic_entity_list_config_id": "core.user",
                },
                "required": True,
                "validations": [],
            },
            {
                "id": 5233,
                "label": "Tipologia",
                "type": 15,
                "enumValues": [],
                "metadata": {
                    "catalog_id": "22",
                    "generic_entity_list_config_id": "communication.catalog",
                },
                "required": True,
            },
            {
                "id": 5238,
                "label": "Note",
                "type": 11,
                "enumValues": [],
                "metadata": {"generate_post_comment": "true"},
                "required": False,
            },
        ],
    }


def _epoch_ms(iso: str) -> int:
    return int(datetime.fromisoformat(iso).timestamp()) * 1000


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


# --- FieldSpec -------------------------------------------------------------------------------


class TestFieldSpec:
    # criterio: 15-C48
    def test_from_definition(self) -> None:
        specs = _specs()
        assert len(specs) == 18  # noqa: PLR2004
        assert specs[3006].required is True
        assert specs[3006].type_name == "STRING"
        assert specs[3007].enum_ids == frozenset({71, 72})
        catalog = specs[3015]
        assert (catalog.entity_kind, catalog.catalog_id) == ("catalog", 12)
        assert (specs[3016].entity_kind, specs[3016].catalog_id) == ("post", None)
        assert specs[3017].entity_kind == "user"
        assert specs[3017].notifies is True
        assert specs[3018].notifies is False
        assert specs[3011].creates_comment is False
        assert specs[3012].type_name == "FEEDBACK"

    # criterio: 15-C48
    def test_from_screen(self) -> None:
        specs = specs_from_screen(_screen())
        assert specs[5237].notifies is True
        assert specs[5233].catalog_id == 22  # noqa: PLR2004
        assert specs[5238].creates_comment is True
        assert specs[5238].describe() == {
            "id": 5238,
            "label": "Note",
            "type": "DELTA_AREA",
            "required": False,
            "catalog_id": None,
            "notifies": False,
            "creates_comment": True,
        }
        assert specs_from_screen(None) == {}

    # criterio: 15-C48
    def test_fixture_of_the_existing_definition(self) -> None:
        specs = specs_from_definition(
            PostDefinition.from_dict(load_payload("post_definition.json"))
        )
        assert specs[1459].type_name == "FEEDBACK"
        assert specs[1460].required is True

    def test_unknown_type_and_name(self) -> None:
        spec = FieldSpec.from_metadata({"id": 9, "type": 99})
        assert spec.type is None
        assert spec.type_name == "99"
        assert spec.name == "field 9"
        assert FieldSpec.from_metadata({"id": 9}).type_name is None


# --- validazione e conversione ---------------------------------------------------------------

_VALID: list[tuple[int, Any, Any]] = [
    (3001, 5, 5),
    (3002, -(2**60), -(2**60)),
    (3003, 2.5, 2.5),
    (3003, 3, 3),
    (3004, "2026-02-28", "2026-02-28"),
    (3005, "2026-06-30T23:30:00+02:00", _epoch_ms("2026-06-30T21:30:00+00:00")),
    (3005, "2026-06-30T21:30:00Z", _epoch_ms("2026-06-30T21:30:00+00:00")),
    (3006, "abc", "abc"),
    (3007, 71, 71),
    (3008, [81, 82], [81, 82]),
    (3009, "riga\nriga", "riga\nriga"),
    (3010, False, False),
    (3013, 132, 132),
    (3014, "https://example.org/a", {"url": "https://example.org/a"}),
    (
        3014,
        {"url": "http://example.org", "label": "Sito"},
        {"url": "http://example.org", "label": "Sito"},
    ),
    (3015, [5, 6], [5, 6]),
    (3016, [], []),
    (3017, [7], [7]),
    (3001, None, None),
]


class TestValidate:
    # criterio: 15-C45
    @pytest.mark.parametrize(("field_id", "value", "written"), _VALID)
    def test_valid_values_are_converted(self, field_id: int, value: Any, written: Any) -> None:
        assert validate_values(_specs(), {field_id: value}, check_required=False) == {
            field_id: written
        }

    # criterio: 15-C38
    def test_delta_area_becomes_delta(self) -> None:
        written = validate_values(_specs(), {"3011": "**ciao**"}, check_required=False)
        assert json.loads(written[3011]) == {
            "ops": [{"insert": "ciao", "attributes": {"bold": True}}, {"insert": "\n"}]
        }

    # criterio: 15-C18
    @pytest.mark.parametrize(
        ("field_id", "value"),
        [
            (3001, _SECRET),
            (3001, True),
            (3002, 1.5),
            (3003, _SECRET),
            (3003, False),
            (3004, _SECRET),
            (3004, "2026-02-30"),
            (3004, "2026-02-28T10:00:00+01:00"),
            (3005, _SECRET),
            (3005, "2026-06-30T23:30:00"),
            (3005, 1_700_000_000_000),
            (3006, 5),
            (3009, ["x"]),
            (3010, "true"),
            (3010, 1),
            (3011, 5),
            (3014, _SECRET),
            (3014, "example.org/a"),
            (3014, "ftp://example.org/a"),
            (3014, {"url": "https://example.org", "label": 5}),
            (3014, {"url": "https://example.org", "other": _SECRET}),
            (3007, _SECRET),
            (3008, 81),
            (3008, [_SECRET]),
            (3015, 5),
            (3015, [_SECRET]),
            (3016, [True]),
            (3017, {"id": 7}),
        ],
    )
    def test_wrong_type_names_the_field_without_the_value(self, field_id: int, value: Any) -> None:
        specs = _specs()
        with pytest.raises(ArgumentError) as info:
            validate_values(specs, {field_id: value}, check_required=False)
        message = str(info.value)
        assert f"field {field_id} ({specs[field_id].label})" in message
        assert _SECRET not in message
        assert "Valore" not in message

    # criterio: 15-C18
    @pytest.mark.parametrize(("field_id", "value"), [(3007, 79), (3008, [81, 89]), (3013, 1)])
    def test_entry_not_in_the_enum_values(self, field_id: int, value: Any) -> None:
        with pytest.raises(ArgumentError, match="not one of the field's values"):
            validate_values(_specs(), {field_id: value}, check_required=False)

    # criterio: 15-C18
    def test_feedback_and_unknown_types_are_not_writable(self) -> None:
        with pytest.raises(ArgumentError, match=r"field 3012 \(Gradimento\): this field cannot"):
            validate_values(_specs(), {3012: 3}, check_required=False)
        unknown = {9: FieldSpec.from_metadata({"id": 9, "label": "X", "type": 99})}
        with pytest.raises(ArgumentError, match="cannot be written"):
            validate_values(unknown, {9: None}, check_required=False)

    # criterio: 15-C18
    @pytest.mark.parametrize("key", [9999, "9999", "abc", "-3"])
    def test_unknown_field(self, key: Any) -> None:
        with pytest.raises(ArgumentError, match="unknown field"):
            validate_values(_specs(), {key: _SECRET}, check_required=False)

    # criterio: 15-C18
    def test_string_keys_are_field_ids(self) -> None:
        assert validate_values(_specs(), {" 3001 ": 1}, check_required=False) == {3001: 1}

    # criterio: 15-C18
    # criterio: 15-C46
    def test_required_fields(self) -> None:
        specs = _specs()
        values = {3006: "abc", 3015: [5]}
        assert validate_values(specs, values, check_required=True) == values
        with pytest.raises(ArgumentError, match=r"field 3015 \(Tipologia\): the field is required"):
            validate_values(specs, {3006: "abc"}, check_required=True)
        with pytest.raises(ArgumentError, match="required"):
            validate_values(specs, {3006: "", 3015: [5]}, check_required=True)
        with pytest.raises(ArgumentError, match="required"):
            validate_values(specs, {3006: "abc", 3015: []}, check_required=True)
        # Senza il controllo (bozze, modifiche): nessun obbligatorio richiesto.
        assert validate_values(specs, {}, check_required=False) == {}
        assert validate_values(specs, {3015: None}, check_required=False) == {3015: None}

    # criterio: 15-C18
    def test_required_on_the_merged_result(self) -> None:
        specs = _specs()
        require_fields(specs, {3006: "letto", 3015: [5], 3001: None})
        with pytest.raises(ArgumentError, match="3006"):
            require_fields(specs, {3006: None, 3015: [5]})

    # criterio: 15-C18
    def test_catalog_entries_are_checked(self) -> None:
        calls: list[tuple[int, int]] = []

        def check(catalog_id: int, entry_id: int) -> bool:
            calls.append((catalog_id, entry_id))
            return entry_id != 6  # noqa: PLR2004

        assert validate_values(_specs(), {3015: [5]}, check_required=False, catalog_check=check)
        with pytest.raises(ArgumentError, match="entry 6 is not in catalog 12"):
            validate_values(_specs(), {3015: [5, 6]}, check_required=False, catalog_check=check)
        # I GENERIC_ENTITY_LIST di post e di persone controllano solo la forma.
        validate_values(_specs(), {3016: [1], 3017: [2]}, check_required=False, catalog_check=check)
        assert calls == [(12, 5), (12, 5), (12, 6)]


# --- forma d'ingresso -------------------------------------------------------------------------


class TestReadonlyScreenField:
    """Gli screen del workflow sono fuori dalla spec 23: ``readonly`` non vi cambia nulla."""

    # criterio: 15-C33
    # criterio: 15-C48
    def test_readonly_is_not_shown_and_accepts_a_value(self) -> None:
        screen = _screen()
        screen["fieldMetadatas"][2]["readonly"] = True
        specs = specs_from_screen(screen)
        assert specs == specs_from_screen(_screen())
        assert "readonly" not in specs[5238].describe()
        values = validate_values(specs, {"5238": "nota"}, check_required=False)
        assert json.loads(values[5238]) == {"ops": [{"insert": "nota\n"}]}


class TestReadonlyDefinitionField:
    @staticmethod
    def _specs(**extra: Any) -> dict[int, FieldSpec]:
        field = {"id": 1412, "label": "Ticket", "type": 14, "readonly": True, **extra}
        other = {"id": 1413, "label": "Nota", "type": FieldType.STRING, "required": True}
        return specs_from_definition(
            PostDefinition.from_dict({"communityId": 17, "fieldDefinitions": [field, other]})
        )

    # criterio: 23-C09
    def test_flag_comes_from_the_definition(self) -> None:
        specs = self._specs()
        assert specs[1412].readonly is True
        assert specs[1413].readonly is False  # attributo assente
        assert self._specs(readonly=None)[1412].readonly is False

    # criterio: 23-C08
    @pytest.mark.parametrize("value", [f"https://esempio.it/{_SECRET}", None, 5])
    def test_any_value_is_refused_without_repeating_it(self, value: Any) -> None:
        with pytest.raises(ArgumentError) as caught:
            validate_values(self._specs(), {"1412": value}, check_required=False)
        assert str(caught.value) == "field 1412 (Ticket): the field is read-only"

    # criterio: 23-C10
    def test_empty_required_field_is_accepted_only_if_readonly(self) -> None:
        specs = self._specs(required=True)
        require_fields(specs, {1413: "x"})
        assert validate_values(specs, {"1413": "x"}, check_required=True) == {1413: "x"}
        with pytest.raises(ArgumentError, match="field 1413"):
            require_fields(specs, {})


class TestInputValue:
    # criterio: 15-C45
    def test_datetime_epoch_to_local_iso(self) -> None:
        spec = _specs()[3005]
        epoch = _epoch_ms("2026-06-30T21:30:00+00:00")
        shown = to_input_value(spec, epoch)
        assert isinstance(shown, str)
        parsed = datetime.fromisoformat(shown)
        assert parsed.utcoffset() == datetime.fromtimestamp(epoch / 1000).astimezone().utcoffset()
        assert int(parsed.timestamp()) * 1000 == epoch
        with_ms = to_input_value(spec, epoch + 250)
        assert validate_values(_specs(), {3005: with_ms}, check_required=False) == {
            3005: epoch + 250
        }

    # criterio: 15-C45
    def test_link_object_to_url_or_object(self) -> None:
        spec = _specs()[3014]
        assert to_input_value(spec, {"label": None, "url": "https://a.example"}) == (
            "https://a.example"
        )
        assert to_input_value(spec, {"label": "A", "url": "https://a.example"}) == {
            "url": "https://a.example",
            "label": "A",
        }

    # criterio: 15-C38
    @pytest.mark.parametrize(
        "delta",
        [
            [{"insert": "ciao", "attributes": {"bold": True}}, {"insert": "\n"}],
            {"ops": [{"insert": "ciao", "attributes": {"bold": True}}, {"insert": "\n"}]},
            '[{"insert": "ciao", "attributes": {"bold": true}}, {"insert": "\\n"}]',
        ],
    )
    def test_delta_to_markdown(self, delta: Any) -> None:
        assert read_input_value(_specs()[3011], delta) == ("**ciao**", False)

    # criterio: 15-C38
    def test_delta_with_lost_formatting_and_plain_strings(self) -> None:
        spec = _specs()[3011]
        lost = [{"insert": "x", "attributes": {"underline": True}}, {"insert": "\n"}]
        assert read_input_value(spec, lost) == ("x", True)
        assert read_input_value(spec, "testo semplice") == ("testo semplice", False)

    # criterio: 15-C45
    def test_references_become_ids(self) -> None:
        specs = _specs()
        assert to_input_value(specs[3015], [{"id": 5, "label": "x"}, {"id": 6}]) == [5, 6]
        assert to_input_value(specs[3017], [{"id": 7, "firstName": "a"}]) == [7]
        assert to_input_value(specs[3008], [81, 82]) == [81, 82]
        assert to_input_value(specs[3007], {"id": 71}) == 71  # noqa: PLR2004
        assert to_input_value(specs[3013], 131) == 131  # noqa: PLR2004

    # criterio: 15-C45
    def test_other_values_and_null_unchanged(self) -> None:
        specs = _specs()
        assert to_input_value(specs[3004], "2026-02-28") == "2026-02-28"
        assert to_input_value(specs[3006], "abc") == "abc"
        assert to_input_value(specs[3005], None) is None

    # criterio: 15-C45
    @pytest.mark.parametrize(
        ("field_id", "read"),
        [
            (3005, _epoch_ms("2026-06-30T21:30:00+00:00")),
            (3014, {"label": None, "url": "https://a.example"}),
            (3014, {"label": "A", "url": "https://a.example"}),
            (3004, "2026-02-28"),
            (3015, [{"id": 5}, {"id": 6}]),
            (3008, [81]),
            (3010, True),
        ],
    )
    def test_shown_value_round_trips(self, field_id: int, read: Any) -> None:
        specs = _specs()
        shown = to_input_value(specs[field_id], read)
        written = validate_values(specs, {field_id: shown}, check_required=False)[field_id]
        if isinstance(read, dict):
            assert written == {key: value for key, value in read.items() if value is not None}
        elif isinstance(read, list) and read and isinstance(read[0], dict):
            assert written == [item["id"] for item in read]
        else:
            assert written == read


# --- cache dei cataloghi ----------------------------------------------------------------------


class TestCatalogCache:
    # criterio: 15-C18
    def test_reads_once_and_reuses(self) -> None:
        clock = _Clock()
        cache = CatalogCache(clock=clock)
        loads: list[int] = []

        def load(catalog_id: int) -> set[int]:
            loads.append(catalog_id)
            return {1, 2}

        assert cache.contains("local", 12, 1, load)
        clock.now += CATALOG_TTL_SECONDS - 1
        assert cache.contains("local", 12, 2, load)
        assert loads == [12]
        clock.now += 2
        assert cache.contains("local", 12, 1, load)
        assert loads == [12, 12]

    # criterio: 15-C18
    def test_missing_entry_reloads_once(self) -> None:
        cache = CatalogCache(clock=_Clock())
        catalog = {1}
        loads: list[int] = []

        def load(catalog_id: int) -> set[int]:
            loads.append(catalog_id)
            return set(catalog)

        assert cache.contains("local", 12, 1, load)
        catalog.add(3)
        assert cache.contains("local", 12, 3, load)
        assert not cache.contains("local", 12, 4, load)
        assert loads == [12, 12, 12]

    # criterio: 15-C18
    def test_session_keys_are_separate(self) -> None:
        cache = CatalogCache(clock=_Clock())
        seen: list[str] = []
        check_a = cache.checker("sub-a", lambda _c: seen.append("a") or {1})
        check_b = cache.checker("sub-b", lambda _c: seen.append("b") or {2})
        assert check_a(12, 1)
        assert check_b(12, 2)
        assert not check_b(12, 1)
        assert seen == ["a", "b", "b"]
