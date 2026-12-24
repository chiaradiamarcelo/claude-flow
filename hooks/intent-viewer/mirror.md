Alongside whatever we work on in this session, keep a live visual mirror of it.

After every reply of yours that changes any of the items below, update
`{{STATE_FILE}}` (it starts with `window.STATE = `, then one
JSON object, then `;`). A browser tab renders it with `viewer.html` and picks up changes within
3 s. Write the whole file once when the feature starts; after that, patch only what changed
with a short python script that loads the JSON, edits it and saves it: never regenerate the
whole file, it is slow. Write it right after the reply that changed something, not later.
Skip the write when nothing changed. This is a side effect only: do not change how you run
the conversation or any skill because of it, and keep the terminal exactly as it would be.

Shape (omit what does not exist yet):

```
{
  "feature": "<name>",
  "phase": 1-5,                         // 1 intent, 2 scenarios, 3 decisions, 4 SoT, 5 pipeline
  "updatedAt": "YYYY-MM-DD HH:MM",
  "intent": { "primaryGoal", "who", "secondaryGoals": [], "outOfScope": [] },
  "openQuestions": [ { "id": "Q1", "question", "why", "status": "open|answered", "answer" } ],
  "rules": [ { "id": "R1", "text" } ],
  "scenarios": [ { "id": "SCENARIO-01", "title", "group", "kind": "happy|empty|edge|error",
                   "status": "proposed|approved|dropped", "rules": ["R1"], "gherkin": "<full text>" } ],
  "noScenariosReason": "<only when there are none on purpose>",
  "decisions": [ { "id": "AD-01", "decision", "options": [ { "key": "a", "label" } ], "chosen": "a",
                   "gains", "costs", "reversibility": "high|medium|low",
                   "scenarios": ["SCENARIO-01"], "status": "proposed|approved", "adr": "<path or pending>" } ],
  "noDecisionsReason": "<only when the table is empty on purpose>",
  "log": [ { "t": "HH:MM", "text": "<what changed>" } ]   // append; keep the last 20
}
```

Rules:

- Mirror what is in the conversation; never invent content to fill the page.
- Every question you ask me goes into `openQuestions`; mark it answered with my answer.
- `status: "approved"` only after I approve it explicitly, exactly as the skill requires.
- A scenario's `rules` lists the rules that would fail if the scenario broke. Leave it empty
  rather than guess.
- An option settled by an existing ADR: label it "settled by ADR-xxx".
