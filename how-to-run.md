# Guide: create documentation for Holmes with Claude or OpenCode

## Before you start: connect the MCPs

An MCP is a connection that lets Claude or OpenCode read from another system. Each person does this once on their own computer.

> **To do before sharing this guide:** fill in the table and the commands below, then delete this note.

| MCP | Used for | Required? | Type | Address or command | Where to get a token |
|---|---|---|---|---|---|
| `gitlab` | reading the code | yes | FILL-IN: web address or local | FILL-IN | FILL-IN |
| `traceit` | the system diagram | no | FILL-IN: web address or local | FILL-IN | FILL-IN |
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
- `MCP-NAME`: `gitlab`, `traceit` or `atlassian`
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

In OpenCode, the names must be exactly `gitlab`, `traceit` and `atlassian`, because the permission rules in this folder use them.

### 4. Consul (only if your services use it)

Consul needs no MCP and no extra command. When Claude documents a service and finds the field `ConsulAddress` in its `appsettings` files, in any folder of the repo, it runs the script `consul_values.py` by itself. For other services, it skips Consul. It needs Python 3.8 or newer.

If your Consul asks for a token, enter it in the same terminal **before** you start Claude or OpenCode. Use a token that can only read:

```bash
read -rs CONSUL_HTTP_TOKEN && export CONSUL_HTTP_TOKEN
```

This lasts until you close the terminal. Never write the token in the chat.

**Does an environment need its own token?** Add its name to the variable, in capital letters and with `_` instead of `-` or `.`: `CONSUL_HTTP_TOKEN_PROD_A` for `prod-a`. The other environments use `CONSUL_HTTP_TOKEN`.

**Don't want to enter it every time?** In Claude, you can save it once in your personal settings. Create the file `.claude/settings.local.json` in the `holmes-docs` folder:

```json
{
  "env": {
    "CONSUL_HTTP_TOKEN": "YOUR-TOKEN"
  }
}
```

Then start Claude again. Before you do this, know that:
- The token is saved as plain text. Use only a token that can read and has no access to secrets.
- Use `settings.local.json`, not `settings.json`. `.gitignore` keeps it out of Git, but not out of a ZIP: delete it before you share the folder.
- It works only inside Claude. For OpenCode, or when you run `consul_values.py` yourself, use the terminal command above.

**Several environments:** a service usually has several `appsettings.ENV.json` files, for example two for production and one for load tests. Each has its own Consul, with different values in the same keys. Claude finds them and shows you a table with the name, type and Consul address of each one. Check it carefully, because your token is sent to these addresses. If only a host is written in `ConsulAddress`, Claude also asks for `http` or `https` and the port. You confirm once. Claude saves the table in `holmes-settings.md` and in each `SKILL.md`, and gives the addresses to the script.

The script reads all environments in one run, and the `SKILL.md` shows their values side by side:

| Setting | Consul key | prod-a | prod-b | load |
|---|---|---|---|---|
| `Kafka:TopicName` | `Orders/Kafka#TopicName` | `orders.a` | `orders.b` | `load.orders` |

Above it, a table says how to recognize each environment, so that Holmes uses the right column.

**What the script does:** when a value refers to another `ConsulKey`, it reads that key too, until it reaches the final value. It only reads. It hides values whose name or form looks like a password or token, but it can't recognise every secret, so the token should not have access to secrets.

**The map of keys:** each `skills/SERVICE-NAME/SKILL.md` has a table with the settings, their Consul keys and their values. Claude chooses the keys, and the script fills in the values. When values change in Consul, refresh all the files without Claude:

```bash
python3 consul_values.py --update "skills/*/SKILL.md"
```

- `CHANGED`: the old and the new value. The script corrected the table, and also topic names and addresses in the rest of the file.
- `CHECK`: something a person must look at, such as an old value that may still be in the text. A changed value is shown only once, so handle it right away, or run `/initialize-holmes update SERVICE-NAME`. A key that can't be read is shown every time, until it is fixed.

**Include a key that Claude left out:** when Claude finishes a service, it shows a numbered list of the Consul settings it left out. The same list is in `reports/SERVICE-NAME-report.md`. Answer in the chat before you type `/clear`, with a reason if you know it:

```text
Include 2 and 5. Number 2 matters because orders above this limit are rejected.
```

Claude adds them to the `SKILL.md` and remembers them in `team-knowledge/SERVICE-NAME.md`, so they stay after every update. To do it later, write the lines there yourself and run `/initialize-holmes update SERVICE-NAME`:

```markdown
## Consul keys to include
- `Orders:MaxAmount`: orders above this limit are rejected
- `Shared:Flags:Maintenance = Shared/Flags/Maintenance`: when true, no orders are processed
```

The second line is for a key that is only in Consul and not in `appsettings`: write a name, `=`, and its path in Consul.

Add `--dry-run` to the `--update` command to see the changes without saving. Review the changes before you give them to Holmes. If the script says that `system-map` still mentions an old value, run `/initialize-holmes map`.

To see all the Consul values of a service, run it on a copy of the service's code:

```bash
python3 consul_values.py --settings PATH/appsettings.json --env NAME CONSUL-ADDRESS PATH/appsettings.ENV.json
```

Repeat `--env` with its three values for each environment. Write the full address, such as `https://CONSUL-HOST:8501`. Add `--only kafka` to see only the Kafka settings. On Windows, the command may be `python` instead of `python3`.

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
| `/initialize-holmes diagram DIAGRAM-NAME` | gets the system diagram from traceit and adds it |
| `/initialize-holmes confluence` | finds the useful Confluence pages |
| `/initialize-holmes confluence SERVICE-NAME` | writes a draft from the pages of one service |
| `/initialize-holmes status` | only shows what is done and what is missing |
| `/initialize-holmes help` | shows the list of commands |

Replace `SERVICE-NAME` with the service's deployment name in OpenShift, for example `/initialize-holmes service orders`, and `DIAGRAM-NAME` with the exact name in traceit. **Type `/clear` before each new `/initialize-holmes` command,** so services don't get mixed up.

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
| 9 | Copy the files to the Holmes repo | after every new or updated file |
| 10 | Test Holmes | after step 9 |
| 11 | Keep the files up to date | when something changes |

Short on time? Do steps 1, 2, 5 and 6 with one service, then 9 and 10. That already shows whether it helps.

---

## Step 1: Prepare the folder

**You need:** Claude Code or OpenCode (version 2), the GitLab MCP connected (and `traceit` and Atlassian, if you have them), and permission to read the GitLab projects.

Download the ZIP file and unpack it. If the folder is called `holmes-docs-main`, rename it to `holmes-docs`. You get this:

```text
holmes-docs/
  commands.md              one page with all the commands, to share with the team
  how-to-run.md            this guide
  holmes-doc-prompt.md     the instructions Claude follows. Do not edit
  team-questions.md        questions for the team
  log-fields.md            template for explaining our log fields
  consul_values.py         reads values from Consul. Claude runs it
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
3. Type `/mcp`. GitLab, `traceit` and Atlassian should appear as connected. Only GitLab is required: without `traceit` skip step 3, and without Atlassian skip step 4.
4. Type `/initialize-holmes status`. You should see that nothing is documented yet.

**Claude asks before it uses a tool.** Approve tools that read (`get`, `list`, `search`, `export`). Refuse tools that `create`, `update` or `delete`. In OpenCode, the rules allow most tools that read and block most tools that change something. For anything else it asks, so read before you approve. A GitLab token with read-only access is the safest.

## Step 3 (optional): Add the system diagram

Our system diagram is in traceit. It has the services, their relationships and links to OpenShift, Kibana and Grafana. Holmes can't use the diagram itself, so Claude gets it from traceit as JSON and turns it into a short file.

**What each source gives:**

| From the diagram | From the code, through the GitLab MCP |
|---|---|
| which services exist and how they are related | Kafka topics, producers, consumers and consumer groups |
| links to OpenShift, Kibana and Grafana | addresses, settings, error messages, and what happens in a failure |

1. Copy the exact name of the diagram from traceit, with the same capital letters and spaces.
2. Type the command with that name:

   ```text
   /initialize-holmes diagram DIAGRAM-NAME
   ```

   Without a name, Claude asks for it. It remembers the name for next time, saves the original as `system-diagram.json` and creates `team-knowledge/system-diagram.md`.
3. Check `system-diagram.md`. Diagrams are often out of date, so remove services that no longer exist and open a few links.

From now on, Claude uses this file in every run. When the diagram changes in traceit, run `/initialize-holmes diagram` again. Claude shows you the differences before it changes your file, so your corrections are not lost.

- **traceit isn't available?** Export the diagram as JSON, copy it into the folder, and type `/initialize-holmes diagram FILE-NAME.json`.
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
4. **Values from Consul**, if the file has this table. Is every environment there, with the right type, address and way to recognize it? Are the important settings there? If one is missing, tell Claude to include it (see "Consul" at the start).
5. **No secrets.** There must be no passwords, tokens or keys.
6. **The report.** Read "Open questions" and "Conflicts".

**Found a mistake?** Don't fix only the skill file. Write the correct fact in `team-knowledge/SERVICE-NAME.md` and run `/initialize-holmes update SERVICE-NAME`, so the correction also survives the next update.

## Step 7: Add what the team knows

Some things are not in the code: past incidents, who to call, what looks bad but is normal.

1. Take the questions from `team-questions.md` and the open questions from the report. Start with the ones marked ⭐.
2. Write the answers here:
   - About the whole system: `team-knowledge/system.md`
   - About one service: `team-knowledge/SERVICE-NAME.md`
3. Fill in `log-fields.md` and paste it into `team-knowledge/system.md`. This is where you explain fields such as `ComponentName`.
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

`holmes-docs` is your working folder. Holmes doesn't read it. Holmes reads the `skills` folder of **your Holmes repo**, so you copy the finished files there:

1. Check the new files in `holmes-docs/skills/` (step 6).
2. Copy the **folders inside** `holmes-docs/skills/` into the `skills` folder of your Holmes repo. Copy the whole folder of each service, not only the file, and `system-map` too if you built it:

   ```text
   holmes-docs/skills/orders/SKILL.md      →   YOUR-HOLMES-REPO/skills/orders/SKILL.md
   holmes-docs/skills/system-map/SKILL.md  →   YOUR-HOLMES-REPO/skills/system-map/SKILL.md
   ```

3. In the Holmes repo, commit and push, or open a merge request so someone reviews what Holmes learns.

**Good to know**
- **Copy again after every update.** Files you change in `holmes-docs` don't reach Holmes until you copy them.
- **Make changes only in `holmes-docs`,** not in the Holmes repo. Otherwise the next copy overwrites them.
- **Copy only what is inside `skills`.** The reports, drafts, `team-knowledge` and `system-diagram.json` stay in `holmes-docs`. The diagram's links can contain access tokens.
- Every skill must be exactly `skills/NAME/SKILL.md`. Holmes ignores any other `.md` file, and also a skill that is one folder deeper, such as `skills/skills/orders/SKILL.md`.
- Other skills that are already in the Holmes repo can stay there. Only a folder with the same name is replaced.

### Only if Holmes doesn't read your Holmes repo yet

Do this once. Replace the words that start with `YOUR-` with your own values. Holmes must be version **0.26.0 or newer**.

**1. Create a token that can only read the Holmes repo,** with permission to read the repository.

**2. Save the token as a Secret in OpenShift.** The first command waits for you to paste the token and press Enter. Nothing appears on the screen, and the token is not kept in your command history:

```bash
read -rs SKILLS_TOKEN
```

```bash
oc create secret generic holmes-skills-git -n YOUR-HOLMES-NAMESPACE --from-literal=token="$SKILLS_TOKEN"
```

**3. Add this to the Helm values of Holmes:**

```yaml
skillRepos:
  - url: https://YOUR-GITLAB-ADDRESS/YOUR-GROUP/YOUR-HOLMES-REPO.git
    branch: main
    subPath: skills
    tokenSecret:
      name: holmes-skills-git
      key: token
```

If Holmes was installed as part of Robusta, put this block under `holmes:`.

**4. Update Holmes with `helm upgrade`,** the same way your team normally does. From then on, Holmes picks up changes from GitLab by itself, about every 5 minutes.

**Good to know**
- `subPath: skills` means Holmes reads only the `skills` folder.
- The address must start with `https://`. SSH addresses don't work.

**Does Holmes run from the command line instead?** Add this to `~/.holmes/config.yaml`:

```yaml
custom_skill_paths:
  - /YOUR-PATH/YOUR-HOLMES-REPO/skills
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
| A value in Consul changed | `python3 consul_values.py --update "skills/*/SKILL.md"`, then handle the lines marked `CHECK` |
| A service uses a new Consul key | `/initialize-holmes update SERVICE-NAME` |
| A topic, address or connection changed | `/initialize-holmes update` for the services involved, then `/initialize-holmes map` |
| The system diagram changed | `/initialize-holmes diagram`, then `/initialize-holmes update` for the services involved, then `/initialize-holmes map` |
| A service was removed | delete its folder in `holmes-docs/skills` and in the Holmes repo, and its line in `holmes-settings.md`, then `/initialize-holmes map` |

**After each of these, check the changed files and copy their folders to the Holmes repo again (step 9).** Otherwise Holmes keeps using the old version.

After every incident, ask: "What would have helped Holmes find this faster?" Those answers are the most valuable ones.

---

## Problems and solutions

| Problem | Solution |
|---|---|
| GitLab is missing in `/mcp` | It was probably set up for another folder only. Add it again for all folders (user scope), or start Claude where it was set up |
| GitLab is there, but not connected | Check that the token has not expired and that GitLab is reachable from your computer |
| `traceit` is missing or not connected in `/mcp` | Same as for GitLab: check where it was set up and that you have access. Or use an exported JSON file (step 3) |
| Claude can't find the diagram in traceit | The name must be exactly the same. Copy it from traceit instead of typing it |
| Claude uses the wrong diagram | Run `/initialize-holmes diagram DIAGRAM-NAME` with the right name |
| Atlassian is missing or not connected in `/mcp` | Check where it was set up and that you can open Confluence. You can also skip step 4 |
| Claude misses a Confluence page you know | Run `/initialize-holmes confluence` again and give Claude the link, or the name the page uses for the service |
| "Project not found" | Check the project path, and that your token can read that project |
| `/initialize-holmes` doesn't exist | Start Claude from the `holmes-docs` folder. If it is still missing, check that the hidden file `.claude/skills/initialize-holmes/SKILL.md` was copied too |
| `/initialize-holmes` uses a wrong project or branch | Correct it in `holmes-settings.md` |
| OpenCode asks about, or blocks, a tool that only reads | Check that the MCPs are named `gitlab`, `traceit` and `atlassian`. Otherwise add the tool's name to the "only read" rules in `.opencode/opencode.jsonc` |
| OpenCode writes no files | Switch from `plan` to `build` |
| Claude stopped in the middle | Write "continue". If that doesn't help, type `/clear` and run the command again |
| Reading through GitLab is very slow | Clone the project, and write that folder's path instead of the GitLab project in `holmes-settings.md` |
| Topic names look like defaults, not production names | The Helm or deployment project is missing in `holmes-settings.md`. Add it, then run `/initialize-holmes update SERVICE-NAME` |
| Claude skips Consul, but the service uses it | Check that `ConsulAddress` is in one of its `appsettings` files. If the address is set somewhere else, tell Claude the address |
| Consul: "no permission" or "CONSUL_HTTP_TOKEN is not set" | Close Claude, enter the token (see "Consul" at the start of this guide), and start Claude from the same terminal |
| Consul: "Cannot reach Consul" | The other environments are still read, and old values are kept. Check the address and that your computer can reach it. For a certificate error, set `SSL_CERT_FILE` to your company's certificate file before you start Claude |
| Consul: "not found" for a key | The message names the environment. If the key exists in the others, it may really be missing there, so tell the owner of the service |
| Consul: "is not a full Consul address" | Correct the address in `holmes-settings.md`, and in the `SKILL.md` if it is there. It needs `http://` or `https://`, and usually a port |
| A skill file has no links | Check that the service is in `team-knowledge/system-diagram.md` under the same name, then run `/initialize-holmes update SERVICE-NAME` |
| A skill file has a mistake | Correct it in `team-knowledge`, then run `/initialize-holmes update SERVICE-NAME` |
| Holmes doesn't know a skill, or uses an old version | Check that you copied its folder to the Holmes repo and that the change was merged. Then check the version (0.26.0 or newer), the path `skills/NAME/SKILL.md`, and the Holmes logs for messages about the skill repo |
| Holmes can't download from GitLab because of a certificate | Your GitLab probably uses an internal certificate. Ask whoever runs Holmes to add it |
| Holmes fails with "context length" or "maximum tokens" | Ask whoever runs the model for its context size, and set `OVERRIDE_MAX_CONTENT_SIZE` in Holmes to that number |

## Safety rules

1. Claude only reads from GitLab, traceit, Confluence and Consul. Refuse any tool that changes something.
2. No passwords, tokens, keys or customer data in any file here. Holmes sends this text to an AI model.
3. A person reviews every skill before Holmes uses it.
4. Holmes gives advice. People decide and make the changes.
