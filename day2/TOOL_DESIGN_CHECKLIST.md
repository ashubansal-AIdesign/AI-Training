# Tool Design Checklist (Day 2)

Edit this with what *you* learned in the lab. Add one line of evidence for each point.

1. **Names say what the tool does.** `get_ticket`, not `ticket_tool`.
2. **Descriptions say when to use it, not only what it does.** (e.g. "Use this first when you don't know a ticket ID.")
3. **Constrain inputs.** Use enums, patterns and min/max in the schema so bad values are rare.
4. **Validate again in code.** Never trust the model's arguments; check IDs before calling the API.
5. **Errors tell the model how to fix the problem.** "Ticket T-999 does not exist. Use search_tickets." beats "404".
6. **Return `is_error: true` for failures,** so the model knows the result is not data.
7. **Retry only transient failures** (timeouts, 5xx) with a small limit and backoff. Never retry 4xx.
8. **Tell the model when to stop.** After retries fail, the message says the service is unavailable.
9. **Keep results small.** Return only the fields the model needs; cap total size.
10. **Mark tools that change data** in their description, and consider confirmation for risky ones.
11. **Return all parallel results together** in one user message.
12. **A tool wrapper never crashes the loop.** Catch everything and return text.

## Evidence from my testing
- (Write what you observed when you injected failures, e.g. how the agent behaved on a 500.)
