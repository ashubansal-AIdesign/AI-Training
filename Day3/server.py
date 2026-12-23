"""Read-only company MCP server: a SQL database + a docs folder."""
import re
import sqlite3
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError

ROOT = Path(__file__).parent
DB_URI = ROOT.joinpath("company.db").resolve().as_uri() + "?mode=ro"  # read-only at the database level
DOCS = ROOT / "docs"
MAX_ROWS = 50
BLOCKED = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|vacuum)\b", re.I)

mcp = MCPServer("company-data", instructions="Read-only access to company data and docs.")


def _connect():
    con = sqlite3.connect(DB_URI, uri=True)
    con.execute("PRAGMA query_only = ON")
    return con


def _tables(con):
    return [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]


@mcp.tool()
def list_tables() -> list[str]:
    """List the tables in the company database."""
    with _connect() as con:
        return _tables(con)


@mcp.tool()
def describe_table(table: str) -> list[dict]:
    """Show the columns of one table. Call list_tables first to see valid names."""
    with _connect() as con:
        if table not in _tables(con):
            raise ToolError(f"Unknown table '{table}'. Valid tables: {', '.join(_tables(con))}.")
        return [{"column": r[1], "type": r[2]} for r in con.execute(f'PRAGMA table_info("{table}")')]


@mcp.tool()
def run_query(sql: str) -> dict:
    """Run ONE read-only SELECT query and return up to 50 rows. Writes are rejected."""
    query = sql.strip().rstrip(";").strip()
    if ";" in query:
        raise ToolError("Only one statement is allowed.")
    if not re.match(r"(select|with)\b", query, re.I):
        raise ToolError("Only SELECT queries are allowed.")
    if BLOCKED.search(query):
        raise ToolError("Query contains a blocked keyword. This server is read-only.")
    with _connect() as con:
        try:
            cur = con.execute(query)
            rows = cur.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as e:
            raise ToolError(f"SQL error: {e}. Check table and column names with describe_table.")
        return {"columns": [d[0] for d in cur.description], "rows": rows[:MAX_ROWS],
                "truncated": len(rows) > MAX_ROWS}


def _doc_path(name: str) -> Path:
    path = (DOCS / f"{name}.md").resolve()
    if path.parent != DOCS.resolve() or not path.is_file():  # blocks ../ tricks and unknown files
        names = ", ".join(p.stem for p in sorted(DOCS.glob("*.md")))
        raise ToolError(f"No document called '{name}'. Available: {names}.")
    return path


@mcp.tool()
def search_docs(query: str) -> list[dict]:
    """Search the docs folder for a word or phrase. Returns document names and matching lines."""
    hits = []
    for p in sorted(DOCS.glob("*.md")):
        lines = [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if query.lower() in l.lower()]
        if lines:
            hits.append({"document": p.stem, "matches": lines[:3]})
    return hits


@mcp.tool()
def read_doc(name: str) -> str:
    """Read one document by name, without the .md extension. Use search_docs to find names."""
    return _doc_path(name).read_text(encoding="utf-8")


@mcp.resource("docs://{name}")
def doc_resource(name: str) -> str:
    """A document from the docs folder."""
    try:
        return _doc_path(name).read_text(encoding="utf-8")
    except ToolError as e:
        raise ResourceError(str(e))


@mcp.prompt()
def explore_table(table: str) -> str:
    """Ask the model to explore a table."""
    return f"Describe the table '{table}', then run 3 SELECT queries that reveal useful patterns in it."


if __name__ == "__main__":
    mcp.run()  # stdio transport
