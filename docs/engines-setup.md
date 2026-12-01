# Engines Setup Guide

> How to install each subprocess engine that `powerbi-orchestrator-mcp`
> can delegate to. The orchestrator is **always available** (it's the
> thin Python coordinator); the engines are **optional subprocess
> dependencies** that enable specific tool operations.

**Audience:** developers setting up the orchestrator on a new machine,
> and contributors adding new engine adapters.

**Source:** `specs/05-engines-adapters.md` §2 + §10 (version pinning),
> `specs/06-engine-error-contracts.md` (error/timeout contracts).

---

## 1. Overview

The orchestrator dispatches operations to subprocess engines via the
`EngineSelector` (see `src/engines/selector.py`). Engine availability is
**per-adapter**: a missing engine means the corresponding operation
falls back or elicits a remediation hint — it doesn't crash the server.

| Engine | Layer | OS | Source | Protocol | Dispatched to |
|--------|-------|----|----|----------|----------------|
| `python_report` (built-in) | Report | Win/Mac/Linux | (built into orchestrator) | Direct file I/O | ✅ always available |
| `python_modeling` (built-in) | Modeling | Win/Mac/Linux | (built into orchestrator) | Direct file I/O | ✅ always available |
| `powerbi-modeling-mcp` (Power BI Authoring MCP 1.0.1) | Modeling | Win/Linux local · Hosted Fabric for macOS | `npx @microsoft/powerbi-modeling-mcp@1.0.1` | **MCP over stdio** (JSON-RPC 2.0) | ✅ recommended |
| `superbi-mcp` | Report | Windows primarily | `npx superbi-mcp` | **MCP over stdio** (JSON-RPC 2.0) | ✅ wired |
| `te` (Tabular Editor 2, e.g. 2.29.0) | BPA | Windows | [Tabular Editor releases](https://github.com/TabularEditor/TabularEditor/releases) | CLI subprocess (no MCP) | ✅ for the BPA check |

**Note on macOS & `powerbi-modeling-mcp`:** Starting with `1.0.1`, Microsoft
dropped macOS from the local npm package and recommends the hosted Fabric
Power BI Authoring MCP endpoint (`https://api.fabric.microsoft.com/v1/mcp/powerbi/authoring`)
for cloud semantic models on macOS. Local PBIP/TMDL workflows on macOS continue
to work through the built-in `python_modeling` and `python_report` engines.

**Los motores que no están en la tabla no son motores del
orquestador.** `dscmd` (DAX Studio CLI) y `pbip-validator` figuraron
en el detector sin que ninguna tool los alcanzara: el health check los
ofrecía como instalables y eso no habilitaba ninguna función.
`pbip-validator` nunca llegó a publicarse en PyPI. Se han quitado del
detector y de la tabla de timeouts.

La validación PBIP que el orquestrador ejecuta es su propio validador
estructural (`PythonReportEngine.validate_pbir`), que no necesita
binario externo.

**Protocol notes:**

- **MCP over stdio** = the orchestrator spawns the engine as a subprocess and
  talks JSON-RPC 2.0 over its stdin/stdout. This is the literal MCP
  protocol — we embed an MCP client inside the orchestrator (see
  `src/engines/base.py::JsonRpcSubprocessEngine`).
- **CLI subprocess (no MCP)** = the engine is a regular CLI binary; the
  orchestrator runs it with arguments and parses stdout. We do NOT use MCP.
- **Direct file I/O** = `python_report` reads/writes PBIR JSON files
  directly without spawning anything. Fastest path; no external dep.

`python_report` is implemented directly in the orchestrator (`src/engines/report_python.py`)
and does NOT need installation — it's the default fallback for report operations.

---

## 1.5 How the orchestrator talks to engines (technical detail)

The orchestrator has **three internal patterns** for invoking engines:

### Pattern A: Embedded MCP client (for MCP-server engines)

For `powerbi-modeling-mcp` and `superbi-mcp` (both are MCP servers), the
orchestrator embeds a minimal MCP client in `src/engines/base.py`:

```python
async def _rpc(self, method, params, *, timeout_s=None):
    """Send a JSON-RPC request and await the matching response."""
    # Build JSON-RPC envelope: {"jsonrpc": "2.0", "id": ..., "method": ..., "params": ...}
    # Write to subprocess stdin, read response from stdout
    # Match by request id (multiple in-flight calls supported)
    # Apply timeout via engines/timeouts.py
    # Map exit codes to EngineError subclasses via engines/exit_codes.py
```

The orchestrator acts as a **headless MCP client** — it never exposes
this to the upstream MCP client. From Claude Desktop's perspective,
the orchestrator is "just" a server with 38 tools; the fact that
those tools internally talk to other MCP servers is invisible.

### Pattern B: Subprocess CLI wrapper (for native binaries)

For `te`, the orchestrator wraps the CLI in an async subprocess call. Same error/timeout contracts as
Pattern A, but the JSON-RPC envelope is replaced by CLI args + stdout
parsing.

### Pattern C: Built-in (for `python_report`)

`python_report` is part of the orchestrator itself — no subprocess, no
remote protocol. Just Python functions over the local filesystem.
This is the fallback when no other report engine is available.

---

## 2. Detecting what's installed

The `connect_target` tool runs all five binary probes in parallel and
surfaces availability in `engines_available`. You can also run them
manually:

```python
from powerbi_orchestrator_mcp.orchestrator.engine_detector import detect_all_engines
import asyncio

statuses = asyncio.run(detect_all_engines())
for name, s in statuses.items():
    print(f"{name}: available={s.available} reason={s.reason_unavailable}")
```

Expected output on a fully-loaded dev machine:

```
powerbi-modeling-mcp: available=True version=0.1.9
te: available=True version=3.0.0
superbi-mcp: available=False reason=binary not found in PATH...
```

---

## 3. Installing each engine

### 3.1 `powerbi-modeling-mcp` (recommended for MVP)

**What it is:** Microsoft official MCP server for Power BI semantic model
operations (TMDL edits, DAX queries, column/measure CRUD).

**Install:**
```bash
# Requires Node.js 20+. Install via npx (auto-downloads).
npx -y @microsoft/powerbi-modeling-mcp@0.1.9 --version
```

The orchestrator's pinned version is `0.1.9` (see
`src/engines/modeling_mcp.py::DEFAULT_PINNED_VERSION`). To upgrade,
edit the constant and update `docs/MVP-STATUS.md`.

**Verify:**
```bash
npx @microsoft/powerbi-modeling-mcp --version
# Expected: 0.1.9 (or the pinned version)
```

**License:** Microsoft EULA (preview). Commercial use requires EULA
acceptance. The orchestrator does NOT auto-accept EULAs.

### 3.2 `te` (Tabular Editor)

**What it is:** the Best Practice Analyzer runner. It is the only engine
the orchestrator shells out to: the model edits go through the built-in
`python_modeling` adapter.

> **There are two products, and they are not interchangeable.**
>
> - **Tabular Editor 2** — `TabularEditor.exe`, free, Windows only. Its
>   CLI runs BPA with `-A <rules.json>` and writes SARIF with
>   `-G <report.sarif>`. **This is the one this project uses.**
> - **Tabular Editor CLI** — `te`, newer, cross-platform. Different
>   command shape (`te bpa run --model ... --output-format json`),
>   it needs a Tabular Editor account to download, and the vendor
>   states the preview stops working after **2026-10-31**. It is not a
>   dependency here.

**Install (Tabular Editor 2):**
- **Windows:** download `TabularEditor.Portable.zip` from
  [Tabular Editor releases](https://github.com/TabularEditor/TabularEditor/releases)
- Put the binary on `PATH` as `te`, or point `PBI_TE_BPA_RULES` and
  the runner at it.

**Verify:**
```bash
te --version
```

**Rules — required.** Tabular Editor runs the rules of the machine it
runs on. On a server that is none, so a run without a rules file would
report a clean score that means nothing. The runner refuses to run in
that case: **no rules configured is a skipped check, not a passing
one.**

```bash
export PBI_TE_BPA_RULES=/path/to/BPARules.json   # a path or a URL
```

**License:** Tabular Editor 2 is free. Tabular Editor 3 and its CLI
require a license for commercial use.

### 3.3 `superbi-mcp` (Windows-focused, advanced report editing)

**What it is:** Community MCP server with rich report editing capabilities
(`.pbix` direct edits, M transformations, full PBIR + TMDL). License:
**FSL (Functional Source License)** — non-commercial use only.

**Install:**
```bash
# Requires Node.js 20+. Auto-downloads via npx.
npx -y superbi-mcp@1.5.0 --version
```

**Verify:**
```bash
superbi-mcp --version
# Expected: 1.5.0 (or pinned)
```

**License:** FSL — compatible with internal use, NOT for redistribution
or commercial SaaS. See [FUSION LICENSE](https://github.com/...).
Read the FSL terms before using in production.

---

## 4. Configuration via environment variables

Each engine's default timeout can be overridden:

```bash
export PBI_ENGINE_TIMEOUT_TE_S=120          # default 60s, max 300s
export PBI_ENGINE_TIMEOUT_POWERBI_MODELING_MCP_S=60
export PBI_ENGINE_TIMEOUT_DSCMD_S=180
export PBI_ENGINE_TIMEOUT_PBIP_VALIDATOR_S=30
export PBI_ENGINE_TIMEOUT_SUPERBI_S=90
```

The HMAC key for the audit log (auto-generated on first run if unset):

```bash
export PBI_ORCHESTRATOR_AUDIT_SECRET="my-secret-32-bytes-min"
```

Token refresh behavior is handled by `azure-identity` — no config needed.

---

## 5. Verifying the setup

Run the full test suite, which includes engine-detection tests with
mocked `shutil.which`:

```bash
.venv-semana1/bin/python -m pytest tests/ -v
```

Or test just the engine wiring:

```bash
.venv-semana1/bin/python -m pytest tests/unit/test_engines_base.py \
    tests/unit/test_engines_modeling_mcp.py \
    tests/unit/test_engines_report_python.py \
    tests/unit/test_engines_selector.py -v
```

Run an end-to-end smoke test (requires `python_report`, no external deps):

```bash
.venv-semana1/bin/python -m pytest tests/integration/test_safe_rename_e2e.py -v
```

---

## 6. Adding a new engine

To add a new subprocess engine (e.g., `te3-mcp`):

1. **Add a probe** to `src/orchestrator/engine_detector.py`:
   ```python
   EngineProbe(
       engine="te3-mcp",
       binary_names=("te3-mcp",),
       version_args=("--version",),
       npx_package="te3-mcp",
   ),
   ```

2. **Add a timeout** to `src/engines/timeouts.py::DEFAULT_TIMEOUTS`:
   ```python
   "te3-mcp": EngineTimeout(default_s=60, max_s=300),
   ```

3. **Optionally write a dedicated adapter** (`src/engines/te3_mcp.py`)
   if it has unique protocol semantics; otherwise reuse
   `PowerBiModelingMcpEngine` as a template (they're both MCP servers).

4. **Update the selector chain** in `src/engines/selector.py`:
   ```python
   DEFAULT_MODELING_CHAIN = (
       "powerbi-modeling-mcp",
       ("te3-mcp", "te"),  # add your engine in the fallback position
   )
   ```

5. **Wire StepExecutor** in the orchestrator's `step_executor.py` default
   registry (or via plugin registration in `server.py`).

6. **Write tests**: probe detection, adapter dispatch, integration test
   in `tests/integration/` that uses the engine for one operation.

7. **Update `docs/MVP-STATUS.md`** with the new engine and its use case.

---

## 7. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `npx` hangs forever | Node.js version too old | Upgrade to Node 20+ |
| Engine available=True but every op times out | subprocess launches but doesn't respond | Check firewall / sandboxing / antivirus |
| `tablediff` errors in `te` | Wrong TE version | `te2 --version`, check pin in `src/engines/versions.py` |
| `python_report` produces invalid PBIR | Model has edge cases the regex doesn't handle | Add a fixture for your model, file an issue |
| Connector errors on Linux | Some FABRIC SDK features are Windows-only | Expected; the orchestrator's `engine_warnings` field surfaces this |

---

## 8. Cross-references

- [`specs/05-engines-adapters.md`](../specs/05-engines-adapters.md) — adapter contracts, version pinning, OS×feature matrix
- [`specs/06-engine-error-contracts.md`](../specs/06-engine-error-contracts.md) — error/timeout/exit-code semantics
- [`src/engines/base.py`](../src/powerbi_orchestrator_mcp/engines/base.py) — Protocols + `JsonRpcSubprocessEngine` base
- [`src/engines/selector.py`](../src/powerbi_orchestrator_mcp/engines/selector.py) — `EngineSelector` with graceful degradation
- [`docs/connect-target.md`](./connect-target.md) — entry-point tool (returns `engines_available`)
- [`docs/MVP-STATUS.md`](./MVP-STATUS.md) — current implementation status
