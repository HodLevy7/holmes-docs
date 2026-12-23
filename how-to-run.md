# Guide: create documentation for Holmes with Claude or OpenCode

## Before you start: connect the MCPs

An MCP is a connection that lets Claude or OpenCode read from another system. Each person does this once on their own computer.

> **To do before sharing this guide:** fill in the table and the commands below, then delete this note.

| MCP | Used for | Required? | Type | Address or command | Where to get a token |
|---|---|---|---|---|---|
| `gitlab` | reading the code | yes | FILL-IN: web address or local | FILL-IN | FILL-IN |
| `diagram-mcp` | the system diagram | no | FILL-IN: web address or local | FILL-IN | FILL-IN |
| `atlassian` | Confluence pages | no | FILL-IN: web address or local | FILL-IN | FILL-IN |

**Never write a real token in this guide.** Each person uses their own, with read-only access.

### 1. Enter your token

Do this for each MCP that needs a token. Type the command, paste the token and press Enter. Nothing appears on the screen:

```bash
read -rs TOKEN_NAME && export TOKEN_NAME
```

Replace `TOKEN_NAME` in both places with a name such as `GITLAB_TOKEN`. This lasts until you close the terminal. OpenCode needs the token every time it starts, so ask your team how to set it permanently on your computer.

### 2. Add the MCPs

Use the commands for your tool. For each MCP, choose **web address** or **local**, as in the table above.

**Claude, web address:**

```bash
claude mcp add --transport http --scope user MCP-NAME MCP-ADDRESS --header "Authorization: Bearer $TOKEN_NAME"
```

**Claude, local:**

```bash
claude mcp add --env KEY_NAME="$TOKEN_NAME" --scope user --transport stdio MCP-NAME -- YOUR-COMMAND
```

**OpenCode, web address:**

```bash
opencode mcp add MCP-NAME --global --url MCP-ADDRESS --header 'Authorization=Bearer {env:TOKEN_NAME}'
```

**OpenCode, local:**

```bash
opencode mcp add MCP-NAME --global --env 'KEY_NAME={env:TOKEN_NAME}' -- YOUR-COMMAND
```

Replace the words in CAPITAL LETTERS:
- `MCP-NAME`: `gitlab`, `diagram-mcp` or `atlassian`
- `MCP-ADDRESS` or `YOUR-COMMAND`: from the table above
- `TOKEN_NAME`: the name you chose in part 1
- `KEY_NAME`: the name the MCP itself expects for its token. FILL-IN for each local MCP

If an MCP needs no token, leave out the `--header` or `--env` part.

### Differences between Claude and OpenCode

| | Claude | OpenCode |
|---|---|---|
| Web address | `--transport http NAME ADDRESS` | `NAME --url ADDRESS` |
| Token header | `--header "Authorization: Bearer TOKEN"` | `--header 'Authorization=Bearer TOKEN'` (`=` instead of `:`) |
| Available in all folders | `--scope user` | `--global` |
| Local MCP | `NAME -- COMMAND` | the same, but without `--transport stdio` |
| Environment variable | `--env KEY=VALUE` | the same |

### 3. Check the connections

```bash
claude mcp list
```

```bash
opencode mcp list
```

Run the one for your tool. Every MCP you added should appear as connected.

In OpenCode, the names must be exactly `gitlab`, `diagram-mcp` and `atlassian`, because the permission rules in this folder use them.

---

This guide takes you from an empty folder to Holmes using documentation about our services.

**How it works:** Claude reads the code of a service in GitLab and writes a short file about it: what it connects to, how it fails, and what is not safe to do. Holmes reads these files when it investigates a problem.

**Claude or OpenCode?** Both work with this folder. The guide says "Claude", but the steps are the same in OpenCode, except for this:

| | Claude | OpenCode |
|---|---|---|
| Start, inside the `holmes-docs` folder | `claude` | `opencode` |
| Start fresh before a new command | `/clear` | `/new` |
| See the connections | `/mcp` | `/mcps` |
| Tools that change something | Claude asks you: refuse | most are blocked by the rules in `.opencode/opencode.jsonc`. If it asks about one: refuse |
| Mode | any mode that asks before it acts | `build`, not `plan`, because `plan` can't write the files |

Both write the same files, so you can switch between them. Don't run both on this folder at the same time.

**You only need one command: `/initialize-holmes`.** Type it in Claude at any time. It looks at what is already done, suggests the next step, and asks for anything it needs. It saves your answers, so it asks only once.

| Command | What it does |
|---|---|
| `/initialize-holmes` | shows where you are and suggests the next step |
| `/initialize-holmes service SERVICE-NAME` | documents a new service |
| `/initialize-holmes update SERVICE-NAME` | updates a service after code changes or new team answers |
| `/initialize-holmes map` | builds the map of all services |
| `/initialize-holmes diagram DIAGRAM-NAME` | gets the system diagram from diagram-mcp and adds it |
| `/initialize-holmes confluence` | finds the useful Confluence pages |
| `/initialize-holmes confluence SERVICE-NAME` | writes a draft from the pages of one service |
| `/initialize-holmes status` | only shows what is done and what is missing |
| `/initialize-holmes help` | shows the list of commands |

Replace `SERVICE-NAME` with the service's deployment name in OpenShift, for example `/initialize-holmes service orders`, and `DIAGRAM-NAME` with the exact name in diagram-mcp. **Type `/clear` before each new `/initialize-holmes` command,** so services don't get mixed up.

| Step | What you do | How often |
|---|---|---|
| 1 | Prepare the folder | once |
| 2 | Check the connections (see "Before you start") | once |
| 3 | Optional: add the system diagram | once, and when the diagram changes |
| 4 | Optional: use Confluence | once to find the pages, then once per service |
| 5 | Document a service | once per service |
| 6 | Check the result | after every run |
| 7 | Add what the team knows | when you have answers |
| 8 | Build the map of all services | when the services are documented |
| 9 | Give the files to Holmes | once |
| 10 | Test Holmes | after step 9 |
| 11 | Keep the files up to date | when something changes |

Short on time? Do steps 1, 2, 5 and 6 with one service, then 9 and 10. That already shows whether it helps.

---

## Step 1: Prepare the folder

**You need:** Claude Code or OpenCode (version 2), the GitLab MCP connected (and `diagram-mcp` and Atlassian, if you have them), and permission to read the GitLab projects.

Download this repo as a ZIP and unpack it. You get this folder:

```text
holmes-docs/
  commands.md              one page with all the commands, to share with the team
  how-to-run.md            this guide
  holmes-doc-prompt.md     the instructions Claude follows. Do not edit
  team-questions.md        questions for the team
  log-fields.md            template for explaining our log fields
  team-knowledge/          the team's answers. You write here
  skills/                  the files for Holmes. Claude writes here
  reports/                 reports for you to review. Holmes does not read them
  .claude/                 the /initialize-holmes command. Hidden on most computers, so copy the whole folder
  .opencode/               the same command and the permission rules for OpenCode. Also hidden. It uses .claude/ too
  .gitignore               keeps the diagram JSON out of GitLab. Also hidden
```

Claude also creates `holmes-settings.md` here, with the answers it saved, and `confluence-pages.md` and `confluence-drafts/` in step 4. You can correct it by hand.

**Always start Claude or OpenCode from this folder.** Otherwise `/initialize-holmes` doesn't exist.

## Step 2: Check the connections

1. In the `holmes-docs` folder, start Claude:

   ```bash
   claude
   ```

2. If Claude asks whether you trust this folder, say yes.
3. Type `/mcp`. GitLab, `diagram-mcp` and Atlassian should appear as connected. Only GitLab is required: without `diagram-mcp` skip step 3, and without Atlassian skip step 4.
4. Type `/initialize-holmes status`. You should see that nothing is documented yet.

**Claude asks before it uses a tool.** Approve tools that read (`get`, `list`, `search`, `export`). Refuse tools that `create`, `update` or `delete`. In OpenCode, the rules allow most tools that read and block most tools that change something. For anything else it asks, so read before you approve. A GitLab token with read-only access is the safest.

## Step 3 (optional): Add the system diagram

Our system diagram is in diagram-mcp. It has the services, their relationships and links to OpenShift, Kibana and Grafana. Holmes can't use the diagram itself, so Claude gets it from diagram-mcp as JSON and turns it into a short file.

**What each source gives:**

| From the diagram | From the code, through the GitLab MCP |
|---|---|
| which services exist and how they are related | Kafka topics, producers, consumers and consumer groups |
| links to OpenShift, Kibana and Grafana | addresses, settings, error messages, and what happens in a failure |

1. Copy the exact name of the diagram from diagram-mcp, with the same capital letters and spaces.
2. Type the command with that name:

   ```text
   /initialize-holmes diagram DIAGRAM-NAME
   ```

   Without a name, Claude asks for it. It remembers the name for next time, saves the original as `system-diagram.json` and creates `team-knowledge/system-diagram.md`.
3. Check `system-diagram.md`. Diagrams are often out of date, so remove services that no longer exist and open a few links.

From now on, Claude uses this file in every run. When the diagram changes in diagram-mcp, run `/initialize-holmes diagram` again. Claude shows you the differences before it changes your file, so your corrections are not lost.

- **diagram-mcp isn't available?** Export the diagram as JSON, copy it into the folder, and type `/initialize-holmes diagram FILE-NAME.json`.
- **Already documented some services?** Run `/initialize-holmes update SERVICE-NAME` for each one, then `/initialize-holmes map`.
- **Service names must match.** Use the name from the Services table in the commands, or Claude may not find its links.
- **Links don't give Holmes access.** Holmes can show them to people and use the index, namespace or dashboard name in them. To read logs or metrics, it needs its own connection to Elastic and Grafana.

## Step 4 (optional): Use Confluence

Confluence can tell what the code can't: past incidents, how they were solved, and who to contact. Pages can be outdated, so Claude writes a draft and **a person checks it before anything reaches Holmes**.

**1. Find the pages, once for the whole system:**

```text
/initialize-holmes confluence
```

Claude asks which spaces belong to your system, and searches them for the service names, in the titles and in the text. It then shows:
- the pages it found, for each service. Remove the ones that are wrong or outdated
- **the services it found nothing about**

**2. Write a draft, for each service that has pages:**

```text
/initialize-holmes confluence SERVICE-NAME
```

For pages about the whole system, write `system` instead of a service name.

**3. Check the draft** in `confluence-drafts/SERVICE-NAME.md`. Correct or delete what is wrong.

**4. Continue with step 5,** or with `/initialize-holmes update SERVICE-NAME` if the service is already documented. Claude asks whether the draft was checked, and uses it only if you say yes.

**Good to know**
- **Hebrew pages are fine.** The drafts are in English, because the files for Holmes are in English. Under each fact you see the original Hebrew sentence, so you can check the translation.
- **A page about several services** is read for each of them. Each draft gets only the facts about its own service. When it isn't clear which service a sentence is about, Claude asks instead of guessing.
- **Nothing found for a service?** The pages may use another name, for example a Hebrew one. Run `/initialize-holmes confluence` again and tell Claude that name.
- **The code wins.** When Confluence contradicts the code, the file for Holmes follows the code, and the report shows the conflict.

## Step 5: Document a service

Start with a service you know well, so you can judge the result:

```text
/initialize-holmes service SERVICE-NAME
```

The first time, Claude asks for:

| Question | Answer | Example |
|---|---|---|
| GitLab project | the GitLab address without the domain at the start. Claude can search for it | `shop/orders` |
| Branch | the branch that runs in production | `main` |
| Helm or deployment project | where the real topic names and addresses are usually kept. `none` if there isn't one | `shop/helm-charts` |

When it finishes, you have two new files:

- `skills/SERVICE-NAME/SKILL.md`: for Holmes
- `reports/SERVICE-NAME-report.md`: for you

Check them (step 6). For the next service, type `/clear` and then `/initialize-holmes service` with its name. Start with the services that matter most in incidents.

## Step 6: Check the result

Holmes will trust this file, so a person who knows the service should read it. Check in this order:

1. **Safety section.** Is every "do not" correct? This is the most important part, because a mistake here can make an incident worse.
2. **Interfaces table.** Are all Kafka topics, HTTP calls and databases there, with the names used in production?
3. **Known failure modes.** Do they match what really happens? Pay attention to the ones marked `(inferred)`: Claude could not prove those.
4. **No secrets.** There must be no passwords, tokens or keys.
5. **The report.** Read "Open questions" and "Conflicts".

**Found a mistake?** Don't fix only the skill file. Write the correct fact in `team-knowledge/SERVICE-NAME.md` and run `/initialize-holmes update SERVICE-NAME`, so the correction also survives the next update.

## Step 7: Add what the team knows

Some things are not in the code: past incidents, who to call, what looks bad but is normal.

1. Take the questions from `team-questions.md` and the open questions from the report. Start with the ones marked ⭐.
2. Write the answers here:
   - About the whole system: `team-knowledge/system.md`
   - About one service: `team-knowledge/SERVICE-NAME.md`
3. Fill in `log-fields.md` and paste it into `team-knowledge/system.md`. This is where you explain fields such as `component`.
4. For each affected service that is already documented, run:

```text
/initialize-holmes update SERVICE-NAME
```

Claude changes only what is affected. If an answer contradicts the code, it tells you in the report under "Conflicts".

Short answers are fine. Never write passwords, tokens or customer data.

## Step 8: Build the map of all services

The map shows which service talks to which, through Kafka topics, HTTP requests or shared databases, and how a failure spreads. Build it when at least two connected services are documented. Until all of them are, some connections will be missing.

```text
/initialize-holmes map
```

You get:

- `skills/system-map/SKILL.md`: the map for Holmes
- `reports/system-map.md`: a diagram for people. GitLab shows it as a picture when you open the file there
- `reports/system-map-report.md`: connections that could not be matched. A "possible mismatch" can be a real mistake, such as two different spellings of a topic

## Step 9: Give the files to Holmes

In this step, replace the words that start with `YOUR-` with your own values.

Holmes must be version **0.26.0 or newer**. The simplest way is a Git project that Holmes reads by itself.

**1. Put the `holmes-docs` folder in a new GitLab project, without `system-diagram.json`.** Its links can contain access tokens. The file `.gitignore` in the folder keeps JSON files out when you use `git`, but not when you upload files in the browser. Make changes through merge requests, so someone reviews what Holmes learns.

**2. Create a token that can only read this project,** with permission to read the repository.

**3. Save the token as a Secret in OpenShift.** The first command waits for you to paste the token and press Enter. Nothing appears on the screen, and the token is not kept in your command history:

```bash
read -rs SKILLS_TOKEN
```

```bash
oc create secret generic holmes-skills-git -n YOUR-HOLMES-NAMESPACE --from-literal=token="$SKILLS_TOKEN"
```

**4. Add this to the Helm values of Holmes:**

```yaml
skillRepos:
  - url: https://YOUR-GITLAB-ADDRESS/YOUR-GROUP/holmes-docs.git
    branch: main
    subPath: skills
    tokenSecret:
      name: holmes-skills-git
      key: token
```

If Holmes was installed as part of Robusta, put this block under `holmes:`.

**5. Update Holmes with `helm upgrade`,** the same way your team normally does. From then on, Holmes picks up changes from GitLab by itself, about every 5 minutes.

**Good to know**
- `subPath: skills` means Holmes reads only the `skills` folder.
- The address must start with `https://`. SSH addresses don't work.
- Every skill must be `skills/NAME/SKILL.md`. Holmes ignores any other `.md` file.

**Does Holmes run from the command line instead?** Add this to `~/.holmes/config.yaml`:

```yaml
custom_skill_paths:
  - /YOUR-PATH/holmes-docs/skills
```

## Step 10: Test Holmes

1. **Does it find the files?** Ask Holmes: "Which skills do you have about SERVICE-NAME?"
2. **Does it help?** Ask about a real past incident you know the answer to. Describe only the symptom, not the cause. For example: "Orders from this morning are missing in the database. Why, and what should we do?"
3. **Compare the answer with what really happened:**
   - Did it find the real cause?
   - Did it name all the affected services?
   - Did it suggest anything unsafe?

Did it miss something? Add that fact to `team-knowledge` and run `/initialize-holmes update SERVICE-NAME`.

**Remember:** Holmes gets facts from the files, and live data from its own connections. The files don't give it access to Kafka, Elastic or OpenShift. Those are set up in Holmes itself.

## Step 11: Keep the files up to date

| What happened | What to do |
|---|---|
| A service's code or settings changed | `/initialize-holmes update SERVICE-NAME` |
| The team learned something, for example after an incident | write it in `team-knowledge`, then `/initialize-holmes update SERVICE-NAME` |
| A new service was added | `/initialize-holmes service SERVICE-NAME`, then `/initialize-holmes map` |
| A topic, address or connection changed | `/initialize-holmes update` for the services involved, then `/initialize-holmes map` |
| The system diagram changed | `/initialize-holmes diagram`, then `/initialize-holmes update` for the services involved, then `/initialize-holmes map` |
| A service was removed | delete its folder in `skills` and its line in `holmes-settings.md`, then `/initialize-holmes map` |

After every incident, ask: "What would have helped Holmes find this faster?" Those answers are the most valuable ones.

---

## Problems and solutions

| Problem | Solution |
|---|---|
| GitLab is missing in `/mcp` | It was probably set up for another folder only. Add it again for all folders (user scope), or start Claude where it was set up |
| GitLab is there, but not connected | Check that the token has not expired and that GitLab is reachable from your computer |
| `diagram-mcp` is missing or not connected in `/mcp` | Same as for GitLab: check where it was set up and that you have access. Or use an exported JSON file (step 3) |
| Claude can't find the diagram in diagram-mcp | The name must be exactly the same. Copy it from diagram-mcp instead of typing it |
| Claude uses the wrong diagram | Run `/initialize-holmes diagram DIAGRAM-NAME` with the right name |
| Atlassian is missing or not connected in `/mcp` | Check where it was set up and that you can open Confluence. You can also skip step 4 |
| Claude misses a Confluence page you know | Run `/initialize-holmes confluence` again and give Claude the link, or the name the page uses for the service |
| "Project not found" | Check the project path, and that your token can read that project |
| `/initialize-holmes` doesn't exist | Start Claude from the `holmes-docs` folder. If it is still missing, check that the hidden file `.claude/skills/initialize-holmes/SKILL.md` was copied too |
| `/initialize-holmes` uses a wrong project or branch | Correct it in `holmes-settings.md` |
| OpenCode asks about, or blocks, a tool that only reads | Check that the MCPs are named `gitlab`, `diagram-mcp` and `atlassian`. Otherwise add the tool's name to the "only read" rules in `.opencode/opencode.jsonc` |
| OpenCode writes no files | Switch from `plan` to `build` |
| Claude stopped in the middle | Write "continue". If that doesn't help, type `/clear` and run the command again |
| Reading through GitLab is very slow | Clone the project, and write that folder's path instead of the GitLab project in `holmes-settings.md` |
| Topic names look like defaults, not production names | The Helm or deployment project is missing in `holmes-settings.md`. Add it, then run `/initialize-holmes update SERVICE-NAME` |
| A skill file has no links | Check that the service is in `team-knowledge/system-diagram.md` under the same name, then run `/initialize-holmes update SERVICE-NAME` |
| A skill file has a mistake | Correct it in `team-knowledge`, then run `/initialize-holmes update SERVICE-NAME` |
| Holmes doesn't know a skill | Check the version (0.26.0 or newer), the path `skills/NAME/SKILL.md`, and the Holmes logs for messages about the skill repo |
| Holmes can't download from GitLab because of a certificate | Your GitLab probably uses an internal certificate. Ask whoever runs Holmes to add it |
| Holmes fails with "context length" or "maximum tokens" | Ask whoever runs the model for its context size, and set `OVERRIDE_MAX_CONTENT_SIZE` in Holmes to that number |

## Safety rules

1. Claude only reads from GitLab, diagram-mcp and Confluence. Refuse any tool that changes something.
2. No passwords, tokens, keys or customer data in any file here. Holmes sends this text to an AI model.
3. A person reviews every skill before Holmes uses it.
4. Holmes gives advice. People decide and make the changes.
