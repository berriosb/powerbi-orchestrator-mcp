# Tool: `commit_workspace_to_git`

> Export a Fabric workspace snapshot into a local Git repository (one commit per item or grouped snapshot).

**Status:** Implemented (v1.5 / Sprint 12)
**Layer:** 3 (Cloud / Fabric)
**Scope / Audit:** `Tools.Write` · `@audited("commit_workspace_to_git")`
**Annotations:** `read_only_hint=False`, `destructive_hint=False`, `idempotent_hint=False`, `open_world_hint=True`

---

## 1. Inputs

| Name | Type | Required | Default | Notes |
|------|------|----------|---------|-------|
| `workspace_id` | string | ✅ | — | Source Fabric workspace UUID |
| `output_repo_path` | string | ✅ | — | Destination Git repository inside `PBI_WORKSPACE_ROOT` |
| `branch` | string \| None | ❌ | `None` | Target Git branch |
| `commit_message` | string \| None | ❌ | `None` | Custom commit message |
| `exclude_items` | list[string] \| None | ❌ | `None` | Item IDs to omit from snapshot |
| `auth_mode` | string \| None | ❌ | `None` | `"interactive"`, `"service_principal"`, or `"managed_identity"` |
| `tenant_id` | string \| None | ❌ | `None` | Azure AD tenant ID |
| `client_id` | string \| None | ❌ | `None` | Azure AD client ID |
| `dry_run` | bool | ❌ | `true` | Safe-by-default: inspect without committing |

---

## 2. Outputs

Returns JSON dict with committed items, commit SHA, branch, repository status, and `warnings`.

---

## 3. Cross-references

- [`../02-cloud-fabric.md`](../02-cloud-fabric.md) — Fabric REST and Git integration
- [`./sync-git-to-workspace.md`](./sync-git-to-workspace.md) — Reverse direction (Git → Workspace)
