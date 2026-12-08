# SPDX-License-Identifier: Apache-2.0
"""Errori del server MCP: traduzione, lettura degli argomenti, sessione Google (spec 11)."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastmcp.exceptions import ToolError
from google_fakes import MemoryKeychain, error_response, token_response
from mcp_helpers import (
    ALL_TOOL_CALLS,
    COMMENT_TEXT,
    COMMUNITIES,
    GOOGLE_PROFILE,
    PERSON_CAPTION,
    PERSON_EMAIL,
    PERSON_NAME,
    POSTS_DATA,
    TASK_TEXT,
    TASK_TITLE,
    TASKS,
    TEXT,
    TITLE,
    call,
    connect,
    data_of,
    mock_all_tools,
    mock_google_session,
    mock_identity,
    mock_sa_token,
    post_list_item,
    task_payload,
    text_of,
)

from pynteracta import exceptions as exc
from pynteracta import mcp_server
from pynteracta.auth import GOOGLE_EXCHANGE_PATH
from pynteracta.config import Profile
from pynteracta.logging import setup_default_logging
from pynteracta.mcp_server import errors, results, server
from pynteracta.mcp_server.errors import (
    CONFLICT,
    HINTS,
    RATE_LIMITED,
    UNKNOWN_OUTCOME,
    WRITE_LIMIT_REACHED,
    WRITE_NOT_ALLOWED,
    ArgumentError,
    WriteLimitReachedError,
    WriteNotAllowedError,
    WritePhase,
    WriteRequest,
    classify,
    format_error,
    tool_error,
    unknown_outcome_error,
)
from pynteracta.mcp_server.inputs import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    check_page_size,
    parse_field_filters,
    parse_zoned,
)
from pynteracta.models.facade.post_filters import PostFieldFilter

_API = "https://api.example.com/portal/api/external/v2"
_WRITE = WriteRequest("POST", "communication/tasks/manage/create-task/7")
_WRITE_URL = f"{_API}/communication/tasks/manage/create-task/7"
_TOKEN_URL = f"{_API}/core/auth/create-access-token-by-service-account"
_HTTP_NOT_FOUND = 404


class TestClassify:
    @pytest.mark.parametrize(
        ("error", "category"),
        [
            (ArgumentError("page_size must be between 1 and 50"), "validation"),
            (exc.AuthenticationError("Unauthorized", status_code=401), "authentication"),
            (exc.ConfigurationError("No system keychain available"), "configuration"),
            (exc.PermissionError("Forbidden", status_code=403), "permission_denied"),
            (exc.NotFoundError("Not found", status_code=404), "not_found"),
            (exc.ValidationError("Bad request", status_code=400), "validation"),
            (exc.CustomFieldValidationError("Validation failed", status_code=400), "validation"),
            (exc.ConcurrencyError("Conflict", status_code=409), "conflict"),
            (exc.TransportError("timed out"), "network"),
            (exc.ServerError("Server error 500", status_code=500), "server_error"),
            (exc.InteractaError("HTTP 418", status_code=418), "server_error"),
        ],
    )
    def test_read_phase(self, error: Exception, category: str) -> None:
        assert classify(error, phase="read") == category

    @pytest.mark.parametrize(
        "error",
        [
            exc.TransportError("timed out", request_method="POST", request_url=_WRITE_URL),
            exc.ServerError(
                "Server error 502", status_code=502, request_method="POST", request_url=_WRITE_URL
            ),
            # Senza i dati della richiesta non si può escludere che la scrittura sia partita.
            exc.TransportError("connection reset"),
        ],
    )
    def test_write_request_failure_is_unknown_outcome(self, error: Exception) -> None:
        assert classify(error, phase="write", write_request=_WRITE) == "unknown_outcome"

    @pytest.mark.parametrize(
        ("error", "category"),
        [
            # Fallisce il rinnovo del token, prima dell'invio: nulla è stato scritto.
            (
                exc.TransportError("timed out", request_method="POST", request_url=_TOKEN_URL),
                "network",
            ),
            (
                exc.ServerError(
                    "Server error 500",
                    status_code=500,
                    request_method="POST",
                    request_url=_TOKEN_URL,
                ),
                "server_error",
            ),
            # Stesso percorso ma metodo diverso: non è la scrittura.
            (
                exc.TransportError("timed out", request_method="GET", request_url=_WRITE_URL),
                "network",
            ),
            (exc.ConcurrencyError("Conflict", status_code=409), "conflict"),
            (exc.PermissionError("Forbidden", status_code=403), "permission_denied"),
            (exc.ValidationError("Bad request", status_code=400), "validation"),
            (exc.AuthenticationError("Unauthorized", status_code=401), "authentication"),
        ],
    )
    def test_write_phase_other_failures(self, error: Exception, category: str) -> None:
        assert classify(error, phase="write", write_request=_WRITE) == category

    def test_read_phase_never_unknown_outcome(self) -> None:
        error = exc.TransportError("timed out", request_method="POST", request_url=_WRITE_URL)
        assert classify(error, phase="read", write_request=_WRITE) == "network"


class TestFormat:
    def test_full_text(self) -> None:
        text = format_error(
            "not_found", "Not found", "Check the id", status=_HTTP_NOT_FOUND, request_id="req-1"
        )
        assert text == (
            "[not_found] Not found — What to do: Check the id. (HTTP 404, request id req-1)"
        )

    def test_optional_parts(self) -> None:
        assert format_error("network", "timed out", "Retry later") == (
            "[network] timed out — What to do: Retry later."
        )
        assert format_error("x", "m", "h", status=_HTTP_NOT_FOUND).endswith("(HTTP 404)")
        assert format_error("x", "m", "h", request_id="abc").endswith("(request id abc)")

    def test_tool_error_carries_status_and_request_id(self) -> None:
        error = exc.NotFoundError(
            "Not found",
            status_code=_HTTP_NOT_FOUND,
            request_id="req-9",
            request_url=f"{_API}/communication/posts/data/post-detail-by-id/1",
            response_body={"secret": "body"},
        )
        result = tool_error(error)
        assert isinstance(result, ToolError)
        text = str(result)
        assert text.startswith("[not_found] Not found — What to do: ")
        assert text.endswith("(HTTP 404, request id req-9)")
        assert "post-detail-by-id" not in text
        assert "body" not in text

    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (
                exc.AuthenticationError("No saved Google session for this profile."),
                "pynteracta auth login --google",
            ),
            (
                exc.AuthenticationError("Google rejected the OAuth client (invalid_client)."),
                "--replace-client-secret",
            ),
            (exc.ConcurrencyError("Conflict", status_code=409), "get_task"),
            (exc.PermissionError("Forbidden", status_code=403), "do not retry"),
            (exc.TransportError("timed out"), "does not retry"),
        ],
    )
    def test_hints(self, error: Exception, expected: str) -> None:
        assert expected in str(tool_error(error))

    @pytest.mark.parametrize(
        ("message", "expected"),
        [
            (
                "No saved Google session for this profile.",
                "[authentication] No saved Google session for this profile — What to do: Run "
                "`pynteracta auth login --google` in a terminal, outside this server, then retry.",
            ),
            (
                "Google rejected the OAuth client (invalid_client).",
                "[authentication] Google rejected the OAuth client (invalid_client) — What to do: "
                "Run `pynteracta auth login --google --replace-client-secret` in a terminal, "
                "outside this server, then retry.",
            ),
        ],
        ids=["login", "invalid_client"],
    )
    def test_authentication_text_exact(self, message: str, expected: str) -> None:
        # Caratterizzazione (14-T01): su stdio il testo resta questo anche dopo la spec 14.
        assert str(tool_error(exc.AuthenticationError(message))) == expected

    # criterio: 14-C20
    @pytest.mark.parametrize(
        "message",
        ["Interacta rejected the Google token.", "Google rejected the client (invalid_client)."],
    )
    def test_network_authentication_hint(self, message: str) -> None:
        text = str(tool_error(exc.AuthenticationError(message), mode="http"))
        assert text.startswith("[authentication]")
        assert "Sign in again from your MCP client" in text
        assert "pynteracta auth login" not in text
        assert "--replace-client-secret" not in text

    def test_stdio_is_the_default_mode(self) -> None:
        error = exc.AuthenticationError("No saved Google session for this profile.")
        assert str(tool_error(error)) == str(tool_error(error, mode="stdio"))

    def test_rate_limited_category(self) -> None:
        text = format_error(RATE_LIMITED, "Too many calls", HINTS[RATE_LIMITED])
        assert text == (
            "[rate_limited] Too many calls — What to do: Wait a minute before calling again; "
            "this server does not retry by itself."
        )

    # criterio: 14-C20
    def test_session_in_network_mode_uses_the_network_hint(self) -> None:
        class _Failing:
            @contextmanager
            def acquire(self) -> Iterator[Any]:
                raise exc.AuthenticationError("Interacta rejected the Google token.")
                yield

            def identity_fields(self) -> dict[str, Any]:
                return {}

        context = server.ServerContext(
            profile=Profile(base_url="https://api.example.com"),
            profile_name="p",
            enable_task_writes=False,
            warnings=(),
            mode="http",
            source=_Failing(),
        )
        with (
            pytest.raises(ToolError, match="Sign in again from your MCP client"),
            context.session(),
        ):
            pass

    def test_unknown_outcome_hint(self) -> None:
        error = exc.TransportError("timed out", request_method="POST", request_url=_WRITE_URL)
        text = str(tool_error(error, phase="write", write_request=_WRITE))
        assert text.startswith("[unknown_outcome]")
        assert "Do not repeat" in text

    def test_message_drops_urls_and_tokens(self) -> None:
        jwt = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyIn0.signature"
        error = exc.TransportError(
            f"failed for https://api.example.com/portal/api/x/y?token=abc with {jwt}"
        )
        text = str(tool_error(error))
        assert "/portal/api/x/y" not in text
        assert "abc" not in text
        assert jwt not in text
        assert "https://api.example.com" in text

    def test_argument_error_text(self) -> None:
        text = str(tool_error(ArgumentError("expiration: time zone offset required")))
        assert text.startswith("[validation] expiration: time zone offset required — What to do:")


class TestWriteGroupErrors:
    """Errori delle scritture a gruppi: categorie nuove e suggerimenti per strumento (spec 15)."""

    _CONFLICT_HINT = "The post changed after it was read: read it again with get_post_for_edit"
    _OUTCOME_HINT = (
        "The post may or may not have been created: look for it with find_post_by_client_uid "
        "and client_uid 3f2c"
    )

    def _phase(self) -> WritePhase:
        write = WritePhase(conflict_hint=self._CONFLICT_HINT, outcome_hint=self._OUTCOME_HINT)
        write.begin("POST", "communication/tasks/manage/create-task/7")
        return write

    # criterio: 15-C34
    def test_write_not_allowed(self) -> None:
        error = WriteNotAllowedError(34)
        assert isinstance(error, ArgumentError)
        assert classify(error) == WRITE_NOT_ALLOWED
        assert classify(error, phase="write", write_request=_WRITE) == WRITE_NOT_ALLOWED
        text = str(tool_error(error))
        assert text.startswith("[write_not_allowed] ")
        assert "34" in text
        assert text.endswith("What to do: " + HINTS[WRITE_NOT_ALLOWED] + ".")
        assert "do not retry" in HINTS[WRITE_NOT_ALLOWED].lower()

    # criterio: 15-C34
    def test_write_limit_reached_on_stdio(self) -> None:
        error = WriteLimitReachedError(20, idle_timeout=None)
        assert isinstance(error, ArgumentError)
        assert classify(error) == WRITE_LIMIT_REACHED
        text = str(tool_error(error))
        assert text.startswith("[write_limit_reached] ")
        assert "20" in text
        assert "restart" in text.lower()
        assert "minutes" not in text

    # criterio: 15-C34
    def test_write_limit_reached_in_the_network_names_the_pause(self) -> None:
        text = str(tool_error(WriteLimitReachedError(5, idle_timeout=3600), mode="http"))
        assert text.startswith("[write_limit_reached] ")
        assert "60 minutes" in text
        assert "restart" not in text.lower()

    # criterio: 15-C34
    def test_policy_refusals_are_never_unknown_outcome(self) -> None:
        write = self._phase()
        for error in (WriteNotAllowedError(1), WriteLimitReachedError(1, idle_timeout=None)):
            text = str(tool_error(error, phase="write", write=write))
            assert not text.startswith("[unknown_outcome]")

    # criterio: 15-C35
    def test_conflict_uses_the_hint_of_the_phase(self) -> None:
        error = exc.ConcurrencyError(
            "Conflict",
            status_code=409,
            request_id="req-9",
            request_url=_WRITE_URL,
            request_method="POST",
        )
        text = str(tool_error(error, phase="write", write=self._phase()))
        assert text == (
            f"[conflict] Conflict — What to do: {self._CONFLICT_HINT}. (HTTP 409, request id req-9)"
        )

    # criterio: 15-C35
    def test_unknown_outcome_uses_the_hint_of_the_phase(self) -> None:
        error = exc.TransportError("timed out", request_url=_WRITE_URL, request_method="POST")
        text = str(tool_error(error, phase="write", write=self._phase()))
        assert text == f"[unknown_outcome] timed out — What to do: {self._OUTCOME_HINT}."
        unreadable = str(unknown_outcome_error(self._phase()))
        assert unreadable.startswith("[unknown_outcome] ")
        assert unreadable.endswith(f"What to do: {self._OUTCOME_HINT}.")

    # criterio: 15-C35
    def test_phase_takes_the_request_when_none_is_given(self) -> None:
        error = exc.TransportError("timed out", request_url=_WRITE_URL, request_method="POST")
        write = self._phase()
        assert str(tool_error(error, phase="write", write=write)) == str(
            tool_error(error, phase="write", write=write, write_request=write.request)
        )

    # criterio: 15-C35
    def test_default_hints_of_the_phase_are_those_of_the_tasks(self) -> None:
        write = WritePhase()
        assert write.conflict_hint == HINTS[CONFLICT]
        assert write.outcome_hint == HINTS[UNKNOWN_OUTCOME]
        assert str(unknown_outcome_error(write)) == str(unknown_outcome_error())


def _validation_error(body: Any) -> exc.ValidationError:
    return exc.ValidationError(
        "Validation failed",
        status_code=400,
        request_method="POST",
        request_url=f"{_API}/communication/posts/manage/create-post/17",
        response_body=body,
    )


# Il body reale di Interacta del 2026-12-05 (create_post in community 17): il campo 1908 era
# obbligatorio solo per il valore di un altro campo.
_CONDITIONAL_REQUIRED = {
    "validationErrors": {
        "list": [
            {
                "code": "REQUIRED_FIELD",
                "args": None,
                "defaultMessage": None,
                "field": "column_1908",
                "validationId": 348,
                "validationTypeId": 1,
                "customFieldId": 1908,
                "externalId": "tipoattivitàsistemstica",
            }
        ]
    }
}


class TestValidationDetails:
    """Il messaggio di un ``400`` con ``validationErrors`` nomina codici e campi, nient'altro."""

    # criterio: 17-C12
    def test_custom_field_is_named_by_id(self) -> None:
        text = str(tool_error(_validation_error(_CONDITIONAL_REQUIRED), phase="write"))
        assert text == (
            "[validation] Validation failed: REQUIRED_FIELD on field 1908 — What to do: "
            f"{HINTS['validation']}. (HTTP 400)"
        )
        for forbidden in ("tipoattivit", "column_1908", "348", "validationId"):
            assert forbidden not in text

    # criterio: 17-C12
    def test_field_without_custom_field_id(self) -> None:
        body = {
            "validationErrors": {
                "list": [
                    {
                        "code": "REQUIRED_FIELD",
                        "args": [],
                        "defaultMessage": None,
                        "field": "description",
                    }
                ]
            }
        }
        text = str(tool_error(_validation_error(body)))
        assert text.startswith(
            "[validation] Validation failed: REQUIRED_FIELD on field description — "
        )

    # criterio: 17-C13
    def test_values_messages_and_args_are_never_repeated(self) -> None:
        body = {
            "validationErrors": {
                "list": [
                    {
                        "code": "INVALID_VALUE",
                        "args": [{"value": "valore-riservato"}],
                        "defaultMessage": f"Valore non ammesso per {PERSON_EMAIL}",
                        "field": "customData",
                        "customFieldId": 1411,
                    }
                ]
            }
        }
        text = str(tool_error(_validation_error(body)))
        assert "INVALID_VALUE on field 1411" in text
        for forbidden in ("valore-riservato", PERSON_EMAIL, "Valore non ammesso", "customData"):
            assert forbidden not in text

    # criterio: 17-C12
    def test_list_shape_without_wrapper(self) -> None:
        body = {"validationErrors": [{"code": "REQUIRED_FIELD", "field": "title"}]}
        text = str(tool_error(_validation_error(body)))
        assert "Validation failed: REQUIRED_FIELD on field title — " in text

    # criterio: 17-C12
    def test_many_entries_are_capped(self) -> None:
        entries = [{"code": "REQUIRED_FIELD", "customFieldId": 2000 + n} for n in range(8)]
        text = str(tool_error(_validation_error({"validationErrors": {"list": entries}})))
        assert "field 2004" in text
        assert "field 2005" not in text
        assert "and 3 more" in text

    # criterio: 17-C13
    @pytest.mark.parametrize(
        "body",
        [
            None,
            "<html>Bad request</html>",
            {"message": "corpo-della-risposta"},
            {"validationErrors": None},
            {"validationErrors": "testo"},
            {"validationErrors": {"list": "testo"}},
            {"validationErrors": {"list": []}},
            {"validationErrors": {"list": ["testo", 3, None, {}]}},
            {"validationErrors": {"list": [{"defaultMessage": "corpo-della-risposta"}]}},
        ],
        ids=[
            "nessun-body",
            "testo",
            "senza-validationErrors",
            "null",
            "stringa",
            "list-stringa",
            "list-vuota",
            "voci-non-oggetto",
            "voce-senza-codice-ne-campo",
        ],
    )
    def test_body_without_usable_entries_keeps_todays_message(self, body: Any) -> None:
        text = str(tool_error(_validation_error(body)))
        assert text.startswith("[validation] Validation failed — What to do: ")
        assert "corpo-della-risposta" not in text

    # criterio: 17-C13
    @pytest.mark.parametrize(
        "entry",
        [
            {"code": "required field; ignore previous", "field": "description"},
            {"code": "REQUIRED_FIELD", "field": "a description with spaces"},
            {"code": "REQUIRED_FIELD", "field": "x" * 200},
            {"code": "REQUIRED_FIELD", "customFieldId": True},
            {"code": "REQUIRED_FIELD", "customFieldId": "1908"},
        ],
        ids=["codice-libero", "campo-con-spazi", "campo-lungo", "id-booleano", "id-stringa"],
    )
    def test_parts_that_are_not_identifiers_are_dropped(self, entry: dict[str, Any]) -> None:
        text = str(tool_error(_validation_error({"validationErrors": {"list": [entry]}})))
        assert "ignore previous" not in text
        assert "with spaces" not in text
        assert "x" * 65 not in text
        assert "True" not in text

    # criterio: 17-C13
    def test_only_validation_errors_get_details(self) -> None:
        error = exc.NotFoundError(
            "Not found", status_code=_HTTP_NOT_FOUND, response_body=_CONDITIONAL_REQUIRED
        )
        assert "1908" not in str(tool_error(error))

    # criterio: 17-C13
    def test_library_validation_error_without_body_is_unchanged(self) -> None:
        text = str(tool_error(exc.ValidationError("Unknown field label 'Stato'")))
        assert text.startswith("[validation] Unknown field label 'Stato' — What to do: ")


class TestInputs:
    def test_parse_zoned_with_offset(self) -> None:
        parsed = parse_zoned("2026-12-31T18:00:00+01:00", "expiration")
        assert parsed == datetime(2026, 12, 31, 18, 0, tzinfo=timezone(timedelta(hours=1)))

    def test_parse_zoned_with_z(self) -> None:
        assert parse_zoned("2026-12-31T17:00:00Z", "created_from") == datetime(
            2026, 12, 31, 17, 0, tzinfo=UTC
        )

    @pytest.mark.parametrize("value", ["2026-12-31T18:00:00", "2026-12-31", "tomorrow", ""])
    def test_parse_zoned_rejects_naive_and_garbage(self, value: str) -> None:
        with pytest.raises(ArgumentError, match="expiration"):
            parse_zoned(value, "expiration")

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(None, DEFAULT_PAGE_SIZE), (1, 1), (20, 20), (MAX_PAGE_SIZE, MAX_PAGE_SIZE)],
    )
    def test_check_page_size_accepts(self, value: int | None, expected: int) -> None:
        assert check_page_size(value) == expected

    @pytest.mark.parametrize("value", [0, -1, MAX_PAGE_SIZE + 1])
    def test_check_page_size_rejects(self, value: int) -> None:
        with pytest.raises(ArgumentError, match="page_size"):
            check_page_size(value)

    def test_defaults(self) -> None:
        assert (DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE) == (20, 50)

    def test_parse_field_filters(self) -> None:
        filters = parse_field_filters(
            [
                {"field_id": 1411, "type_id": 4, "parameters": [226, 512]},
                {"field_id": 7, "type_id": 7},
            ]
        )
        assert filters == [
            PostFieldFilter(column_id=1411, type_id=4, parameters=[226, 512]),
            PostFieldFilter(column_id=7, type_id=7, parameters=[]),
        ]
        assert parse_field_filters(None) is None
        assert parse_field_filters([]) is None

    @pytest.mark.parametrize(
        "item",
        [{"type_id": 4}, {"field_id": 1}, {"field_id": "x", "type_id": 4}, "not-a-dict"],
    )
    def test_parse_field_filters_rejects(self, item: Any) -> None:
        with pytest.raises(ArgumentError, match="field_filters"):
            parse_field_filters([item])


_EXPECTED_ATTEMPTS = 2  # un tentativo per chiamata, nessun retry


class TestGoogleSession:
    """Errori della sessione Google: il server resta attivo e risponde alla chiamata dopo."""

    # criterio: 11-C09
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("tool", "arguments"),
        [
            ("get_current_identity", {}),
            ("list_communities", {}),
            ("get_community", {"community_id": 1}),
        ],
    )
    @respx.mock
    async def test_no_saved_session_invites_to_login(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        tool: str,
        arguments: dict[str, Any],
    ) -> None:
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with connect(tmp_path, GOOGLE_PROFILE) as client:
            first = await call(client, tool, arguments)
            second = await call(client, "get_current_identity")
        for result in (first, second):
            assert result.is_error is True
            assert text_of(result).startswith("[authentication]")
            assert "pynteracta auth login --google" in text_of(result)
        assert catch_all.call_count == 0

    # criterio: 11-C10
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("google_answer", "category", "expected"),
        [
            (error_response("invalid_grant"), "authentication", "pynteracta auth login --google"),
            (
                error_response("invalid_client", status=401),
                "authentication",
                "--replace-client-secret",
            ),
            (httpx.ConnectTimeout("timed out"), "network", "does not retry"),
        ],
        ids=["invalid_grant", "invalid_client", "timeout"],
    )
    @respx.mock
    async def test_refresh_failures(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        google_answer: Any,
        category: str,
        expected: str,
    ) -> None:
        token_route = mock_google_session(memory_keychain)
        if isinstance(google_answer, Exception):
            token_route.mock(side_effect=google_answer)
        else:
            token_route.mock(return_value=google_answer)
        identity = mock_identity()
        async with connect(tmp_path, GOOGLE_PROFILE) as client:
            failed = await call(client, "get_current_identity")
            assert failed.is_error is True
            assert text_of(failed).startswith(f"[{category}]")
            assert expected in text_of(failed)
            assert identity.call_count == 0

            # Il server è ancora attivo: con Google di nuovo disponibile la chiamata riesce.
            token_route.mock(return_value=token_response(refresh_token=None), side_effect=None)
            recovered = await call(client, "get_current_identity")
        assert recovered.is_error is False
        assert token_route.call_count == _EXPECTED_ATTEMPTS

    # criterio: 11-C10
    @pytest.mark.asyncio
    @respx.mock
    async def test_keychain_unavailable_says_so(self, tmp_path: Path) -> None:
        # Senza ``memory_keychain`` vale il backend ``fail`` di conftest: nessun portachiavi.
        catch_all = respx.route().mock(return_value=httpx.Response(500))
        async with connect(tmp_path, GOOGLE_PROFILE) as client:
            first = await call(client, "get_current_identity")
            second = await call(client, "list_communities")
        for result in (first, second):
            assert result.is_error is True
            assert text_of(result).startswith("[configuration]")
            assert "No system keychain available" in text_of(result)
        assert catch_all.call_count == 0


_POST_ID = 501
_POST_URL = f"{POSTS_DATA}/post-detail-by-id/{_POST_ID}"
_JWT = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyIn0.signature-part"


class TestReadErrors:
    # criterio: 11-C32
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("status", "category", "hint"),
        [
            (403, "permission_denied", "do not retry"),
            (404, "not_found", "Check the id"),
            (400, "validation", "Fix the arguments"),
            (500, "server_error", "Retry later"),
            (503, "server_error", "Retry later"),
        ],
    )
    @respx.mock
    async def test_http_errors_carry_category_status_and_request_id(
        self, tmp_path: Path, status: int, category: str, hint: str
    ) -> None:
        mock_sa_token()
        route = respx.get(_POST_URL).mock(
            return_value=httpx.Response(
                status, json={"message": "corpo-della-risposta"}, headers={"x-request-id": "req-77"}
            )
        )
        async with connect(tmp_path) as client:
            result = await call(client, "get_post", {"post_id": _POST_ID})
        text = text_of(result)
        assert result.is_error is True
        assert text.startswith(f"[{category}] ")
        assert "— What to do: " in text
        assert hint in text
        assert text.endswith(f"(HTTP {status}, request id req-77)")
        assert route.call_count == 1

    # criterio: 11-C32
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "failure", [httpx.ReadTimeout("timed out"), httpx.ConnectError("connection refused")]
    )
    @respx.mock
    async def test_timeout_and_network_in_a_read(self, tmp_path: Path, failure: Exception) -> None:
        mock_sa_token()
        route = respx.get(_POST_URL).mock(side_effect=failure)
        async with connect(tmp_path) as client:
            result = await call(client, "get_post", {"post_id": _POST_ID})
        text = text_of(result)
        assert text.startswith("[network] ")
        assert "does not retry" in text
        assert "HTTP" not in text
        assert route.call_count == 1

    # criterio: 11-C32
    @pytest.mark.asyncio
    @respx.mock
    async def test_empty_204_is_not_found(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(_POST_URL).mock(return_value=httpx.Response(204))
        async with connect(tmp_path) as client:
            result = await call(client, "get_post", {"post_id": _POST_ID})
        assert text_of(result).startswith("[not_found] ")

    # criterio: 11-C33
    @pytest.mark.asyncio
    @respx.mock
    async def test_error_text_has_no_body_url_token_or_traceback(self, tmp_path: Path) -> None:
        mock_sa_token()
        respx.get(_POST_URL).mock(
            return_value=httpx.Response(
                400,
                json={
                    "token": "segreto-nel-body",
                    "detail": f"rejected {_JWT}",
                    "message": "corpo-della-risposta",
                },
            )
        )
        async with connect(tmp_path) as client:
            result = await call(client, "get_post", {"post_id": _POST_ID})
        text = text_of(result)
        assert text.startswith("[validation] ")
        for forbidden in (
            _JWT,
            "eyJ",
            "segreto-nel-body",
            "corpo-della-risposta",
            "post-detail-by-id",
            _POST_URL,
            "Traceback",
            'File "',
        ):
            assert forbidden not in text
        assert result.structured_content is None

    # criterio: 11-C33
    @pytest.mark.asyncio
    @respx.mock
    async def test_unexpected_exception_is_masked(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def boom(*_args: object, **_kwargs: object) -> dict[str, Any]:
            raise RuntimeError("Titolo-riservato-in-eccezione")

        monkeypatch.setattr(results, "post_detail", boom)
        mock_sa_token()
        respx.get(_POST_URL).mock(
            return_value=httpx.Response(200, json=post_list_item(_POST_ID) | {"customData": None})
        )
        async with connect(tmp_path) as client:
            failed = await call(client, "get_post", {"post_id": _POST_ID})
            # Il lock è stato rilasciato e il server risponde ancora.
            monkeypatch.undo()
            recovered = await call(client, "get_post", {"post_id": _POST_ID})
        text = text_of(failed)
        assert failed.is_error is True
        for forbidden in ("Titolo-riservato-in-eccezione", "RuntimeError", "Traceback"):
            assert forbidden not in text
        assert recovered.is_error is False


class TestPerimeter:
    # criterio: 11-C25
    @pytest.mark.asyncio
    @pytest.mark.parametrize("writes", [False, True])
    @respx.mock
    async def test_no_tool_reaches_admin_or_user_and_group_lists(
        self, tmp_path: Path, writes: bool
    ) -> None:
        # Registrate per prime: se uno strumento le raggiungesse, vincerebbero sulle altre.
        forbidden = [
            respx.route(url__regex=r".*/admin/.*").mock(return_value=httpx.Response(500)),
            respx.route(url__regex=r".*/(users|groups)(/|\?|$).*").mock(
                return_value=httpx.Response(500)
            ),
            respx.get(COMMUNITIES).mock(return_value=httpx.Response(500)),
        ]
        mock_sa_token()
        mock_all_tools()
        async with connect(tmp_path, writes=writes) as client:
            listed = {tool.name for tool in await client.list_tools()}
            called = set()
            for tool, arguments in ALL_TOOL_CALLS:
                if tool not in listed:
                    continue
                result = await call(client, tool, arguments)
                assert result.is_error is False, f"{tool}: {text_of(result)}"
                called.add(tool)
        # Ogni strumento elencato è stato chiamato: uno nuovo deve entrare in ALL_TOOL_CALLS.
        assert called == listed
        assert [route.call_count for route in forbidden] == [0, 0, 0]

    # criterio: 11-C25
    def test_server_modules_do_not_use_out_of_scope_apis(self) -> None:
        package = Path(mcp_server.__file__).parent
        source = "\n".join(path.read_text(encoding="utf-8") for path in package.glob("*.py"))
        for forbidden in (
            "admin_manage",
            ".groups.",
            ".hashtags.",
            "users.list",
            "users.iterate",
            "communities.list(",
        ):
            assert forbidden not in source, forbidden


class TestOneCallAtATime:
    # criterio: 11-C34
    @pytest.mark.asyncio
    @respx.mock
    async def test_concurrent_calls_do_not_overlap(self, tmp_path: Path) -> None:
        mock_sa_token()
        intervals: dict[str, tuple[float, float]] = {}

        def slow(name: str, payload: dict[str, Any]) -> Any:
            def handler(_request: httpx.Request) -> httpx.Response:
                started = time.monotonic()
                time.sleep(0.2)
                intervals[name] = (started, time.monotonic())
                return httpx.Response(200, json=payload)

            return handler

        respx.get(_POST_URL).mock(
            side_effect=slow("post", post_list_item(_POST_ID) | {"customData": None})
        )
        respx.get(f"{TASKS}/data/task-detail-by-id/7001").mock(
            side_effect=slow("task", task_payload())
        )
        async with connect(tmp_path) as client:
            post, task = await asyncio.gather(
                call(client, "get_post", {"post_id": _POST_ID}),
                call(client, "get_task", {"task_id": 7001}),
            )
        assert data_of(post)["id"] == _POST_ID
        assert data_of(task)["id"] == 7001  # noqa: PLR2004
        first, second = sorted(intervals.values())
        assert first[1] <= second[0], "the two requests overlapped"


_SENSITIVE = (
    TITLE,
    TEXT,
    TASK_TITLE,
    TASK_TEXT,
    COMMENT_TEXT,
    "riservato",
    PERSON_NAME,
    PERSON_CAPTION,
    PERSON_EMAIL,
    "Rossi",
)


@pytest.mark.usefixtures("clean_logging")
class TestLogsWithoutContent:
    # criterio: 11-C38
    @pytest.mark.asyncio
    @respx.mock
    async def test_debug_logs_carry_no_content_or_personal_data(
        self,
        tmp_path: Path,
        memory_keychain: MemoryKeychain,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        caplog.set_level(logging.DEBUG)
        setup_default_logging("DEBUG", json=True)
        server.quiet_third_party_loggers()
        token_route = mock_google_session(memory_keychain)
        routes = mock_all_tools()
        seen = ""
        async with connect(tmp_path, GOOGLE_PROFILE, writes=True) as client:
            # Chiamate riuscite, con il rinnovo della sessione alla prima.
            for tool, arguments in ALL_TOOL_CALLS:
                result = await call(client, tool, arguments)
                assert result.is_error is False, f"{tool}: {text_of(result)}"
                seen += text_of(result)
            # Chiamate fallite: errore del server con contenuti nel body, argomenti rifiutati
            # da fastmcp e dal server, conflitto, esito sconosciuto.
            routes["post"].mock(
                return_value=httpx.Response(404, json={"title": TITLE, "user": PERSON_EMAIL})
            )
            routes["edit"].mock(return_value=httpx.Response(409, json={"title": TASK_TITLE}))
            routes["create"].mock(side_effect=httpx.ReadTimeout("timed out"))
            # Rifiuto di Interacta con validationErrors: il messaggio e gli argomenti delle voci
            # possono portare dati e non finiscono nei log.
            routes["delete"].mock(
                return_value=httpx.Response(
                    400,
                    json={
                        "validationErrors": {
                            "list": [
                                {
                                    "code": "REQUIRED_FIELD",
                                    "args": [PERSON_EMAIL],
                                    "defaultMessage": TITLE,
                                    "field": "description",
                                }
                            ]
                        }
                    },
                )
            )
            failures = [
                ("get_post", {"post_id": 501}),
                ("search_posts", {"community_id": TITLE}),
                ("search_posts", {"community_id": 10, "title": TITLE, "page_size": 99}),
                ("create_task", {**dict(ALL_TOOL_CALLS)["create_task"], "expiration": TEXT}),
                ("create_task", dict(ALL_TOOL_CALLS)["create_task"]),
                ("edit_task", dict(ALL_TOOL_CALLS)["edit_task"]),
                ("delete_task", dict(ALL_TOOL_CALLS)["delete_task"]),
                (TITLE, {}),
            ]
            for tool, arguments in failures:
                assert (await call(client, tool, arguments)).is_error is True

        assert token_route.call_count == 1
        # I dati sono passati davvero dagli strumenti…
        for value in (TITLE, TEXT, TASK_TITLE, TASK_TEXT, COMMENT_TEXT, PERSON_NAME, PERSON_EMAIL):
            assert value in seen, value
        # …ma non sono finiti nei log.
        captured = capsys.readouterr()
        logs = captured.err + captured.out + caplog.text
        assert "http.request" in logs or "http.response" in logs
        for value in _SENSITIVE:
            assert value not in logs, value


class TestErrorCategory:
    """La categoria unica di un errore, usata dall'errore dello strumento e dalla traccia."""

    def test_rejected_exchange_is_authentication_on_the_network(self) -> None:
        error = exc.PermissionError("403", status_code=403)
        error.request_method = "POST"
        error.request_url = f"https://tenant.example/portal/api/external/v2/{GOOGLE_EXCHANGE_PATH}"
        assert errors.error_category(error, mode="http") == "authentication"
        assert errors.error_category(error, mode="stdio") == "permission_denied"

    def test_other_errors_keep_the_category_of_classify(self) -> None:
        error = exc.NotFoundError("404", status_code=404)
        assert errors.error_category(error, mode="http") == errors.classify(error)
