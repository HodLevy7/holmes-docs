#!/usr/bin/env python3
"""Copy the finished files to the Holmes repo, in the layout that Holmes can load.

    python3 copy_to_holmes.py YOUR-HOLMES-REPO

Here every file has the name of its service. Holmes loads only files that are called SKILL.md,
each in its own folder. So this script copies:

    skills/services/orders.md   ->   YOUR-HOLMES-REPO/skills/orders/SKILL.md
    skills/system.md            ->   YOUR-HOLMES-REPO/skills/system/SKILL.md
    skills/system-map.md        ->   YOUR-HOLMES-REPO/skills/system-map/SKILL.md

It checks the top of each file first, and does not copy a file that Holmes could not load.
It never deletes anything, and it does not commit or push. Add --dry-run to only see what it would do.
It needs Python 3.8 or newer and nothing else.

Exit code: 0 = all files are fine, 1 = some files were not copied, 2 = could not run.
"""
import argparse
import re
import sys
from pathlib import Path

MAX_DESCRIPTION = 200


def check(path, text):
    """Returns (name, problems) of one file."""
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0].strip() != "---" or "---" not in [line.strip() for line in lines[1:]]:
        return path.stem, ["the top of the file must start and end with a line ---"]
    top = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        name, colon, value = line.partition(":")
        if colon and re.fullmatch(r"\w+", name):
            top[name] = value.strip()
        elif line.strip() and not line.startswith("#"):
            top["more"] = line.strip()
    name, description, problems = top.get("name", ""), top.get("description", ""), []
    if name != path.stem:
        problems.append("the name is '%s', but it must be the same as the file name: %s" % (name, path.stem))
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", path.stem):
        problems.append("the file name can have only lowercase letters, numbers, - and .")
    if not description:
        problems.append("the description is empty. Holmes ignores a file without a description")
    if "more" in top:
        problems.append("the description must be on one line. This line does not belong here: " + top["more"][:60])
    if ":" in description or " #" in description:
        problems.append("the description must not contain : or #")
    if description and not (description[0].isalnum() and description[-1] not in "\"'"):
        problems.append("the description must start with a letter and have no quotes around it")
    if len(description) > MAX_DESCRIPTION:
        problems.append("the description has %d characters. The limit is %d" % (len(description), MAX_DESCRIPTION))
    return path.stem, problems


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("holmes_repo", metavar="YOUR-HOLMES-REPO", help="the folder of your Holmes repo")
    parser.add_argument("--dry-run", action="store_true", help="copy nothing, only show what would happen")
    args = parser.parse_args()
    source = Path(__file__).resolve().parent / "skills"
    repo = Path(args.holmes_repo).expanduser()
    if not repo.is_dir():
        parser.error("this folder does not exist: %s" % repo)
    if repo.resolve().name == "skills":
        parser.error("give the folder of the repo itself, not its skills folder")
    if repo.resolve() == source.parent:
        parser.error("this is the holmes-docs folder. Give the folder of your Holmes repo")
    files = sorted(source.glob("*.md")) + sorted((source / "services").glob("*.md"))
    old = sorted(source.glob("*/SKILL.md"))
    if not files and not old:
        parser.error("there are no files in %s" % source)

    names, failed = set(), False
    for path in files:
        data = path.read_bytes()
        name, problems = check(path, data.decode("utf-8"))
        if name in names:
            problems.append("there are two files with this name")
        names.add(name)
        if problems:
            failed = True
            print("NOT COPIED  %s" % path.relative_to(source.parent).as_posix())
            for problem in problems:
                print("            " + problem)
            continue
        target = repo / "skills" / name / "SKILL.md"
        state = "same" if target.is_file() and target.read_bytes() == data else "changed" if target.exists() else "new"
        if state != "same" and not args.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        print("%-11s %s -> skills/%s/SKILL.md" % (state, path.relative_to(source.parent).as_posix(), name))
    for path in old:
        failed = True
        print("NOT COPIED  %s\n            old layout. Run /initialize-holmes, which moves it"
              % path.relative_to(source.parent).as_posix())
    others = sorted(p.parent.name for p in (repo / "skills").glob("*/SKILL.md") if p.parent.name not in names)
    if others:
        print("\nOnly in the Holmes repo, not touched: %s" % ", ".join(others))
        print("Delete a folder there by hand if its service no longer exists.")
    print("\nNothing was copied, because of --dry-run." if args.dry_run
          else "\nNow review the changes in the Holmes repo, then commit and push.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
