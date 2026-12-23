# Permission Model: company-data MCP server

**Principle: least privilege. This server can read; it cannot change anything.**

| Resource | Access | How it is enforced |
|---|---|---|
| Database `company.db` | Read only | Opened with `mode=ro` and `PRAGMA query_only=ON`; the database itself refuses writes |
| SQL queries | One `SELECT` or `WITH` statement | Validated in code: no `;`, blocked write keywords |
| Query results | Max 50 rows | `MAX_ROWS` cap with a `truncated` flag |
| Docs folder | `.md` files in `docs/` only | Path is resolved and must sit directly inside `docs/` (blocks `../`) |
| Everything else on disk | No access | Not exposed by any tool |

## Layers of protection (defence in depth)
1. **Database layer:** read-only connection. This is the real guarantee.
2. **Code layer:** keyword and statement checks give clear errors early.
3. **Scope layer:** a small set of tools; no tool takes a file path or raw connection string.

## Known limits
- The keyword blocklist can reject a harmless query that contains a word like `update` inside a string.
- stdio transport has no login: whoever can start the process gets access. For a shared server use streamable HTTP with OAuth.
- All data in `company.db` is visible to anyone using the server. Per-user row-level access is not implemented.

## If this moved to Postgres
Create a dedicated database role with `GRANT SELECT` on approved tables only, and connect with that role.
