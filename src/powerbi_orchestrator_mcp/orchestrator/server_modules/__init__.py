"""Modular MCP server registration package.

Splits tool, prompt, and resource registration by domain so
``orchestrator/server.py`` stays focused on session/plan orchestration,
transport security, and entrypoint wiring while continuing to re-export
every registered tool at module level for backwards compatibility.
"""

from __future__ import annotations
