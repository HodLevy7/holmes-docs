# Holmes documentation: commands

**What this is for:** An AI assistant (Claude or OpenCode) reads the code of our services and writes short files about them. Holmes uses these files when it investigates a problem.

## Start
1. Open a terminal in the `holmes-docs` folder.
2. Type `claude` or `opencode`.
3. Type `/initialize-holmes`. It shows what is done and suggests the next step.

**Not sure what to do? `/initialize-holmes` is always enough.** The other commands are shortcuts.

## Commands

| I want to... | Type this |
|---|---|
| see what to do next | `/initialize-holmes` |
| add the system diagram from diagram-mcp | `/initialize-holmes diagram DIAGRAM-NAME` |
| find useful Confluence pages | `/initialize-holmes confluence` |
| write a draft from the Confluence pages of a service | `/initialize-holmes confluence SERVICE-NAME` |
| document a new service | `/initialize-holmes service SERVICE-NAME` |
| update a service after a change | `/initialize-holmes update SERVICE-NAME` |
| build the map of all services | `/initialize-holmes map` |
| see what is done and what is missing | `/initialize-holmes status` |
| see this list | `/initialize-holmes help` |

Replace the words in CAPITAL LETTERS:
- `DIAGRAM-NAME`: the exact name in diagram-mcp, with the same capital letters and spaces. Needed only the first time
- `SERVICE-NAME`: the deployment name in OpenShift, for example `orders`

## The usual order
1. `diagram`, once
2. `confluence`, once
3. for each service: `confluence SERVICE-NAME`, check the draft, then `service SERVICE-NAME`
4. `map`, when the services are done
5. `update`, whenever something changes

## Remember
- Before each new command, type `/clear` in Claude, or `/new` in OpenCode.
- Approve tools that **read** (get, list, search). Refuse tools that **create, update or delete**.
- Read every new file before Holmes uses it, starting with the Safety section.
- Never write passwords or tokens in these files.

More details and solutions to problems: `how-to-run.md`
