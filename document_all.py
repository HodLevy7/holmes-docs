#!/usr/bin/env python3
"""Document all remaining services while you are away.

    python3 document_all.py --list        show which services are left, and do nothing
    python3 document_all.py --limit 2     a first try with two services
    python3 document_all.py               all services that are left

It takes the services from the Relationships in skills/system.md and from holmes-settings.md, and
skips those that already have a file in skills/services, and names with Hebrew letters. For each other service it starts a new
Claude session, one after the other, so that details of different services never get mixed up.

- A service without a project in GitLab gets a report that says so.
- When several projects could be the right one, Claude takes the best match and reports its choice.
- Nobody can answer questions, so Claude chooses the best option and lists its decisions.
- After --minutes, Claude may not read any more. It gets 10 minutes to save what it has.
- When the usage limit of Claude is reached, it waits and then continues the same session.
- Claude can only read from GitLab, and can write only in skills, reports and holmes-settings.md.

The results and all decisions are in reports/all-services.md. Run the same command again to
continue: it finishes what is partly done, and starts what failed or was not reached.
It needs Python 3.8 or newer, and the claude command. It does not work with OpenCode.

Exit code: 0 = finished, 1 = finished, but some services failed, 2 = could not run or stopped early.
"""
import argparse
import datetime
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS, REPORTS, LOGS = HERE / "skills", HERE / "reports", HERE / "logs"
SYSTEM, SETTINGS, SUMMARY = SKILLS / "system.md", HERE / "holmes-settings.md", REPORTS / "all-services.md"

RESULTS = {
    "DONE_CHECK_PROJECT": "done, CHECK THE PROJECT",
    "PARTIAL": "partly done",
    "FAILED": "failed",
    "NOT_FOUND": "not found in GitLab",
    "DONE": "done",
    "NOT_A_SERVICE": "not a service of ours",
    "ALREADY_DOCUMENTED": "already documented",
}
WITH_FILE = ("DONE", "DONE_CHECK_PROJECT", "PARTIAL")
FINAL = [RESULTS[k] for k in ("NOT_FOUND", "NOT_A_SERVICE", "ALREADY_DOCUMENTED")]

LIMIT = re.compile(r"(usage|session|weekly|5-hour|opus|sonnet) limit|limit reached|hit your limit|out of .*usage", re.I)
LOGIN = re.compile(r"authenticat|log ?in|api key|unauthorized|\b401\b", re.I)
LIMIT_WAIT, LIMIT_WAIT_MAX, RETRY_WAIT, GRACE = 30 * 60, 12 * 3600, 2 * 60, 10 * 60

PROMPT = """You document one service for Holmes. Nobody is at the computer, so nobody can answer a question or approve anything.

Service: {name}
File name for it: {slug}

Read .claude/skills/initialize-holmes/SKILL.md first.
{more}
## Decide by yourself
Where the instructions say to ask the user, or when several answers are possible, choose the option with the best evidence and continue. A person checks your decisions later. List each one in reports/{slug}-report.md under the heading `## Decisions I made`, the most important first:

1. **<the question>** I chose: <answer>. Why: <evidence>. Other options: <options, or none>. Used in: <files and sections>

- In the files for Holmes, mark a chosen fact with `(inferred: <why>)`, because Holmes would otherwise take it as proven.
- When nothing at all points to an answer, such as a cluster name that appears nowhere, write `not known` and list it too. Never invent a name, number or address.
- For a Safety line, choose the more careful option.

## 1. Find its project
- If holmes-settings.md has a project for this service, use that one.
- Otherwise search GitLab at most {searches} times in total: the exact name, the name without its prefix or suffix, and another spelling. Then stop searching.
- Compare the projects that may fit: same name (ignoring capital letters, - and _), the deployment name inside, and whether the code does what the relationships in skills/system.md say. Open a file in each.
- Take the best match. If anything speaks against it, or another project fits almost as well, the result is DONE_CHECK_PROJECT, the project is decision 1 with all the others you considered, and in holmes-settings.md you write `(not confirmed)` after it.
- A project that only shares a general word, such as `api` or `common`, is no match.
- An error from GitLab is not "not found". Then the result is FAILED.

If you do not continue to step 2, write only reports/{slug}-report.md: the result in words, today's date, the names you searched for, the projects that came close and why they do not fit, and the relationships of this service in skills/system.md. Create no file in skills. Then go to step 3. Use:
- NOT_FOUND: no project fits. The report also says that the project may exist without access for our GitLab token
- NOT_A_SERVICE: it is a database, Kafka, Redis, or a system of another company
- ALREADY_DOCUMENTED: its project is already in holmes-settings.md under another name, and that service has a file in skills/services. Name it

## 2. Document it
Carry out the task `service {slug}` as SKILL.md and the files it points to describe, up to and including the report, with these changes:
- The file is skills/services/{slug}.md, and `name` in it is {slug}, also when the deployment has another name. Write the real deployment name under "Where it runs".
- Never wait for the user. Decide as described above.
- Branch: the one that the deployment files or the pipeline use for production, otherwise the default branch. This is a decision too.
- You have about {minutes} minutes. Save early: as soon as you have read the main code, write the first version of the skill and the report, and then improve them.
- When a tool answers that the time is up, stop reading. Save what is proven, write in the report under `## Not finished` what is missing, and end with PARTIAL.
- Consul: use only the environments and addresses that are already in holmes-settings.md. If this service has another address, do not call it, and list it under the decisions. This is the one thing you may not decide.
- Do not use Confluence drafts that a person has not checked.
- In skills/system.md, add or correct only what this service proves. Never remove or rewrite what is there. If that file gets too long, write it in the report.
- Do the checks at the end completely, because nobody looks over your shoulder.
- Run one simple command at a time, without pipes. If a tool is refused, use another way that is allowed, or write what is missing in the report.

## 3. End
The last line of your last message must be one of these, with a few words about what a person must check first:
RESULT: DONE - <words>
RESULT: DONE_CHECK_PROJECT - <words>
RESULT: PARTIAL - <words>
RESULT: NOT_FOUND - <words>
RESULT: NOT_A_SERVICE - <words>
RESULT: ALREADY_DOCUMENTED - <words>
RESULT: FAILED - <words>
"""

MORE = """
**An earlier session did not finish this service.** Its files are there: skills/services/{slug}.md and reports/{slug}-report.md, as far as they exist. Read them first, keep what is correct and what people changed, and complete what is missing. Remove `## Not finished` from the report when nothing is missing.
"""

CONTINUE = """You were interrupted. Continue the task from where you stopped. Look first which files you already saved. All rules of the first message still apply, also the RESULT line at the end."""

TIME_UP = ("The time is up. Stop reading and searching. Save now what is proven: the skill, the report with "
           "`## Decisions I made` and `## Not finished`, and end with RESULT: PARTIAL")

CHECK_PROMPT = """This only tests the connection to GitLab. Change nothing and write no files.
Find the tools of the GitLab MCP and call one that searches or lists projects, for example for "{name}". An empty answer is fine too.
The last line of your message must be `RESULT: DONE - <name of the tool>` when GitLab answered, or `RESULT: FAILED - <reason>` when there is no GitLab MCP, the tool was refused, or GitLab gave an error."""

# ------------------------------------------------- what Claude may do (runs before every tool call)

READ_TOOL = re.compile(r"^mcp__.+?__(gitlab_)?(get|list|search|semantic_code_search|read|compare|fetch|browse|find)(_|$)", re.I)
CHANGE_WORD = re.compile(r"(^|_)(create|update|delete|write|edit|push|merge|add|remove|set|run|execute)(_|$)", re.I)
SAFE_COMMANDS = {"wc", "ls", "cat", "head", "tail", "grep"}
SAFE_GIT = {"log", "diff", "show", "ls-tree", "ls-files", "rev-parse", "grep"}


def resolve(path):
    p = Path(os.path.expanduser(str(path)))
    return (p if p.is_absolute() else HERE / p).resolve()


def may_read(path, roots):
    p = resolve(path)
    if p.name.startswith("settings") and p.parent.name == ".claude":
        return False  # can hold a token
    if "tool-results" in p.parts and "projects" in p.parts:
        return True  # Claude saves long answers of tools there
    return any(p == r or r in p.parents for r in roots)


def may_write(path):
    p = resolve(path)
    return p == SETTINGS or (p.suffix == ".md" and p != SUMMARY and (SKILLS in p.parents or REPORTS in p.parents))


def refuse_reason(tool, args, roots):
    """None when the call is allowed, otherwise the reason why it is not."""
    if tool.startswith("mcp__"):
        action = tool.split("__", 2)[-1]
        return None if READ_TOOL.match(tool) and not CHANGE_WORD.search(action) else "only tools that read are allowed"
    if tool in ("Read", "Grep", "Glob"):
        pattern = str(args.get("pattern", "")) if tool == "Glob" else ""
        if ".." in Path(pattern).parts or pattern.startswith(("/", "~")):
            return "give the folder in `path`, and a pattern inside it"
        return None if may_read(args.get("file_path") or args.get("path") or HERE, roots) else "outside the allowed folders"
    if tool in ("Write", "Edit", "MultiEdit"):
        return None if may_write(args.get("file_path", "")) else "only .md files in skills and reports, and holmes-settings.md, can be changed"
    if tool == "Bash":
        return refuse_command(str(args.get("command", "")).replace("\\\n", " ").strip(), roots)
    if tool in ("Agent", "Task", "TodoWrite", "ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet"):
        return None
    if tool == "AskUserQuestion":
        return "nobody is there to answer. Choose the best option and list it under Decisions I made"
    return "this tool is not needed here"


def only_saves(tool, args):
    """What Claude may still do when the time is up."""
    if tool in ("Write", "Edit", "MultiEdit"):
        return True
    if tool == "Read":
        return may_write(args.get("file_path", ""))
    return tool == "Bash" and str(args.get("command", "")).split()[0] in ("wc", "python3", "python", "py")


def refuse_command(command, roots):
    if re.search(r"[;&|`$<>\n\\]", command):
        return "run one simple command at a time, without pipes, redirects or variables"
    try:
        words = shlex.split(command)
    except ValueError:
        return "could not read the command"
    if not words:
        return "empty command"
    first, rest = words[0], words[1:]
    if first in ("python3", "python", "py"):
        return None if rest and resolve(rest[0]) == HERE / "consul_values.py" and update_is_safe(rest) else \
            "the only script allowed is consul_values.py, on files in this folder"
    if first == "git":
        if rest[:1] == ["-C"]:
            if len(rest) < 3 or not may_read(rest[1], roots):
                return "outside the allowed folders"
            rest = rest[2:]
        if not rest or rest[0] not in SAFE_GIT:
            return "only git commands that read are allowed"
        if any(w.startswith(("--output", "--ext-diff", "--textconv", "--open-files", "-O", "--no-index")) for w in rest):
            return "this git option is not allowed"
    elif first not in SAFE_COMMANDS:
        return "only these commands are allowed: git, python3 consul_values.py, " + ", ".join(sorted(SAFE_COMMANDS))
    elif first == "grep" and any(re.match(r"-[a-zA-Z]*[rR]|--(dereference-)?recursive|--directories", w) for w in rest):
        return "use the Grep tool to search in folders"
    for word in rest:
        value = word.split("=", 1)[-1]
        if (first != "git" or value.startswith(("/", "~")) or ".." in Path(value).parts) and \
                (Path(value).is_absolute() or value.startswith("~") or resolve(value).exists()) and not may_read(value, roots):
            return "outside the allowed folders"
    return None


def update_is_safe(words):
    """--update changes files, so it may only get files in the skills folder."""
    if not any(w.startswith("--u") for w in words):
        return True
    if any(w.startswith("--u") and w != "--update" for w in words):
        return False
    files = [w for w in words[words.index("--update") + 1:] if not w.startswith("--")]
    return all(".." not in Path(f).parts and SKILLS in resolve(f).parents for f in files)


def gate():
    """Claude Code calls this before every tool. When it fails, the tool is not allowed."""
    data = json.load(sys.stdin)
    roots = [Path(r) for r in json.loads(os.environ["HOLMES_READ_ROOTS"])]
    reason = refuse_reason(data.get("tool_name", ""), data.get("tool_input") or {}, roots)
    if not reason and time.time() > float(os.environ["HOLMES_DEADLINE"]) and \
            not only_saves(data.get("tool_name", ""), data.get("tool_input") or {}):
        reason = TIME_UP
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny" if reason else "allow",
        "permissionDecisionReason": reason or "allowed by document_all.py"}}))


# ------------------------------------------------------------------- which services

def read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def slug(name):
    return re.sub(r"[^a-z0-9.]+", "-", name.lower()).strip("-.")


def table_rows(text, first_column):
    """The rows of the table whose first column has this title."""
    rows, inside = [], False
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            inside = False
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if inside and not set(cells[0]) <= set("-: "):
            rows.append(cells)
        elif cells[0].lower() == first_column:
            inside = True
    return rows


HEBREW = re.compile("[\u0590-\u05ff\ufb1d-\ufb4f]")


def find_services():
    """({file name: name in the diagram}, skipped Hebrew names), in the order in which they appear."""
    section = re.search(r"^## Relationships\n(.*?)(?=^## |\Z)", read(SYSTEM), re.M | re.S)
    text = section.group(1) if section else read(HERE / "team-knowledge" / "system-diagram.md")
    names = [row[0] for row in table_rows(read(SETTINGS), "service")]
    for line in text.splitlines():
        if line.lstrip().startswith("-") and re.search(r"→|->", line):
            names += re.findall(r"`([^`]+)`", line)
    services, hebrew = {}, []
    for name in names:
        if HEBREW.search(name):
            if name not in hebrew:
                hebrew.append(name)
        elif slug(name) and "<" not in name:
            services.setdefault(slug(name), name)
    return services, hebrew


def local_folders():
    """Services and the Helm project can be local folders. Claude may read those too."""
    places = [row[1] for row in table_rows(read(SETTINGS), "service") if len(row) > 1]
    places += re.findall(r"^(?:Helm or deployment|Logstash) project:\s*(.+)$", read(SETTINGS), re.M)
    folders = []
    for place in places:
        place = re.sub(r"\s*\(.*\)$", "", place).strip().strip("`")
        if re.match(r"[~/.]|[A-Za-z]:[\\/]", place):
            folder = resolve(place)
            if folder.is_dir() and folder != HERE and folder not in HERE.parents:
                folders.append(folder)
    return folders


# ------------------------------------------------------------------- one Claude session

class StopRun(Exception):
    pass


def kill(process):
    """Stops Claude and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def run_claude(prompt, log, seconds, model, session=None):
    """Returns (kind, text, session). kind: ok, timeout, limit, login or error."""
    roots = [str(HERE)] + [str(f) for f in local_folders()]
    addresses = re.findall(r"https?://[^\s|`]+", " ".join(
        " ".join(row) for row in table_rows(read(SETTINGS), "environment")))
    env = dict(os.environ, HOLMES_READ_ROOTS=json.dumps(roots), CONSUL_ALLOWED_ADDRESSES=" ".join(addresses) or "none",
               CLAUDE_CODE_DISABLE_BACKGROUND_TASKS="1", HOLMES_DEADLINE=str(time.time() + seconds), PYTHONIOENCODING="utf-8")
    hook = '"%s" "%s" --gate' % (Path(sys.executable).as_posix(), Path(__file__).resolve().as_posix())
    settings = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": hook}]}]}}
    LOGS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        settings_file, prompt_file = Path(folder) / "settings.json", Path(folder) / "prompt.txt"
        settings_file.write_text(json.dumps(settings), encoding="utf-8")
        prompt_file.write_text(prompt, encoding="utf-8")
        command = [shutil.which("claude"), "-p", "--verbose", "--output-format", "stream-json",
                   "--permission-mode", "dontAsk", "--settings", str(settings_file)]
        if len(roots) > 1:
            command += ["--add-dir"] + roots[1:]
        if session:
            command += ["--resume", session]
        if model:
            command += ["--model", model]
        with open(prompt_file, "rb") as source, open(log, "wb") as output:
            process = subprocess.Popen(command, cwd=str(HERE), env=env, stdin=source, stdout=output,
                                       stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
            try:
                process.wait(timeout=seconds + GRACE)
                stopped = False
            except subprocess.TimeoutExpired:
                kill(process)
                stopped = True
            except BaseException:
                kill(process)
                raise
    result, other = None, ""
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            other = line.strip() or other
            continue
        if isinstance(event, dict):
            session = event.get("session_id") or session
            if event.get("type") == "result":
                result = event
    if stopped:
        return "timeout", "stopped, because it did not end in time", session
    if result is None:
        text = other or "Claude ended without an answer"
    else:
        text = str(result.get("result") or result.get("subtype") or "")
        if not result.get("is_error"):
            return "ok", text, session
    text = " ".join(text.split())[:300]
    return "limit" if LIMIT.search(text) else "login" if LOGIN.search(text) else "error", text, session


def run_patiently(prompt, file_name, args):
    """Like run_claude, but after the usage limit or an error it continues the same session."""
    waited = tries = attempt = 0
    left, session = args.minutes * 60, None
    while True:
        attempt += 1
        log = log_file(file_name + ("-%d" % attempt if attempt > 1 else ""))
        start = time.time()
        kind, text, known = run_claude(CONTINUE if session else prompt, log, left, args.model, session)
        if session and kind == "error" and re.search(r"no conversation|session.*not found", text, re.I):
            session = None  # cannot be continued, so start this service again
            continue
        session, left = known, max(left - (time.time() - start), 5 * 60)
        if kind == "login":
            raise StopRun("Claude could not log in: %s\nStart claude, log in, and run this again." % text)
        if kind == "limit":
            if waited >= LIMIT_WAIT_MAX:
                raise StopRun("The usage limit did not end after %d hours: %s" % (waited // 3600, text))
            say("    usage limit reached, waiting 30 minutes (%s)" % text[:120])
            time.sleep(LIMIT_WAIT)
            waited += LIMIT_WAIT
        elif kind == "error" and tries == 0:
            say("    error, continuing in 2 minutes (%s)" % text[:120])
            time.sleep(RETRY_WAIT)
            tries += 1
        else:
            return kind, text


def answer(text):
    """The last RESULT line of Claude."""
    found = re.findall(r"^[*`\s]*RESULT:\s*([A-Z_]+)[*`]*\s*(?:[-:–—]\s*)?(.*)$", text, re.M)
    if not found or found[-1][0] not in RESULTS:
        return "FAILED", "Claude ended without a RESULT line"
    return found[-1][0], found[-1][1].strip(" `*")


# ------------------------------------------------------------------- keeping the files safe

_before = {}


def remember_files(skill):
    _before.clear()
    paths = {SYSTEM, SETTINGS} | set(SKILLS.rglob("*.md"))
    _before.update({p: p.read_bytes() if p.is_file() else None for p in paths}, skill=skill)


def undo_files():
    """Put all files back as they were before this service. A new service file goes to reports."""
    skill = _before.get("skill")
    if skill is not None and skill.is_file() and skill not in _before:
        REPORTS.mkdir(exist_ok=True)
        os.replace(skill, REPORTS / ("%s-unfinished.md" % skill.stem))
    for path, content in _before.items():
        if path == "skill":
            continue
        if content is not None:
            path.write_bytes(content)
        elif path.is_file():
            path.unlink()


def lost_relationships():
    old = (_before.get(SYSTEM) or b"").decode("utf-8")
    section = re.search(r"^## Relationships\n(.*?)(?=^## |\Z)", old, re.M | re.S)
    now = set(read(SYSTEM).splitlines())
    return [line for line in (section.group(1).splitlines() if section else []) if line.strip() and line not in now]


def problems_now(skill):
    problems = (file_problems(skill) if skill.is_file() else []) + (file_problems(SYSTEM) if SYSTEM.is_file() else [])
    if lost_relationships():
        problems.append("relationships in system.md were changed: %s" % "; ".join(lost_relationships())[:200])
    return problems


def document(name, file_name, args):
    """Returns (result, words, stop). stop is the problem that ends the whole run, or None."""
    skill, report = SKILLS / "services" / (file_name + ".md"), REPORTS / (file_name + "-report.md")
    remember_files(skill)
    started, stop = time.time(), None
    more = MORE.format(slug=file_name) if skill.is_file() else ""
    prompt = PROMPT.format(name=name, slug=file_name, searches=args.searches, minutes="%g" % args.minutes, more=more)
    try:
        kind, text = run_patiently(prompt, file_name, args)
        result, words = answer(text) if kind == "ok" else ("FAILED", text)
    except (StopRun, KeyboardInterrupt) as problem:
        result, words, stop = "FAILED", "interrupted", problem
    if result in ("DONE", "DONE_CHECK_PROJECT") and not skill.is_file():
        result, words = "FAILED", "Claude said it was done, but there is no skills/services/%s.md" % file_name
    if result == "FAILED" and skill.is_file():
        result = "PARTIAL"  # everything it saved is kept
    if result in WITH_FILE or result == "FAILED":
        problems = problems_now(skill)
        if problems and result in ("PARTIAL", "FAILED"):
            undo_files()  # an interrupted session left a broken file
            result, words = "FAILED", "%s. Its files were broken (%s), so they were put back" % (words, "; ".join(problems))
        elif problems:
            words = "CORRECT FIRST: %s. %s" % ("; ".join(problems), words)
    else:
        undo_files()
    # Every service gets a report, also when Claude did not write one
    if not report.is_file() or report.stat().st_mtime < started - 2:
        REPORTS.mkdir(exist_ok=True)
        old = read(report)
        report.write_text("# %s: %s\n\n%s\n\nWritten by document_all.py on %s, because Claude wrote no report. The log is logs/%s.jsonl.\n%s" % (
            name, RESULTS[result], words, datetime.date.today(), file_name, "\n---\n\n" + old if old else ""), encoding="utf-8")
    return result, words, stop


def file_problems(path):
    from copy_to_holmes import check
    return ["%s: %s" % (path.name, p) for p in check(path, read(path))[1]]


# ------------------------------------------------------------------- the whole run

def say(text):
    print("%s  %s" % (datetime.datetime.now().strftime("%H:%M"), text), flush=True)


def save_summary(rows):
    REPORTS.mkdir(exist_ok=True)
    lines = ["# Results of document_all.py", "",
             "Every service has a report: `reports/SERVICE-NAME-report.md`. Check each file before you give it to Holmes.", "",
             "| Service | Result | Date | Minutes | Check first |", "|---|---|---|---|---|"]
    order = list(RESULTS.values())
    for row in sorted(rows.values(), key=lambda r: (order.index(r[1]) if r[1] in order else 99, r[0])):
        lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in row) + " |")
    lines += ["", "# Decisions Claude made", "",
              "Is one wrong? Start `claude` in this folder and write, for example: In reports/SERVICE-NAME-report.md, "
              "decision 2 is wrong. The right answer is ... Correct it in all files."]
    for file_name, row in sorted(rows.items()):
        found = re.search(r"^## Decisions I made[^\n]*\n(.*?)(?=^#{1,2} |\Z)", read(REPORTS / (file_name + "-report.md")), re.M | re.S)
        if found and found.group(1).strip():
            lines += ["", "## " + row[0], "", found.group(1).strip()]
    SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")


def stay_awake():
    """On a Mac the computer stays awake while this runs."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        return "Keep the computer connected to power and leave the lid open."
    return "Make sure that the computer does not go to sleep."


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--gate"]:
        return gate()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="only show which services are left")
    parser.add_argument("--limit", type=int, metavar="N", help="stop after N services")
    parser.add_argument("--only", nargs="+", metavar="SERVICE-NAME", help="only these services")
    parser.add_argument("--minutes", type=float, default=60, help="time for one service, before it must save and end (default: 60)")
    parser.add_argument("--searches", type=int, default=3, help="searches in GitLab for one project (default: 3)")
    parser.add_argument("--retry", action="store_true", help="also try again those that were not found")
    parser.add_argument("--model", help="the Claude model (default: the one you always use)")
    args = parser.parse_args()

    if sorted(SKILLS.glob("*/SKILL.md")):
        parser.error("skills has the old layout. Run /initialize-holmes in Claude first, which moves the files")
    services, hebrew = find_services()
    if not services:
        parser.error("no services found. Run /initialize-holmes diagram in Claude first")
    rows = {slug(r[0]): (r + [""] * 5)[:5] for r in table_rows(read(SUMMARY), "service")}
    wanted = {slug(n) for n in args.only or []}
    for unknown in sorted(wanted - set(services)):
        services[unknown] = unknown
    partial = {s for s, r in rows.items() if r[1] == RESULTS["PARTIAL"]}
    left = [(s, n) for s, n in services.items()
            if (s in partial or not (SKILLS / "services" / (s + ".md")).is_file()) and (not wanted or s in wanted)
            and (args.retry or s in wanted or s not in rows or rows[s][1] not in FINAL)]
    done = sum((SKILLS / "services" / (s + ".md")).is_file() for s in services)
    print("%d services: %d have a file, %d to do now." % (len(services), done, len(left)))
    if hebrew:
        print("Skipped, because the name is in Hebrew: " + ", ".join(hebrew))
    if args.limit:
        left = left[:args.limit]
    for _, name in left:
        print("  " + name)
    if args.list or not left:
        return 0
    if not shutil.which("claude"):
        parser.error("the command claude was not found")
    if not table_rows(read(SETTINGS), "environment"):
        print("\nNOTE: holmes-settings.md has no environments yet. Document one service yourself first, with "
              "/initialize-holmes service SERVICE-NAME.\nWithout it, Claude does not read Consul and leaves many questions open.")
    print("\n" + stay_awake())

    failed_in_a_row = 0
    try:
        say("testing Claude and GitLab")
        kind, text, _ = run_claude(CHECK_PROMPT.format(name=left[0][1]), log_file("connection-test"), 5 * 60, args.model)
        result, words = answer(text) if kind == "ok" else ("FAILED", text)
        if result != "DONE":
            raise StopRun("The test failed: %s\nStart claude, check /mcp, and run this again." % words)
        say("GitLab answers. You can leave now")
        for number, (file_name, name) in enumerate(left, 1):
            say("%d of %d: %s" % (number, len(left), name))
            start = time.time()
            result, words, stop = document(name, file_name, args)
            minutes = max(1, round((time.time() - start) / 60))
            rows[file_name] = [name, RESULTS[result], str(datetime.date.today()), minutes, words]
            save_summary(rows)
            say("    %s after %d min. %s" % (RESULTS[result], minutes, words))
            if stop:
                raise stop
            failed_in_a_row = failed_in_a_row + 1 if result == "FAILED" else 0
            if failed_in_a_row == 3:
                raise StopRun("Three services failed one after the other, so something general is wrong. See reports/all-services.md")
    except StopRun as problem:
        print("\nSTOPPED. %s" % problem)
        return 2
    except KeyboardInterrupt:
        print("\nSTOPPED by you. What was saved is kept. Run the same command to continue.")
        return 2
    print("\nFinished. Read reports/all-services.md first.")
    return 1 if any(rows[s][1] == RESULTS["FAILED"] for s, _ in left) else 0


def log_file(name):
    LOGS.mkdir(exist_ok=True)
    return LOGS / (name + ".jsonl")


if __name__ == "__main__":
    sys.exit(main())
