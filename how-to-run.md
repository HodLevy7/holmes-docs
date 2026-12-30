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

**Several environments:** a service usually has several `appsettings.ENV.json` files, for example two for production and one for load tests. Each has its own Consul, with different values in the same keys. Claude finds them and shows you a table with the name, type and Consul address of each one. Check it carefully, because your token is sent to these addresses. If only a host is written in `ConsulAddress`, Claude also asks for `http` or `https` and the port. You confirm once. Claude saves the table in `holmes-settings.md` and in `skills/system.md`, and gives the addresses to the script.

The script reads all environments in one run. The file of the service shows the production environments in one column, so a value that is the same in all of them appears only once:

| Setting | Consul key | prod-a, prod-b | load |
|---|---|---|---|
| `Payments:TimeoutSeconds` | `Orders/Payments#TimeoutSeconds` | `30` | `5` |
| `Kafka:TopicName` | `Orders/Kafka#TopicName` | `orders.a` (prod-a), `orders.b` (prod-b) | `load.orders` |
| `Kafka:Brokers` | `Orders/Kafka#Brokers` | shared Kafka `main` | shared Kafka `main` |

How to recognize each environment is written once, in `skills/system.md`.

**Shared Kafka brokers:** the clusters that all your services use are listed once in `skills/system.md`, each with a short name and its brokers in every environment. The first time, Claude asks you for them. In the services, the script writes only the name, such as shared Kafka `main`. If a service moves to another Kafka, you see it as a change.

**What the script does:** when a value refers to another `ConsulKey`, it reads that key too, until it reaches the final value. It only reads. It hides values whose name or form looks like a password or token, but it can't recognise every secret, so the token should not have access to secrets.

**The map of keys:** each `skills/services/SERVICE-NAME.md` has a table with the settings, their Consul keys and their values. Keys that several services use are in `skills/system.md`. Claude chooses the keys, and the script fills in the values. When values change in Consul, refresh all the files without Claude:

```bash
python3 consul_values.py --update "skills/**/*.md"
```

- `CHANGED`: the old and the new value. The script corrected the table, and also topic names and addresses in the rest of the file.
- `CHECK`: something a person must look at, such as an old value that may still be in the text. A changed value is shown only once, so handle it right away, or run `/initialize-holmes update SERVICE-NAME`. A key that can't be read is shown every time, until it is fixed.

**Include a key that Claude left out:** when Claude finishes a service, it shows a numbered list of the Consul settings it left out. The same list is in `reports/SERVICE-NAME-report.md`. Answer in the chat before you type `/clear`, with a reason if you know it:

```text
Include 2 and 5. Number 2 matters because orders above this limit are rejected.
```

Claude adds them to the file of the service and remembers them in `team-knowledge/SERVICE-NAME.md`, so they stay after every update. To do it later, write the lines there yourself and run `/initialize-holmes update SERVICE-NAME`:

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
| `/initialize-holmes logs` | describes the log index, so that Holmes can search it |
| `/initialize-holmes map` | builds the map of all services |
| `/initialize-holmes diagram DIAGRAM-NAME` | adds the relationships between services from the traceit diagram |
| `/initialize-holmes confluence` | finds the useful Confluence pages |
| `/initialize-holmes confluence SERVICE-NAME` | writes a draft from the pages of one service |
| `/initialize-holmes status` | only shows what is done and what is missing |
| `/initialize-holmes help` | shows the list of commands |

Replace `SERVICE-NAME` with the service's deployment name in OpenShift, for example `/initialize-holmes service orders`, and `DIAGRAM-NAME` with the exact name in traceit. **Type `/clear` before each new `/initialize-holmes` command,** so services don't get mixed up.

| Step | What you do | How often |
|---|---|---|
| 1 | Prepare the folder | once |
| 2 | Check the connections (see "Before you start") | once |
| 3 | Optional: add the relationships from the system diagram | once, and when the diagram changes |
| 4 | Optional: use Confluence | once to find the pages, then once per service |
| 5 | Document a service | once per service |
| 6 | Check the result | after every run |
| 7 | Add what the team knows | when you have answers |
| 8 | Describe the logs | once, when the services are documented |
| 9 | Build the map of all services | when the services are documented |
| 10 | Copy the files to the Holmes repo | after every new or updated file |
| 11 | Test Holmes | after step 10 |
| 12 | Keep the files up to date | when something changes |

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
  document_all.py          documents all remaining services while you are away. You run it
  copy_to_holmes.py        copies the finished files to the Holmes repo. You run it
  team-knowledge/          the team's answers. You write here
  skills/                  the files for Holmes. Claude writes here
    services/              one file for each service, such as orders.md
    system.md              what the services share
    system-map.md          which service talks to which
  reports/                 reports for you to review. Holmes does not read them
  .claude/                 the /initialize-holmes command. Hidden on most computers, so copy the whole folder
  .opencode/               the same command and the permission rules for OpenCode. Also hidden. It uses .claude/ too
  .gitignore               keeps the diagram and Elasticsearch JSON files out of GitLab. Also hidden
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

## Step 3 (optional): Add the relationships from the system diagram

Our system diagram is in traceit. Claude takes only one thing from it: **which service is related to which**. Links and other data in the diagram are ignored. Kafka connections are not in the diagram, so they come from the code.

1. Copy the exact name of the diagram from traceit, with the same capital letters and spaces.
2. Type the command with that name:

   ```text
   /initialize-holmes diagram DIAGRAM-NAME
   ```

   Without a name, Claude asks for it. It remembers the name for next time and saves the original as `system-diagram.json`.
3. Check the "Relationships" in `skills/system.md`. Diagrams are often out of date, so remove what is no longer true.

When the diagram changes in traceit, run `/initialize-holmes diagram` again. Claude shows you the differences before it changes your file, so your corrections are not lost.

- **traceit isn't available?** Export the diagram as JSON, copy it into the folder, and type `/initialize-holmes diagram FILE-NAME.json`.
- **Do you have `team-knowledge/system-diagram.md`?** It is from an older version of this kit. Claude moves its relationships to the system file, and then you can delete it.

### The system file

`skills/system.md` has everything that **several services share**, so that it isn't repeated in every service file. Holmes reads it together with the file of a service.

| Part of the file | Where it comes from |
|---|---|
| Environments, Kafka brokers and authentication, Oracle, failures of shared libraries | Claude adds to them each time it documents a service |
| Relationships | the traceit diagram |
| Logs | first from the code, then checked against Elasticsearch in step 8 |

Claude also writes the name and description at the top. The description tells Holmes when to read this file.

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

If the deployment files don't show which **cluster** an environment runs in, Claude asks for that too.

When it finishes, you have two new files:

- `skills/services/SERVICE-NAME.md`: for Holmes
- `reports/SERVICE-NAME-report.md`: for you

What the services share goes in the system file, `skills/system.md`, and the file of the service only refers to it. Something that Claude saw in only one service, but that may be shared, stays there and is listed in the report under "Maybe shared". When another service has it too, Claude moves it to the system file.

Check them (step 6). For the next service, type `/clear` and then `/initialize-holmes service` with its name. Start with the services that matter most in incidents.

### Document all remaining services while you are away

`document_all.py` documents every service that has no file yet, one after the other. Each service gets its own new Claude session, so details of different services don't get mixed up. It works only with Claude, not with OpenCode.

**Before the first time**
1. Add the relationships (step 3). The script takes the services from there and from `holmes-settings.md`. It skips names in Hebrew.
2. Document one or two services yourself, as described above. Claude then knows your environments and Consul addresses, and uses only those.
3. Close other Claude sessions that work in this folder.

**Run it in the terminal, not in Claude**

See which services are left:

```bash
python3 document_all.py --list
```

Try it with two services, and check their files:

```bash
python3 document_all.py --limit 2
```

Then run all of them:

```bash
python3 document_all.py
```

It first tests Claude and GitLab. Wait for "You can leave now". Keep the computer on, connected to power, and awake.

**What happens when...**

| Situation | What the script does |
|---|---|
| The service isn't found after 3 searches in GitLab | writes a report that says so, and continues |
| Several projects could be the right one | takes the best match, and marks the service `CHECK THE PROJECT` |
| Claude has a question | chooses the best option, and lists it under "Decisions Claude made" |
| One service takes more than 60 minutes | Claude may not read any more, and gets 10 minutes to save what it has. Change the time with `--minutes 90` |
| The usage limit of Claude is reached | waits up to 12 hours, and then continues the same session |
| A session fails | tries once more, and keeps what was saved. Only when a file is broken, it puts the files back |
| Three services fail in a row | stops, because something general is wrong |

Two things Claude never decides alone: it calls no Consul address that isn't in `holmes-settings.md`, and it writes `not known` when nothing points to an answer.

**When you are back**
1. Open `reports/all-services.md`. The table shows the result of every service, and below it are all the decisions Claude made.
2. Start with the services marked `CHECK THE PROJECT`. If the project is wrong, start `claude` and write:

   ```text
   The right project for SERVICE-NAME is GROUP/PROJECT. Correct it in holmes-settings.md, remove what came from the wrong project from skills/system.md, and delete skills/services/SERVICE-NAME.md and its report.
   ```

   Then run `python3 document_all.py --only SERVICE-NAME`.
3. If another decision is wrong, start `claude` and write:

   ```text
   In reports/SERVICE-NAME-report.md, decision NUMBER is wrong. The right answer is ANSWER. Correct it in all files.
   ```

4. Check each new file (step 6). "Done" means that Claude finished, not that a person checked it. Copy the files to Holmes only after that.
5. "Not found" can also mean that your GitLab token has no access. Add the project to `holmes-settings.md`, and run the script with `--only SERVICE-NAME`.
6. Run `python3 document_all.py` again. It completes what is partly done, and tries again what failed.

To stop it, press Ctrl+C. During the run, Claude can only read from GitLab, and can change only the files in `skills`, `reports` and `holmes-settings.md`. The folder `logs` shows everything it did, including code it read, so don't share it.

## Step 6: Check the result

Holmes will trust this file, so a person who knows the service should read it. Check in this order:

1. **Safety section.** Is every "do not" correct? This is the most important part, because a mistake here can make an incident worse.
2. **Where it runs.** Are the cluster, namespace and deployment name right for every environment? Holmes looks for the pods there. They come from the Helm and configuration files.
3. **Interfaces table.** Are all Kafka topics, HTTP calls and databases there, with the names used in production?
4. **Known failure modes.** Do they match what really happens? Pay attention to the ones marked `(inferred)`: Claude could not prove those.
5. **Values from Consul**, if the file has this table. Are the important settings there? The environments are in `skills/system.md`: check their type, address and how to recognize them. If one is missing, tell Claude to include it (see "Consul" at the start).
6. **No secrets and no links.** There must be no passwords, tokens or keys, and no links to web pages, because Holmes can't open them.
7. **The description** at the top. Holmes chooses a file by this line. It must be one line of at most 200 characters, without `:` and without quotes.
8. **What was added to the system file.** The report lists it.
9. **The report.** Read "Open questions" and "Conflicts".

**Found a mistake?** Don't fix only the skill file. Write the correct fact in `team-knowledge/SERVICE-NAME.md` and run `/initialize-holmes update SERVICE-NAME`, so the correction also survives the next update.

## Step 7: Add what the team knows

Some things are not in the code: past incidents, who to call, what looks bad but is normal.

1. Take the questions from `team-questions.md` and the open questions from the report. Start with the ones marked ⭐.
2. Write the answers here:
   - About the whole system: `team-knowledge/system.md`
   - About one service: `team-knowledge/SERVICE-NAME.md`
3. If you know what your log fields mean, fill in `log-fields.md` and paste it into `team-knowledge/system.md`. This is where you explain fields such as `ComponentName`. Claude uses it in step 8, and asks there about the fields it does not understand.
4. For each affected service that is already documented, run:

```text
/initialize-holmes update SERVICE-NAME
```

Claude changes only what is affected. If an answer contradicts the code, it tells you in the report under "Conflicts".

Short answers are fine. Never write passwords, tokens or customer data.

## Step 8: Describe the logs

Holmes reads the logs directly from Elasticsearch. To search well, it must know the index, the exact field names, their types and what the values mean. Claude learns the meaning from the code, and the exact names from the index. That is why this step comes **after the services are documented**.

1. Type:

   ```text
   /initialize-holmes logs
   ```

2. Claude asks for the name or pattern of the index, for example `app-logs-*`, and for the GitLab project with the Logstash pipeline. Write `none` if there isn't one.
3. Claude needs the **mapping**: the list of all fields in the index. It contains no log lines. If no Elasticsearch MCP is connected, get it yourself in your own terminal. Each command asks for the password and doesn't show it. First find the newest index:

   ```bash
   curl -u ELASTIC-USER "https://ELASTIC-ADDRESS:9200/_cat/indices/INDEX-PATTERN?h=index&s=creation.date:desc"
   ```

   Then save the mapping of the first one in the `holmes-docs` folder:

   ```bash
   curl -f -u ELASTIC-USER "https://ELASTIC-ADDRESS:9200/INDEX-NAME/_mapping" -o elastic-mapping.json
   ```

   Do you have several indexes? Save each one as `elastic-mapping-NAME.json`.
4. Claude gives you one more command, which saves `elastic-values.json`. It lists which values appear in fields such as the service name and the log level, with counts. It returns no log lines.
5. Claude shows a numbered list of fields it does not understand. Answer the ones you know.

The result is the "Logs" part of `skills/system.md`: the index, the useful fields, and example searches. Claude also corrects the log filter in the file of each service. Try one of the examples before you give the files to Holmes.

**Good to know**
- Use an Elasticsearch user that can only **read** these indexes.
- For a certificate error, add `--cacert PATH/ca.crt` to the command. Whoever manages the ECK cluster can give you the address, the user and this file. An address that ends in `.svc` works only inside OpenShift, so ask for one that works from your computer.
- **You can't get the mapping?** Claude writes this part from the code only, and marks it as not checked.
- Run it again when the log format or the Logstash pipeline changes.

## Step 9: Build the map of all services

The map shows which service talks to which, through Kafka topics, HTTP requests or shared databases, and how a failure spreads. Build it when at least two connected services are documented. Until all of them are, some connections will be missing.

```text
/initialize-holmes map
```

You get:

- `skills/system-map.md`: the map for Holmes
- `reports/system-map.md`: a diagram for people. GitLab shows it as a picture when you open the file there
- `reports/system-map-report.md`: connections that could not be matched. A "possible mismatch" can be a real mistake, such as two different spellings of a topic

## Step 10: Give the files to Holmes

`holmes-docs` is your working folder. Holmes doesn't read it. Holmes reads the `skills` folder of **your Holmes repo**, so you copy the finished files there:

1. Check the new files in `holmes-docs/skills/` (step 6).
2. In the `holmes-docs` folder, run this in your terminal. `YOUR-HOLMES-REPO` is the folder of the Holmes repo on your computer:

   ```bash
   python3 copy_to_holmes.py YOUR-HOLMES-REPO
   ```

   Add `--dry-run` at the end to only see what it would do.
3. In the Holmes repo, commit and push, or open a merge request so someone reviews what Holmes learns.

**Why a script?** Holmes loads only files that are called `SKILL.md`, each in its own folder, and ignores all others without a message to you. The script copies each file to the name Holmes needs:

```text
holmes-docs/skills/services/orders.md  →  YOUR-HOLMES-REPO/skills/orders/SKILL.md
holmes-docs/skills/system.md           →  YOUR-HOLMES-REPO/skills/system/SKILL.md
holmes-docs/skills/system-map.md       →  YOUR-HOLMES-REPO/skills/system-map/SKILL.md
```

It also checks the name and description of each file, and says `NOT COPIED` with the reason if Holmes could not load it.

**Good to know**
- **Run it again after every update.** Files you change in `holmes-docs` don't reach Holmes until you copy them.
- **Make changes only in `holmes-docs`,** not in the Holmes repo. Otherwise the next copy overwrites them.
- The script copies only the files in `skills`. The reports, drafts, `team-knowledge` and all JSON files stay in `holmes-docs`. The original diagram can contain access tokens.
- It never deletes anything. Other skills in the Holmes repo stay as they are. Only a skill with the same name is replaced.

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

## Step 11: Test Holmes

1. **Does it find the files?** Ask Holmes: "Which skills do you have about SERVICE-NAME?"
2. **Does it help?** Ask about a real past incident you know the answer to. Describe only the symptom, not the cause. For example: "Orders from this morning are missing in the database. Why, and what should we do?"
3. **Compare the answer with what really happened:**
   - Did it find the real cause?
   - Did it name all the affected services?
   - Did it suggest anything unsafe?

Did it miss something? Add that fact to `team-knowledge` and run `/initialize-holmes update SERVICE-NAME`.

**Remember:** Holmes gets facts from the files, and live data from its own connections. The files don't give it access to Kafka, Elastic or OpenShift. Those are set up in Holmes itself.

## Step 12: Keep the files up to date

| What happened | What to do |
|---|---|
| A service's code or settings changed | `/initialize-holmes update SERVICE-NAME` |
| The team learned something, for example after an incident | write it in `team-knowledge`, then `/initialize-holmes update SERVICE-NAME` |
| A new service was added | `/initialize-holmes service SERVICE-NAME`, then `/initialize-holmes map` |
| A value in Consul changed | `python3 consul_values.py --update "skills/**/*.md"`, then handle the lines marked `CHECK` |
| The log format or the Logstash pipeline changed | get the new mapping (step 8), then `/initialize-holmes logs` |
| A service uses a new Consul key | `/initialize-holmes update SERVICE-NAME` |
| A shared Kafka got other brokers | in Consul: the same command. Otherwise correct them in `skills/system.md` |
| A topic, address or connection changed | `/initialize-holmes update` for the services involved, then `/initialize-holmes map` |
| A service moved to another cluster or namespace | `/initialize-holmes update SERVICE-NAME` |
| The system diagram changed | `/initialize-holmes diagram`, then `/initialize-holmes map` |
| A service was removed | delete its file in `holmes-docs/skills/services`, its folder in the Holmes repo, and its line in `holmes-settings.md`, then `/initialize-holmes map` |

**After each of these, check the changed files and run `copy_to_holmes.py` again (step 10).** Otherwise Holmes keeps using the old version.

After every incident, ask: "What would have helped Holmes find this faster?" Those answers are the most valuable ones.

---

## Did you use an older version of this kit?

Replace all the files, but **keep** your `skills`, `reports` and `team-knowledge` folders, `holmes-settings.md`, and your Confluence files. Then run `/initialize-holmes`. Claude moves the files to the new layout, such as `skills/orders/SKILL.md` to `skills/services/orders.md`. Then it suggests `/initialize-holmes update SERVICE-NAME` for each service from the old version. This:

- removes the links, and adds the cluster, namespace and deployment name
- moves what the services share to `skills/system.md`
- shortens the description

In the Holmes repo nothing moves: `copy_to_holmes.py` replaces the old files there.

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
| Consul: "is not a full Consul address" | Correct the address in `holmes-settings.md`, and in the Environments table of `skills/system.md`. It needs `http://` or `https://`, and usually a port |
| A skill file still has links | It is from an older version of this kit. Run `/initialize-holmes update SERVICE-NAME` |
| "Where it runs" says `not known` | Add the Helm or deployment project in `holmes-settings.md`, or write the cluster in its table of environments. Then run `/initialize-holmes update SERVICE-NAME` |
| Consul: "no Consul address for ..." | Add the environment to the Environments table in `skills/system.md` |
| `copy_to_holmes.py` says NOT COPIED | The line below it says what to correct in that file. Correct it, or ask Claude to, and run the script again |
| Holmes ignores a file in the Holmes repo | It must be called `SKILL.md`, in its own folder. Use `copy_to_holmes.py` instead of copying by hand |
| Holmes finds no logs, or searches the wrong field | Run `/initialize-holmes logs` with a new mapping |
| A skill file has a mistake | Correct it in `team-knowledge`, then run `/initialize-holmes update SERVICE-NAME` |
| Holmes doesn't know a skill, or uses an old version | Check that you ran `copy_to_holmes.py` and that the change was merged. Then check the version (0.26.0 or newer), the path `skills/NAME/SKILL.md`, and the Holmes logs for messages about the skill repo |
| Holmes can't download from GitLab because of a certificate | Your GitLab probably uses an internal certificate. Ask whoever runs Holmes to add it |
| Holmes fails with "context length" or "maximum tokens" | Ask whoever runs the model for its context size, and set `OVERRIDE_MAX_CONTENT_SIZE` in Holmes to that number |

## Safety rules

1. Claude only reads from GitLab, traceit, Confluence, Elasticsearch and Consul. Refuse any tool that changes something.
2. No passwords, tokens, keys or customer data in any file here. Holmes sends this text to an AI model.
3. A person reviews every skill before Holmes uses it.
4. Holmes gives advice. People decide and make the changes.
