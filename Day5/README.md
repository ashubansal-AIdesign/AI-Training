# Day 5: Agent frameworks

Rebuilds the Day 2 ticket agent in LangGraph and the Claude Agent SDK, each with a human approval step for writes.

## Setup
    pip install -r requirements.txt
    python test_day5.py               # offline tests, no API key needed

## Run (3 terminals or 2 + the agent)
    python -m uvicorn mock_api:app --port 8000        # terminal 1: the mock ticketing API
    python langgraph_agent.py                         # terminal 2: LangGraph version
    python claude_sdk_agent.py                        # terminal 2: Claude Agent SDK version

## Compare
    python count_loc.py               # then fill in FRAMEWORK_MATRIX.md
