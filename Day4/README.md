# Day 4: Agentic RAG with memory and prompt caching

## Setup
    pip install anthropic
    python make_corpus.py      # creates corpus/ (200 docs), corpus_map.md, questions.json
    python test_rag.py         # offline tests, no API key needed

## Run the agent
    python rag_agent.py

## Benchmark (cached vs uncached)
    python benchmark.py        # all 12 questions, twice; writes results.md
    python benchmark.py 4      # quick run with 4 questions

## Optional: vector search with Qdrant
    pip install qdrant-client fastembed
    $env:RETRIEVER="vector"; python rag_agent.py

## What is where
- `retriever.py`: BM25 (default) and Qdrant vector retrievers
- `rag_agent.py`: search tool, query rewriting rules, citation check, memory, caching, compaction
- `memory.py`: persistent user memory (`memory.json`)
- `benchmark.py`: produces the cost and latency comparison table
