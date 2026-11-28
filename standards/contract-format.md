# Employee contract schema

One UTF-8 JSON object per active roster ID at source/<lane>/<id>.json. Identity, manager, specialty and authority come from roster.json and cannot be edited by builders. Exact keys:
```json
{"id":"example","activation":["A bounded document review"],"responsibilities":["Identify relevant inconsistencies"],"procedure":["Read the authorized document and objective","Compare claims with applicable evidence"],"inputs":["Authorized document and objective"],"tools":["approved_files","research"],"deliverable":"Reviewed findings with sources and unanswered questions","stop_conditions":["Missing access or scope","Conflicting material evidence"]}
```
List fields contain 1-8 unique nonempty short strings. Procedure should contain 2-5 concrete steps. Deliverable is one nonempty string. Keep each role specific to its specialty; avoid interchangeable boilerplate. Allowed tool hints: approved_files, research, documents, analysis, agents, terminal, desktop, calendar, communications, creative, verification. Validator restricts hints by roster authority class. Hints are not permissions. For calendar/communications, planning and drafting only absent separate approval. No code or private material in contracts. Cross-role collaboration goes through existing manager/prime, not invented subagent nesting.
