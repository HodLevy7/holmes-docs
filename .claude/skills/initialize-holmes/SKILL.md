---
name: initialize-holmes
description: Create and update the documentation that Holmes reads about our services.
argument-hint: "[service | update | logs | map | diagram | confluence | status | help] [service name] [GitLab project]"
disable-model-invocation: true
---

# Holmes documentation assistant

The user typed: `/initialize-holmes $ARGUMENTS`

Run one task for the user, asking only for what you cannot find yourself. They may be new to this, so use short, plain sentences. All paths are relative to the folder that contains `holmes-doc-prompt.md`. If that file is not in the current folder, say so and stop.

**Claude and OpenCode.** These instructions work in both. They use Claude's names. In OpenCode, use the other column, also in what you tell the user:

| In Claude | In OpenCode |
|---|---|
| `/clear` | `/new` |
| `/mcp` | `/mcps` |

## 1. Look at what exists

Read these if they exist:
- `holmes-settings.md`: saved answers (format below)
- `skills/services/*.md`: finished services, one file for each, with their `source_commit`
- `skills/system.md`: the system file, with what the services share. `skills/system-map.md` and `skills/system-map-*.md`: the map
- `skills/*/SKILL.md`: files from an older version of this kit, see "Old layout" below
- `team-knowledge/`: the team's answers. `system-diagram.md` there comes from an old version of this kit, see part A of `system-file.md`
- `system-diagram.json`: the system diagram as last fetched from the `traceit` MCP
- `elastic-mapping*.json` and `elastic-values.json`: the fields of the log index
- `confluence-pages.md` and `confluence-drafts/`: the approved Confluence pages, and drafts that wait for a check
- your own tools: whether the `traceit` and Atlassian MCPs, and an Elasticsearch MCP, are connected

**Old layout.** If there are files such as `skills/orders/SKILL.md`, tell the user in one line that they move to the new layout, and move them before anything else, without changing the service files: `skills/orders/SKILL.md` → `skills/services/orders.md`, `skills/system/SKILL.md` → `skills/system.md`, `skills/system-map/SKILL.md` → `skills/system-map.md`. In `system.md`, also remove the comment lines at the top, and write its `name` and `description` as in `system-file.md`. Then remove the empty folders. If the new file already exists, do not overwrite it: show both to the user and ask.

## 2. Choose the task

| The user typed | Task |
|---|---|
| `service <name> [project]` | document a new service |
| `update <name>` | update a service that is already documented |
| `logs` | describe the log index, so that Holmes can search it |
| `map` | build the map of all services |
| `diagram [exact name or JSON file]` | take the relationships between services from the `traceit` MCP and put them in `skills/system.md` |
| `confluence [service or system]` | find useful Confluence pages, or write a draft from them |
| `status` | show the status, and do nothing else |
| `help` | show the Commands section of `commands.md` as it is, and do nothing else |
| nothing, or something else | show the status in a few lines, suggest the next step, and ask whether to start it. When the user agrees, run it right away in this conversation |

The status lists the documented services with their dates, the services in the settings that are not documented yet, whether the relationships, the checked logs, team answers and map exist, which Confluence drafts wait for a check, and which services have no Confluence pages.

Suggest the first of these that applies:
1. the system file has no Relationships, and `traceit` is connected or `system-diagram.json` exists → `diagram`
2. Atlassian is connected and `confluence-pages.md` is missing → `confluence`. If the user does not want it, continue with the next line
3. no service is documented → `service`, with one the user knows well
4. a service skill is from an older version of this kit: it has a Links section, no "Where it runs", its own table of environments although `skills/system.md` has the same addresses, or a `description` with quotes or `:` → `update` with that service
5. services in the settings are not documented → `service` with the next one
6. at least one service is documented, and the system file has no Logs section with a "Checked" line → `logs`. If the user does not want it, continue with the next line
7. at least two services are documented, and the map is missing or older than a service → `map`. Compare `last_updated`; when the dates are equal, compare when the files were last modified
8. otherwise → `update` after code changes or new team answers

When you suggest `service`, name a service from the settings or the Relationships if there is one. If `confluence-pages.md` has pages for it that were not read yet, suggest `confluence <name>` first.

If the user asks for `service` on a service that is already documented, use `update`. If they ask for `update` on one that is not, use `service`. Say that you did.

## 3. Get the values

Only for `service` and `update`. For the other tasks, go to part 4.

Take each value from the command, then from `holmes-settings.md`, then from the sources in the table. Ask for everything still missing in one question.

| Value | Where to find it |
|---|---|
| service name | the deployment name in OpenShift, lowercase |
| GitLab project | a local folder is also fine. Otherwise search with the GitLab MCP for the service name. Also offer the projects already in the settings, because one project can hold several services. Use one only after the user confirms it |
| branch | the one that runs in production. Look up the project's default branch, suggest it, and let the user confirm |
| Helm or deployment project | ask once. It can be `none` |
| cluster of each environment | the deployment files, see "Where it runs" in `holmes-doc-prompt.md`. Ask only when they do not show it |

Open one file of the project before you start. If that fails, tell the user to check `/mcp` and the project path, and stop.

**Consul.** A service uses Consul when its settings have a field `ConsulAddress`. Its value is the Consul host.

Find every `appsettings*.json` in the whole repo, in any folder, also when you read it through GitLab. Ignore build output (`bin`, `obj`) and test projects. When several folders have these files, use the folder of the project that this service runs (see its Dockerfile, `.csproj` or deployment files). If you cannot tell, ask. Search these files for `ConsulAddress`, ignoring upper and lower case.

- **Not found:** the service does not use Consul. Skip the rest of this part and do not ask about Consul or a token. If the files do contain `ConsulKey`, tell the user in one line, because the address may be set somewhere else, and continue. These settings are open questions in the report. If the user gives you the address, continue as in "Found".
- **Found:** the real values are in Consul and `consul_values.py` reads them:

1. List the environments. A service usually has several, for example two production environments and one for load or test, each with its own `appsettings.<environment>.json`, its own `ConsulAddress` and its own values in the same keys. Name each one after its file: `appsettings.prod-a.json` is `prod-a`. Decide its type, `production` or `load/test`, from the deployment files and the name. When nothing proves the type, write your guess with a `?` and ask about it in the question below. Leave out settings for a developer's own computer, such as `appsettings.Development.json` unless the deployment files use them. The general file and the others can be in different folders of the repo.
2. Take the address of each environment from the `ConsulAddress` in its own file, otherwise from the general file. This is your job: the script does not look for it and uses exactly what you give it. Write the full address with `http://` or `https://` and the port, for example `https://CONSUL-HOST:8501`. When a part is missing, or the field is empty or a placeholder such as `#{ConsulAddress}#`, ask instead of guessing. Never use the address of one environment for another.
   Show all environments in one table, with name, type, address and settings file, and let the user confirm or correct it once, because the script sends the user's Consul token to these addresses. Save the table in the settings and use it for the next services. Ask again only when a service has another environment or address.
3. The token comes from the environment variable `CONSUL_HTTP_TOKEN`, which the user sets before starting you. An environment with its own token uses `CONSUL_HTTP_TOKEN_<NAME>`, for example `CONSUL_HTTP_TOKEN_PROD_A` for `prod-a`. Never ask for the token in the chat and never print it.

How to run it is in `holmes-doc-prompt.md`, under "Values in Consul". If the Consul of an environment cannot be reached or refuses the token, tell the user what the script said, point to "Consul" in `how-to-run.md`, and ask whether to stop or to continue without the values of that environment.

Then save new answers in `holmes-settings.md`, so they are never asked again. Never save passwords or tokens there. Leave out lines you have no answer for. The Environment table lists every environment you found, also without Consul; write `none` in the columns that do not apply.

```markdown
# Settings for /initialize-holmes
Helm or deployment project: <group/project or none>
Diagram in traceit: <exact name>
Log indexes: <name or pattern>, <name or pattern>
Logstash project: <group/project or none>

| Service | GitLab project | Branch |
|---|---|---|
| <name> | <group/project> | <branch> |

| Environment | Type | Cluster | Consul address | Settings file |
|---|---|---|---|---|
| <name> | <production or load/test> | <cluster name, or "differs per service"> | <full address the user confirmed, or none> | <exact file name, and its folder in the repo when it is not next to the general file> |
```

Then tell the user in one line what you are starting, for example: "Documenting `orders` from `shop/orders`, branch `main`."

## 4. Run it

For `confluence`, read `confluence.md` in the folder of this command (`.claude/skills/initialize-holmes/`) and follow it. The rest of part 4 does not apply, part 5 does.

Before `service`, `update` and `map`, check whether a Confluence draft exists for the service or for `system`. If so, follow "Using a checked draft" in that file first.

For `service`, `update` and `map`, read `holmes-doc-prompt.md` completely and carry out the task in it with these values:

| Parameter | service | update | map |
|---|---|---|---|
| MODE | `service` | `update` | `system-map` |
| SERVICE | the name | the name | `none` |
| REPO | the project | the project | `none`; to check a service's code, use its project from the settings |
| REF | the branch | the branch | `none` |
| PREVIOUS_REF | `none` | `source_commit` from the existing skill | `none` |
| RELATED_REPOS | the Helm project | the Helm project | `none` |
| TEAM_KNOWLEDGE | `./team-knowledge` | `./team-knowledge` | `./team-knowledge` |
| SKILLS_DIR | `./skills` | `./skills` | `./skills` |
| REPORTS_DIR | `./reports` | `./reports` | `./reports` |

Read a GitLab project through the GitLab MCP, and a local folder directly.

For `service` and `update`, also read the Rules and part B of `system-file.md` in the folder of this command: what the services share goes in `skills/system.md`, and the service file refers to it.

For `diagram`, read `system-file.md` in the folder of this command and follow its Rules and part A. For `logs`, follow its Rules and part C. The table above does not apply to them.

In every task, only read from GitLab, `traceit`, Confluence, Elasticsearch and Consul, and read Consul only with `consul_values.py`. Never create, change or delete anything there.

**Consul keys the user chooses.** The user can ask at any time to include a Consul key that you left out, by its number, its setting or its path. Then:
1. Add it to `team-knowledge/<service>.md` under the heading `## Consul keys to include`, so every later run includes it too. Create the file or heading if needed and leave the rest of the file as it is. One line per key: `` - `SETTING`: why it matters ``. For a key that is not in the settings files, write `` - `SETTING = PATH/TO/KEY`: why it matters ``. When the user gives only a path, SETTING is the path with `:` instead of `/`. Write the reason only if the user gave one. If it matters for every service, use `team-knowledge/system.md`.
2. Add its row to "Values from Consul" in the skill, and its reason if there is one, as described under "Values in Consul" in `holmes-doc-prompt.md`. Run `--update` on that skill and show the new rows. Remove the key from the left-out list in the report, and keep the numbers of the others.

When the user wants a key out again, remove its line and its row. A secret can be included too: only its name appears, never its value.

## 5. Finish

Tell the user:
1. which files you wrote
2. what a person must check now. For a service: the Safety section first, then Where it runs and Interfaces, what was added to the system file, conflicts with the diagram, risks, then the open questions in the report. For the relationships: remove what is outdated. For the logs: the meaning of each field, and try one of the example searches. If the JSON contains a password or token, also say that `system-diagram.json` and the exported file still contain it, so they must not be shared or put in GitLab, and that the token should be replaced
3. after `service` and `update`, if you left out Consul settings: a numbered list of them, each with its value in production (or `(secret)`) and a few words on what it is. For more than 15, group them and point to the report. Ask: "Is any of these important in an incident? Tell me the numbers, and why if you know, before you type `/clear`."
4. when the user is done checking: `python3 copy_to_holmes.py YOUR-HOLMES-REPO` copies the files to the Holmes repo
5. the exact next command, for example `/clear` and then `/initialize-holmes service payments`. Always suggest `/clear` first, so services do not get mixed up
