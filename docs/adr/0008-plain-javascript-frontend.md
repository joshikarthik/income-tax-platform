# 0008: Plain HTML, CSS and JavaScript for the web app

Status: accepted

## Context
The app is one calculator with a few forms, results and a document list. The author is
new to JavaScript and wants to understand every line.

## Decision
No framework and no build tool for the page itself. Native ES modules, one small file per
job. Business logic lives in files that never touch the page, so Node can test them.

## Consequences
- Fewer new ideas to learn, nothing to upgrade, nothing hidden by a framework.
- We write small helpers ourselves (escaping text, rendering results).
- If the app grows many screens, revisit this; a framework may then pay for itself.