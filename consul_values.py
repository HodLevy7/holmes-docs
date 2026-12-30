#!/usr/bin/env python3
"""Read the Consul values that a service uses, in each environment, and follow references.

A value in Consul is plain text, a number, or JSON. JSON can point to another key:

    "TopicName": { "$type": "...ConsulExpression, ...", "ConsulKey": "Path/To/Key" }

This script follows every such reference until it reaches the final value.

Each environment has its own Consul address. The script never searches for an address:
give each environment with --env NAME ADDRESS, and the settings file of that environment.

From local files. --settings is the general file that all environments share:
    python3 consul_values.py --settings appsettings.json \\
        --env prod-a https://CONSUL-A:8501 appsettings.prod-a.json \\
        --env load https://CONSUL-LOAD:8501 appsettings.load.json

From keys, without the files. SETTING is the name of the setting that uses the key:
    python3 consul_values.py --env prod-a https://CONSUL-A:8501 --key SETTING=PATH/TO/KEY

Refresh the values in finished skills. No AI is needed for this:
    python3 consul_values.py --update "skills/**/*.md"
It takes the keys from the table under "## Values from Consul" in each file (in system.md:
"## Shared values"), and the environments with their addresses from system.md. It gets the
current values, and corrects the table and the places in the file that mention an old name or
address. Kafka brokers that are listed in system.md are shown by their name only.
Add --dry-run to see the changes without saving them.

If Consul needs a token, put it in the environment variable CONSUL_HTTP_TOKEN. If an
environment needs its own token, use CONSUL_HTTP_TOKEN_NAME, for example
CONSUL_HTTP_TOKEN_PROD_A for the environment prod-a.
The script only reads (GET). It hides values that look like passwords or tokens.
It needs Python 3.8 or newer and nothing else.

Exit code: 0 = everything was read, 1 = something needs a check, 2 = could not run.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

REFERENCE_FIELD = "consulkey"
TIMEOUT_SECONDS = 15

# ---------------------------------------------------------------- secrets

SECRET_WORDS = re.compile(
    r"password|passwd|passphrase|pwd|pass$|secret|token|credential"
    r"|(api|access|account|private|encryption|signing|shared|master)key"
)
# "TokenTopic" or "SecretName" contain a secret word, but are not secrets themselves
NOT_SECRET_ENDINGS = re.compile(
    r"(topics?|topicname|groups?|groupid|name|timeout|ttl|interval|expiration"
    r"|seconds|minutes|enabled|url|uri|host|address|endpoint|issuer|path)$"
)
SECRET_FOLDERS = {"secret", "secrets", "password", "passwords", "credential", "credentials"}


def is_secret_name(name):
    name = re.sub(r"[^a-z0-9]", "", str(name).lower())
    return bool(SECRET_WORDS.search(name)) and not NOT_SECRET_ENDINGS.search(name)


def is_secret_key(key):
    parts = key.split("/")
    return is_secret_name(parts[-1]) or any(p.lower() in SECRET_FOLDERS for p in parts[:-1])


def hide_secrets_in_text(text):
    """Hide passwords inside a longer value, such as a connection string."""
    if "PRIVATE KEY-----" in text:
        return "[hidden]"
    text = re.sub(r"://[^/\s:@]*:\S*@", "://[hidden]@", text)
    text = re.sub(r"://[^/\s@]+@", "://[hidden]@", text)
    text = re.sub(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*", "[hidden]", text)
    text = re.sub(r"(?i)\b(bearer|basic)\s+[\w+/=.~-]{8,}", r"\1 [hidden]", text)
    if "://" in text:
        until = r"[^&;\s]+"
    elif ";" in text:
        until = r"[^;]+"
    elif "," in text:
        until = r"[^,]+"
    else:
        until = r"[^\n]+"
    return re.sub(
        r"(?i)([\w.-]*(?:password|passwd|pwd|passphrase|secret|token"
        r"|(?:api|access|account|private|shared)[-_ ]?key)[\"']?\s*[=:]\s*)"
        r"(\"[^\"]*\"|'[^']*'|" + until + ")",
        r"\1[hidden]", text)


# ------------------------------------------------------------------- JSON

def parse_json(text):
    """Parse JSON. Also accepts comments and trailing commas, as .NET does."""
    try:
        return json.loads(text)
    except ValueError:
        string = r'("(?:\\.|[^"\\])*")'
        text = re.sub(string + r"|//[^\n]*|/\*.*?\*/", lambda m: m.group(1) or " ", text, flags=re.S)
        text = re.sub(string + r"|,(?=\s*[}\]])", lambda m: m.group(1) or "", text)
        return json.loads(text)


def field(node, wanted):
    """The name of a field as it is written in the JSON, ignoring upper and lower case."""
    return next((name for name in node if name.lower() == wanted), None)


def merge(base, extra):
    """Put the settings of the environment on top of the general ones, as .NET does."""
    if isinstance(base, dict) and isinstance(extra, dict):
        result = dict(base)
        for name, value in extra.items():
            old = field(result, name.lower())
            if old is None:
                result[name] = value
            else:
                result[old] = merge(result[old], value)
        return result
    if isinstance(base, list) and isinstance(extra, list):
        return [merge(a, b) for a, b in zip(base, extra)] + base[len(extra):] + extra[len(base):]
    return extra


def load_settings(files):
    settings = {}
    for name in files:
        try:
            with open(name, encoding="utf-8-sig") as file:
                content = parse_json(file.read())
        except OSError as error:
            stop("Cannot open %s: %s" % (name, error.strerror))
        except ValueError as error:
            stop("%s is not valid JSON: %s" % (name, error))
        if not isinstance(content, dict):
            stop("%s does not contain a JSON object" % name)
        settings = merge(settings, content)
    return settings


# --------------------------------------------------------- Consul address

def check_host(address):
    """The address is used as it was given. The script never searches for it or completes it."""
    address = address.strip()
    if "@" in address:
        stop("Remove the user name and password from the Consul address. Use CONSUL_HTTP_TOKEN")
    if not re.fullmatch(r"https?://[\w.-]+(:\d+)?(/[^\s?#]*)?", address, re.I):
        stop("%s is not a full Consul address. Write it like https://CONSUL-HOST:8501" % address)
    # document_all.py runs without a person, so it allows only the addresses in holmes-settings.md
    allowed = os.environ.get("CONSUL_ALLOWED_ADDRESSES", "").split()
    if allowed and address.rstrip("/") not in [a.rstrip("/") for a in allowed]:
        stop("%s is not in holmes-settings.md, so it is not used without a person" % address)
    return re.sub(r"/(v1(/kv)?|ui)$", "", address.rstrip("/"))


# ----------------------------------------------------------------- Consul

class KeyProblem(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # a redirect could send the token to another server


def token_for(environment):
    """The variable that holds the token of this environment, and the token itself."""
    own = "CONSUL_HTTP_TOKEN_" + re.sub(r"[^A-Z0-9]", "_", environment.upper())
    name = own if os.environ.get(own, "").strip() else "CONSUL_HTTP_TOKEN"
    return name, os.environ.get(name, "").strip()


class Consul:
    def __init__(self, environment, host):
        self.host, self.known = check_host(host), {}
        self.token_name, self.token = token_for(environment)
        self.down = None  # why this Consul cannot be used at all
        self.opener = urllib.request.build_opener(NoRedirect)

    def read(self, key):
        if self.down:
            raise KeyProblem(self.down)
        if key not in self.known:
            try:
                self.known[key] = self.request(key)
            except KeyProblem as problem:
                self.known[key] = problem
        if isinstance(self.known[key], KeyProblem):
            raise self.known[key]
        return self.known[key]

    def request(self, key):
        url = "%s/v1/kv/%s?raw" % (self.host, urllib.parse.quote(key, safe="/"))
        request = urllib.request.Request(url, method="GET")
        if self.token:
            request.add_header("X-Consul-Token", self.token)
        try:
            with self.opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8-sig")
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise KeyProblem("not found in Consul" + (", or the token may not see it" if self.token else ""))
            if error.code in (401, 403):
                raise KeyProblem("no permission. " + (
                    "The token in %s may not read this key" if self.token
                    else "%s is not set") % self.token_name)
            if 300 <= error.code < 400:
                self.down = "%s redirects to another address. Use the final address" % self.host
                raise KeyProblem(self.down)
            raise KeyProblem("Consul answered with error %s" % error.code)
        except UnicodeDecodeError:
            raise KeyProblem("the value is not text")
        except (OSError, ValueError) as error:
            self.down = "Cannot reach Consul at %s: %s" % (self.host, getattr(error, "reason", error))
            raise KeyProblem(self.down)


# -------------------------------------------------------- following the keys

class Resolver:
    def __init__(self, consul):
        self.consul = consul
        self.values, self.hidden, self.problems = [], [], []
        self.map_keys = {}  # for hidden values and problems
        self.root = ""  # the setting that holds the first reference of the chain

    def names(self):
        """Every setting with a result, in the order of the settings file."""
        problems = [item for item in self.problems if not item[2].startswith("note:")]
        return [item[0] for item in self.values + self.hidden + problems]

    def map_key(self, setting, chain):
        """How to find a value again: first key, and the field inside its JSON if there is one."""
        inside = setting[len(self.root) + 1:]
        return chain[0] + ("#" + inside if inside else "")

    def problem(self, item):
        self.problems.append(item)
        self.remember(item)

    def hide(self, item):
        self.hidden.append(item)
        self.remember(item)

    def remember(self, item):
        if item[1]:
            self.map_keys[item[0]] = self.map_key(item[0], item[1])

    def follow(self, setting, key, chain):
        """Read a key, and everything that its value refers to."""
        if not isinstance(key, str) or not key.strip("/ "):
            self.problem((setting, chain, "ConsulKey is empty or not text"))
            return
        key = key.strip().lstrip("/")
        if not chain:
            self.root = setting
        repeated = key in chain
        chain = chain + [key]
        if repeated:
            self.problem((setting, chain, "the keys refer to each other in a circle"))
        elif is_secret_key(key) or is_secret_name(setting.split(":")[-1]):
            self.hide((setting, chain))
        else:
            try:
                self.text(setting, self.consul.read(key), chain)
            except KeyProblem as problem:
                self.problem((setting, chain, str(problem)))

    def text(self, setting, text, chain):
        """A value as text: either JSON, or the final value."""
        start = text.strip()[:1]
        if start and start in '{["':
            try:
                parsed = parse_json(text)
            except ValueError:
                if start == "{":
                    self.problem((setting, chain, "looks like JSON, but is not valid. Value not shown"))
                    return
            else:
                if isinstance(parsed, str):
                    self.final(setting, parsed, chain)
                else:
                    self.walk(setting, parsed, chain)
                return
        self.final(setting, text.strip(), chain)

    def walk(self, setting, node, chain):
        """Go through JSON. An empty chain means: this is the settings file itself."""
        if isinstance(node, dict):
            reference = field(node, REFERENCE_FIELD)
            if reference:
                others = [n for n in node if n != reference and n.lower() != "$type"]
                if others:
                    self.problem((setting, chain + [str(node[reference])],
                                          "note: the reference also has the fields %s, which this script ignores"
                                          % ", ".join(others)))
                self.follow(setting, node[reference], chain)
                return
            children = [(n, v) for n, v in node.items() if n.lower() != "$type"]
        elif isinstance(node, list) and chain and node and all(map(is_plain, node)):
            # a simple list, such as Kafka brokers, is one value
            self.final(setting, ", ".join(n if isinstance(n, str) else json.dumps(n) for n in node), chain)
            return
        elif isinstance(node, list):
            children = list(enumerate(node))
        elif isinstance(node, str) and chain and node.strip()[:1] in ("{", "["):
            self.text(setting, node, chain)
            return
        else:
            self.final(setting, node, chain)
            return
        if not children:
            self.final(setting, "{}" if isinstance(node, dict) else "[]", chain)
        for name, value in children:
            # .NET writes a list with a type as {"$type": ..., "$values": [...]}
            path = setting if name == "$values" else "%s:%s" % (setting, name) if setting else str(name)
            if not is_secret_name(name):
                self.walk(path, value, chain)
            elif chain or contains_reference(value):
                reference = field(value, REFERENCE_FIELD) if isinstance(value, dict) else None
                if not chain:
                    self.root = path
                self.hide((path, chain + [str(value[reference])] if reference else chain))

    def final(self, setting, value, chain):
        if not chain:
            return  # a normal value in the settings file, not from Consul
        text = value if isinstance(value, str) else json.dumps(value)
        text = hide_secrets_in_text(text)
        if not text:
            text = "(empty)"
        elif "\n" in text:
            text = json.dumps(text, ensure_ascii=False)
        self.values.append((setting, chain, text, self.map_key(setting, chain)))


def is_plain(node):
    return not isinstance(node, (dict, list)) and not (isinstance(node, str) and node.strip()[:1] in ("{", "["))


def contains_reference(node):
    if isinstance(node, dict):
        return bool(field(node, REFERENCE_FIELD)) or any(map(contains_reference, node.values()))
    return isinstance(node, list) and any(map(contains_reference, node))


# -------------------------------------------------- updating a finished skill

SECTION, SHARED_SECTION = "## Values from Consul", "## Shared values"
FOR_HOLMES = ("Before you use a value, find out which environment the incident is in. Never use a value of "
              "another environment. If you cannot tell, ask, or show the values of each production environment.")
NOT_READ, SECRET, NOT_USED = "(not read)", "(secret)", "(not used)"
SPECIAL = ("", NOT_READ, SECRET, NOT_USED, "(empty)")
SAME = "A value without a name in brackets is the same in all environments of its column."
SEE_SYSTEM = ("The environments are in the `system` skill. Find out which one the incident is in, and never "
              "use a value of another environment. " + SAME)
SHARED_KAFKA = "shared Kafka `%s`"
# One value in a cell that holds several: `value` (prod-a, prod-b)
ONE_OF_SEVERAL = r"(`[^`]*`|shared Kafka `[^`]*`|\([a-z ]+\)) \(([^()]+)\)"


def cells(line):
    """The cells of a table row, without the backticks around them."""
    line = re.sub(r"^\||(?<!\\)\|$", "", line.strip())
    parts = re.split(r"(?<!\\)\|", line)
    parts = [p.strip().replace("\\|", "|") for p in parts]
    return [p[1:-1] if len(p) > 1 and p[0] == p[-1] == "`" else p for p in parts]


def code(text):
    if text in SPECIAL or is_shared_kafka(text):
        return text
    return "`%s`" % text.replace("|", "\\|")


def is_shared_kafka(text):
    return bool(re.fullmatch(SHARED_KAFKA % "[^`]*", text))


def hosts(text):
    return frozenset(host.lower() for host in re.split(r"[,;\s]+", text) if host)


def read_cell(text, names):
    """{environment: value} of one cell. Its column can hold several environments."""
    if len(names) > 1 and re.fullmatch("%s(, %s)*" % (ONE_OF_SEVERAL, ONE_OF_SEVERAL), text):
        found = {}
        for value, where in re.findall(ONE_OF_SEVERAL, text):
            for name in where.split(", "):
                found[name.lower()] = value[1:-1] if value[0] == "`" else value
        return {name: found.get(name, "") for name in names}
    return {name: text for name in names}


def write_cell(values, names):
    groups = {}
    for name in names:
        groups.setdefault(values[name], []).append(name)
    if len(groups) == 1:
        return code(values[names[0]])
    return ", ".join("%s (%s)" % (code(value) or NOT_READ, ", ".join(where)) for value, where in groups.items())


def as_word(text):
    """Finds a value only when it is not a part of a longer name."""
    return r"(?<![\w./-])" + re.escape(text) + r"(?![\w-]|\.\w)"


def is_number_like(text):
    return len(text) < 3 or bool(re.fullmatch(r"[\d.,:%+-]+|true|false|null", text, re.I))


class SkillFile:
    def __init__(self, name):
        with open(name, encoding="utf-8", newline="") as file:
            text = file.read()
        self.name = name
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self.lines = text.replace("\r\n", "\n").split("\n")
        self.start = next((i for i, line in enumerate(self.lines)
                           if line.strip() in (SECTION, SHARED_SECTION)), None)
        self.end = self.start
        if self.start is not None:
            self.end = next((i for i in range(self.start + 1, len(self.lines))
                             if self.lines[i].startswith("## ")), len(self.lines))
        self.own_environments, self.environment_table, self.columns, self.raw_rows = {}, [], [], []
        self.environments, self.rows = {}, []
        self.read_tables()

    def read_tables(self):
        """Reads the table of environments, anywhere in the file, and the table of keys."""
        tables = []
        for number, line in enumerate(self.lines):
            if line.strip().startswith("|"):
                if not number or not self.lines[number - 1].strip().startswith("|"):
                    tables.append((number, []))
                tables[-1][1].append(line)
        for number, table in tables:
            inside = self.start is not None and self.start < number < self.end
            head = [name.lower() for name in cells(table[0])]
            rows = [cells(line) for line in table[2:]]
            rows = [row + [""] * (len(head) - len(row)) for row in rows]
            if "environment" in head and "consul address" in head and not self.own_environments:
                self.environment_table = table if inside else []
                for row in rows:
                    kind = row[head.index("type")] if "type" in head else "production"
                    self.own_environments[row[head.index("environment")]] = (
                        row[head.index("consul address")], "prod" in kind.lower())
            elif inside and head[:2] == ["setting", "consul key"]:
                self.columns = [[n.strip() for n in name.split(",")] for name in cells(table[0])[2:]]
                self.raw_rows += rows

    def use(self, system):
        """Fills self.environments {name: (address, is production)} and self.rows
        [(setting, key, {environment: value})]. A new environment gets an empty value."""
        self.environments = dict(self.own_environments)
        if system and system is not self:
            shared = {name.lower(): (name, item) for name, item in system.own_environments.items()}
            named = [name for column in self.columns for name in column if name]
            if not named and not self.environments:
                named = [name for name, (address, _) in system.own_environments.items() if "://" in address]
            own = {name.lower() for name in self.environments}
            for name in named:
                if name.lower() in shared and name.lower() not in own:
                    self.environments[shared[name.lower()][0]] = shared[name.lower()][1]
                elif name.lower() not in own and not self.own_environments:
                    self.environments[name] = ("", True)
        for row in self.raw_rows:
            old = {}
            for column, text in zip(self.columns, row[2:]):
                old.update(read_cell(text, [name.lower() for name in column]))
            self.rows.append((row[0], row[1], {n: old.get(n.lower(), "") for n in self.environments}))

    def shared_kafka(self):
        """{environment: {hosts: name}} from the rows "Kafka NAME brokers"."""
        found = {}
        for setting, _, values in self.rows:
            match = re.fullmatch(r"kafka (.+) brokers", setting, re.I)
            for environment, value in values.items() if match else ():
                if value not in SPECIAL:
                    found.setdefault(environment.lower(), {})[hosts(value)] = match.group(1)
        return found

    def column_groups(self):
        """Production environments share a column, and so do the others."""
        groups = [[n for n, (_, production) in self.environments.items() if production == kind]
                  for kind in (True, False)]
        return [group for group in groups if group]

    def save(self):
        with open(self.name, "w", encoding="utf-8", newline="") as file:
            file.write(self.newline.join(self.lines))


def read_row(consul, setting, map_key):
    """The current (value, problem) of one row in one environment."""
    key, _, inside = map_key.partition("#")
    root = setting[:-len(inside) - 1] if inside and setting.endswith(":" + inside) else setting
    wanted = root + ":" + inside if inside else root
    resolver = Resolver(consul)
    resolver.follow(root, key, [])
    for name, chain, text, _ in resolver.values:
        if name == wanted:
            return text, None
    for name, chain in resolver.hidden:
        if (wanted + ":").startswith(name + ":"):
            return SECRET, None
    for name, chain, problem in resolver.problems:
        if (wanted + ":").startswith(name + ":") and not problem.startswith("note:"):
            if len(chain) > 1:  # name the key that really has the problem, not only the first one
                problem = "%s: %s" % (chain[-1], problem)
            return None, problem
    if any(name.startswith(wanted + ":") for name, _, _, _ in resolver.values):
        return None, "this key now holds several values. Each one needs its own row"
    return None, "the field %s is no longer in this key" % inside


def correct_text(skill, changes, rows):
    """Corrects old values outside the table, and returns warnings for what it cannot judge.

    A value is replaced only when it is clear what the new one is: no environment still uses
    the old value, and all environments that used it changed to the same new value.
    """
    warnings = []
    real = [c for c in changes if c[2] not in SPECIAL and c[3] not in SPECIAL and not is_number_like(c[2])
            and not is_shared_kafka(c[2]) and not is_shared_kafka(c[3])]
    in_use = {(setting, value) for setting, _, values in rows for value in values.values()}
    in_use_anywhere = {value for _, value in in_use}
    for number, line in enumerate(skill.lines):
        if skill.start <= number < skill.end:
            continue
        swap = {}
        for setting, _, old, new in real:
            # A name such as "orders-worker" can also be a deployment, so replace it only next to
            # its setting. Names with . : or / (topics, addresses) are clear enough everywhere.
            if re.search(as_word(setting), line) and (setting, old) not in in_use:
                targets = {c[3] for c in real if c[0] == setting and c[2] == old}
            elif re.search(r"[.:/]", old) and old not in in_use_anywhere:
                targets = {c[3] for c in real if c[2] == old}
            else:
                continue
            if len(targets) == 1 and swap.get(old, new) == new:
                swap[old] = new
        if swap:
            longest_first = sorted(swap, key=len, reverse=True)
            line = re.sub("|".join(map(as_word, longest_first)), lambda m: swap[m.group(0)], line)
            skill.lines[number] = line
        for setting, environment, old, new in real:
            production = skill.environments[environment][1]
            left = re.search(as_word(old), line.replace(new, "")) if old in new else old in line
            if left and (production or (setting, old) not in in_use):
                warnings.append("line %d may still have the old value %s of %s in %s: %s"
                                % (number + 1, old, setting, environment, line.strip()[:120]))

    outside = [(number + 1, line) for number, line in enumerate(skill.lines)
               if not skill.start <= number < skill.end]
    for setting, environment, old, new in changes:
        if old not in SPECIAL and (is_shared_kafka(old) or is_shared_kafka(new)):
            places = [str(number) for number, line in outside if old in line]
            if places:
                warnings.append("%s is now %s in %s, but the text still has %s. Line %s"
                                % (setting, new, environment, old, ", ".join(places)))

    # The script cannot judge what a new number means, or a value that was missing before
    for setting, environment, old, new in changes:
        if old == NOT_READ or (old and old not in SPECIAL and is_number_like(old)):
            places = [str(number + 1) for number, line in enumerate(skill.lines)
                      if not skill.start <= number < skill.end and re.search(as_word(setting), line)]
            if places:
                warnings.append("%s changed in %s from %s to %s. Is the text still right? Line %s"
                                % (setting, environment, old, new, ", ".join(places)))
    return warnings


def join_lists(skill, clients):
    """Older skills have one row for each item of a list, such as Brokers:0 and Brokers:1."""
    rows, joined = [], {}
    for setting, map_key, values in skill.rows:
        item = re.fullmatch(r"(.+):(\d+)", setting)
        end = item and re.search(r"[#:]%s$" % item.group(2), map_key)
        root = (item.group(1), map_key[:end.start()]) if end else None
        if root and root not in joined:
            readable = [c for c in clients.values() if not c.down and not read_row(c, *root)[1]]
            joined[root] = {name: [] for name in values} if readable else None
            if readable:
                rows.append((root[0], root[1], joined[root]))
        if root and joined[root] is not None:
            for name, value in values.items():
                if value not in SPECIAL:
                    joined[root][name].append(value)
        else:
            rows.append((setting, map_key, values))
    skill.rows = [(setting, key, {n: ", ".join(v) if isinstance(v, list) else v for n, v in values.items()})
                  for setting, key, values in rows]


def update_skill(skill, clients, dry_run, shared_kafka=None):
    """Returns (changes, warnings). A change is (setting, environment, old value, new value)."""
    join_lists(skill, clients)
    changes, warnings, unread, new_rows = [], [], {}, []
    for setting, map_key, values in skill.rows:
        new_values = {}
        for environment, old in values.items():
            new_values[environment] = old
            if old == NOT_USED or map_key.lower() in ("", "none"):
                continue  # "none": a shared value that is not in Consul
            if environment not in clients:
                continue
            client = clients[environment]
            value, problem = read_row(client, setting, map_key)
            if problem:
                new_values[environment] = old or NOT_READ
                unread.setdefault(environment, []).append(setting)
                if not client.down:
                    kept = "" if old in ("", NOT_READ) else " The old value was kept."
                    warnings.append("%s in %s: %s.%s (Consul key: %s)"
                                    % (setting, environment, problem, kept, map_key))
                continue
            known = (shared_kafka or {}).get(environment.lower(), {}).get(hosts(value))
            if known:
                value = SHARED_KAFKA % known
            if value != old:
                changes.append((setting, environment, old, value))
                new_values[environment] = value
        new_rows.append((setting, map_key, new_values))
    for environment in unread:
        if clients[environment].down:
            warnings.insert(0, "%s: nothing was read, old values were kept. %s"
                            % (environment, clients[environment].down))
    warnings += correct_text(skill, changes, new_rows)

    today = datetime.date.today().isoformat()
    groups = skill.column_groups()
    title = skill.lines[skill.start].strip()
    if title == SHARED_SECTION:
        intro = "Used by several services. " + SAME
    elif skill.environment_table:
        intro = FOR_HOLMES + (" " + SAME if any(len(group) > 1 for group in groups) else "")
    else:
        intro = SEE_SYSTEM
    section = [title, intro, "", "Last change read on %s." % today]
    for environment, settings in unread.items():
        what = "everything" if clients[environment].down else ", ".join(map(code, settings))
        section.append("Could not be read then in `%s`: %s." % (environment, what))
    section += [""] + (skill.environment_table + [""] if skill.environment_table else [])
    section += ["| Setting | Consul key | %s |" % " | ".join(", ".join(group) for group in groups),
                "|---" * (len(groups) + 2) + "|"]
    section += ["| %s |" % " | ".join([code(setting), key if key.lower() == "none" else code(key)]
                                      + [write_cell(values, group) for group in groups])
                for setting, key, values in new_rows] + [""]
    skill.rows = new_rows
    without_date = lambda lines: [re.sub(r"read on \d{4}-\d\d-\d\d", "", line) for line in lines]
    old_section = skill.lines[skill.start:skill.end]
    if changes or without_date(old_section) != without_date(section):
        skill.lines[skill.start:skill.end] = section
        if changes and skill.lines[0].strip() == "---":
            for number in range(1, skill.start):
                if skill.lines[number].startswith("last_updated:"):
                    skill.lines[number] = "last_updated: " + today
                    break
        if not dry_run:
            skill.save()
    return changes, warnings


def system_file(name):
    """The system.md that belongs to a skill: in its own folder or in the one above."""
    folder = os.path.dirname(os.path.abspath(name))
    for place in (folder, os.path.dirname(folder)):
        path = os.path.join(place, "system.md")
        if os.path.isfile(path):
            return path
    return None


def update_files(patterns, dry_run):
    names = sorted({name for p in patterns for name in (glob.glob(p, recursive=True) or [p])})
    skills = {}

    def load(name):
        path = os.path.realpath(name)
        if path not in skills:
            try:
                skills[path] = SkillFile(name)
            except OSError as error:
                stop("Cannot open %s: %s" % (name, error.strerror))
        return skills[path]

    wanted, system_of = [], {}
    for name in names:
        skill, path = load(name), system_file(name)
        system_of[skill] = load(os.path.relpath(path)) if path else None
        wanted.append(skill)
    # The system files come first, because the others use their environments and Kafka names
    systems = list(dict.fromkeys(system for system in system_of.values() if system))
    known, all_old, failed = {}, [], False
    for skill in systems + [skill for skill in wanted if skill not in systems]:
        system = system_of.get(skill) or skill
        skill.use(system)
        if skill.start is None:
            continue
        # An environment can be without Consul: then its address is "none" and its values stay as they are
        missing = [n for n, (address, _) in skill.environments.items()
                   if address.lower() != "none" and ("://" not in address or "<" in address)]
        if missing or not skill.environments:
            print("%s\n  PROBLEM no Consul address %s. Add it to the table of environments in %s"
                  % (skill.name, "for " + ", ".join(missing) if missing else "in the file", system.name))
            failed = True
            continue
        clients = {}
        for environment, (address, _) in skill.environments.items():
            if address.lower() != "none":
                if (environment, address) not in known:
                    known[environment, address] = Consul(environment, address)
                clients[environment] = known[environment, address]
        changes, warnings = update_skill(skill, clients, dry_run,
                                         system.shared_kafka() if system is not skill else None)
        print("%s: %d of %d values changed" % (skill.name, len(changes), len(skill.rows) * len(skill.environments)))
        for setting, environment, old, new in changes:
            print("  CHANGED %s in %s: %s -> %s" % (setting, environment, old or "(new)", new))
        for warning in warnings:
            print("  CHECK   " + warning)
        failed = failed or bool(warnings)
        for setting, environment, old, _ in changes:
            if skill.environments[environment][1] and old not in SPECIAL and not is_shared_kafka(old):
                all_old.append((setting, old, skill))
    for skill in [s for s in skills.values() if s in wanted]:
        text = "\n".join(line for number, line in enumerate(skill.lines)
                         if skill.start is None or not skill.start <= number < skill.end)
        for setting, old in dict.fromkeys((setting, old) for setting, old, origin in all_old
                                          if origin is not skill and (skill.start is None or origin in systems)):
            if len(old) > 3 and re.search(r"[.:/-]", old) and re.search(as_word(old), text):
                print("%s\n  CHECK   still mentions the old value %s of %s. It needs its own update"
                      % (skill.name, old, setting))
                failed = True
    if dry_run:
        print("Nothing was saved, because of --dry-run")
    sys.exit(1 if failed else 0)


# ---------------------------------------------------------------- the output

def stop(message):
    print("ERROR: " + message, file=sys.stderr)
    sys.exit(2)


def above(setting, names):
    """The first of these names that is the setting itself or a level above it."""
    return next((name for name in names if (setting + ":").startswith(name + ":")), None)


def describe(setting, resolver):
    """What one environment has for a setting: (kind, text, chain, map key)."""
    for name, chain, text, map_key in resolver.values:
        if name == setting:
            return "value", "= " + text, chain, map_key
    for name, chain in resolver.hidden:
        if name == setting:
            return "hidden", SECRET, chain, resolver.map_keys.get(name)
    real = [p for p in resolver.problems if not p[2].startswith("note:")]
    for name, chain, problem in real:
        if name == setting:
            return "problem", "PROBLEM: " + problem, chain, resolver.map_keys.get(name)
    higher = above(setting, [p[0] for p in real])
    if higher:
        return "missing", "not read, see %s" % higher, None, None
    if above(setting, [h[0] for h in resolver.hidden]):
        return "missing", SECRET, None, None
    if any(name.startswith(setting + ":") for name in resolver.names()):
        return "missing", "has several values, see %s:..." % setting, None, None
    return "missing", "does not exist here", None, None


def show(setting, found):
    """One setting: environments with the same value share a line."""
    print(setting)
    groups = {}
    for environment, (_, text, chain, map_key) in found.items():
        groups.setdefault(text, []).append(environment)
    for text, environments in groups.items():
        print("    %s %s" % (", ".join(environments), text))
    for label, position in (("Consul key", 2), ("For the map", 3)):
        lines = {}
        for environment, item in found.items():
            if item[position]:
                text = " -> ".join(item[position]) if position == 2 else item[position]
                lines.setdefault(text, []).append(environment)
        for text, environments in lines.items():
            only = " in " + ", ".join(environments) if len(lines) > 1 else ""
            print("    %s%s: %s" % (label, only, text))


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", nargs="+", action="append", metavar=("NAME ADDRESS", "FILE"), default=[],
                        help="an environment: its name, its full Consul address, and its settings "
                             "file; repeat for each environment")
    parser.add_argument("--settings", nargs="+", metavar="FILE", default=[],
                        help="general appsettings files, shared by all environments")
    parser.add_argument("--key", action="append", metavar="SETTING=KEY", default=[],
                        help="read this key instead of the keys in the settings files; can be repeated")
    parser.add_argument("--only", metavar="WORD",
                        help="show only the settings and keys that contain this word, for example kafka")
    parser.add_argument("--update", nargs="+", metavar="FILE.md",
                        help="refresh the values in these finished skills")
    parser.add_argument("--dry-run", action="store_true", help="with --update: save nothing")
    args = parser.parse_args()
    if args.update:
        update_files(args.update, args.dry_run)
    if not args.env or any(len(item) < 2 for item in args.env):
        parser.error("give each environment with --env NAME ADDRESS [FILE]")
    if len({item[0].lower() for item in args.env}) < len(args.env):
        parser.error("each environment needs its own name")
    if not args.key and not args.settings and any(len(item) < 3 for item in args.env):
        parser.error("give the settings files, or --key")

    # Check all addresses and files before the first request
    plans = [(item[0], Consul(item[0], item[1]), load_settings(args.settings + item[2:])) for item in args.env]
    resolvers, down = {}, []
    print("ENVIRONMENTS (%d)" % len(plans))
    for environment, consul, settings in plans:
        resolver = Resolver(consul)
        if args.key:
            for item in args.key:
                setting, equals, key = item.partition("=")
                resolver.follow(setting.strip(), key if equals else setting, [])
        else:
            resolver.walk("", settings, [])
        print("%s: %s" % (environment, consul.down and "NOT READ. " + consul.down or consul.host))
        if consul.down:
            down.append(environment)
        else:
            resolvers[environment] = resolver
    if not resolvers:
        sys.exit(2)

    sections = {"SAME IN ALL ENVIRONMENTS": [], "DIFFERENT": [], "HIDDEN, looks like a secret": [], "PROBLEMS": []}
    titles = list(sections)
    not_shown = 0
    for setting in dict.fromkeys(name for resolver in resolvers.values() for name in resolver.names()):
        found = {environment: describe(setting, resolver) for environment, resolver in resolvers.items()}
        kinds = {item[0] for item in found.values()}
        words = " ".join([setting] + [key for item in found.values() for key in item[2] or []])
        if args.only and args.only.lower() not in words.lower():
            not_shown += 1
        elif "problem" in kinds:
            sections[titles[3]].append((setting, found))
        elif "value" not in kinds:
            sections[titles[2]].append((setting, found))
        elif len({item[1] for item in found.values()}) == 1:
            sections[titles[0]].append((setting, found))
        else:
            sections[titles[1]].append((setting, found))
    for title, items in sections.items():
        print("\n%s (%d)" % (title, len(items)))
        for setting, found in items:
            show(setting, found)
    notes = [(environment, problem) for environment, resolver in resolvers.items()
             for problem in resolver.problems if problem[2].startswith("note:")]
    if notes:
        print("\nNOTES (%d)" % len(notes))
        for environment, (setting, _, problem) in notes:
            print("%s in %s: %s" % (setting, environment, problem[6:]))
    if args.only:
        print("\nNot shown because of --only: %d" % not_shown)
    sys.exit(1 if down or sections["PROBLEMS"] or notes else 0)


if __name__ == "__main__":
    main()
