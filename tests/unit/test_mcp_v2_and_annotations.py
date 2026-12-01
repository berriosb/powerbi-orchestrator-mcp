"""Tests for MCP Python SDK v2 features, ToolAnnotations, Prompts, Resource, and HTTP CLI fixes."""

from __future__ import annotations

import json
import threading

import anyio
import pytest
from starlette.types import Message, Receive, Scope, Send

from powerbi_orchestrator_mcp.orchestrator import authorization, server
from powerbi_orchestrator_mcp.orchestrator.authorization import (
    SCOPE_ADMIN,
    SCOPE_WRITE,
    TOOL_REQUIRED_SCOPE,
)
from powerbi_orchestrator_mcp.orchestrator.transport import (
    EntraAuthMiddleware,
    HttpConfig,
    parse_transport_args,
)


class TestToolAnnotationsAndSurface:
    def test_every_registered_tool_has_explicit_annotations(self) -> None:
        tools = server.mcp._tool_manager.list_tools()  # noqa: SLF001
        assert len(tools) == 38
        missing = [t.name for t in tools if t.annotations is None]
        assert missing == [], f"tools missing ToolAnnotations: {missing}"

    def test_annotations_match_write_and_admin_scopes(self) -> None:
        tools = {t.name: t for t in server.mcp._tool_manager.list_tools()}  # noqa: SLF001
        for tool_name, scope in TOOL_REQUIRED_SCOPE.items():
            if scope in (SCOPE_WRITE, SCOPE_ADMIN):
                ann = tools[tool_name].annotations
                assert ann is not None
                assert ann.read_only_hint is False, (
                    f"mutating tool {tool_name!r} ({scope}) must set read_only_hint=False"
                )

    def test_workflow_prompts_are_registered(self) -> None:
        prompts = {p.name for p in server.mcp._prompt_manager.list_prompts()}  # noqa: SLF001
        assert {
            "safe_rename_workflow",
            "audit_and_fix_workflow",
            "deploy_with_gates_workflow",
        } <= prompts

        rendered = server.safe_rename_workflow(
            pbip_path="/workspace/sales.pbip",
            old_path="FactSales[UnitPrice]",
            new_path="FactSales[Price]",
        )
        assert "connect_target" in rendered
        assert "plan_change" in rendered
        assert "apply_plan" in rendered

    def test_readiness_resource_is_registered_and_valid_json(self) -> None:
        resources = {str(r.uri) for r in server.mcp._resource_manager.list_resources()}  # noqa: SLF001
        assert "powerbi://health/readiness" in resources

        payload = json.loads(server.deployment_readiness_resource())
        assert "version" in payload
        assert isinstance(payload["ready"], bool)
        assert isinstance(payload["checks"], list)
        assert payload["checks"]

    def test_require_capability_scope_is_exported(self) -> None:
        assert "require_capability_scope" in authorization.__all__


class TestHttpTransportFixes:
    def test_parse_transport_args_accepts_docker_start_flag_with_env_http(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Regression: Docker CMD ['--start'] + PBI_TRANSPORT=http must not exit 2."""
        monkeypatch.setenv("PBI_TRANSPORT", "http")
        monkeypatch.setenv("PBI_ENTRA_TENANT_ID", "00000000-0000-0000-0000-000000000000")
        monkeypatch.setenv("PBI_ENTRA_AUDIENCE", "api://powerbi-orchestrator-mcp")

        transport, cfg = parse_transport_args(["--start"])
        assert transport == "http"
        assert cfg is not None
        assert cfg.entra_tenant_id == "00000000-0000-0000-0000-000000000000"

    def test_parse_transport_args_accepts_readonly_with_http(self) -> None:
        transport, cfg = parse_transport_args(
            [
                "--transport",
                "http",
                "--readonly",
                "--http-entra-tenant-id",
                "tenant-1",
                "--http-entra-audience",
                "api://pbi",
            ]
        )
        assert transport == "http"
        assert cfg is not None

    def test_transport_security_allows_both_http_and_https_origins(self) -> None:
        cfg = HttpConfig(
            host="0.0.0.0",
            port=8000,
            entra_tenant_id="tenant-1",
            entra_audience="api://pbi",
            allowed_hosts=("orchestrator.internal",),
        )
        sec = server._apply_transport_security(cfg)
        assert "orchestrator.internal" in sec.allowed_hosts
        assert "http://orchestrator.internal" in sec.allowed_origins
        assert "https://orchestrator.internal" in sec.allowed_origins

    def test_entra_middleware_offloads_validation_off_event_loop_thread(self) -> None:
        main_thread = threading.get_ident()
        observed_threads: list[int] = []

        def _validate(header: str | None) -> dict[str, object]:
            assert header == "Bearer tok-1"
            observed_threads.append(threading.get_ident())
            return {"oid": "u1", "scp": "Tools.Read", "exp": 4_000_000_000}

        async def _inner(scope: Scope, receive: Receive, send: Send) -> None:
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        async def _receive() -> Message:
            return {"type": "http.request"}

        async def _send(message: Message) -> None:
            return None

        scope: Scope = {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [(b"authorization", b"Bearer tok-1")],
        }
        middleware = EntraAuthMiddleware(_inner, _validate)
        anyio.run(middleware, scope, _receive, _send)  # type: ignore[arg-type]

        assert len(observed_threads) == 1
        assert observed_threads[0] != main_thread
