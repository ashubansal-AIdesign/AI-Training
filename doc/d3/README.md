# company-data MCP server

A read-only MCP server exposing a SQL database and a docs folder.

## Setup
    pip install -r requirements.txt
    python seed_db.py          # creates company.db sample data

## Tools
`list_tables`, `describe_table`, `run_query` (SELECT only), `search_docs`, `read_doc`
Also: resource template `docs://{name}` and prompt `explore_table`.

## Run the tests
    python test_server.py

## Use with Claude Code
    claude mcp add company-data -- python C:\path\to\day3\server.py

## Use with the agent
    python agent_mcp.py

See PERMISSIONS.md for the security model.
