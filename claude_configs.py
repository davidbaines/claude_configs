#!/usr/bin/env python3
"""Manage portable Claude Code skills, agents, and configuration fragments.

Repo layout:
    skills/<name>/          a skill directory (SKILL.md etc.)
    agents/<name>.md        an agent definition
    configs/<name>/
        fragment.json       keys deep-merged into settings.json on install;
                            "{claude_dir}" in string values is replaced with
                            the target .claude directory (forward slashes)
        files/              optional extra files copied into the .claude dir

Usage:
    python claude_configs.py                          interactive menu
    python claude_configs.py list
    python claude_configs.py install prose --user
    python claude_configs.py install statusline-model-colours --project [--path DIR]
    python claude_configs.py install --all --user
    python claude_configs.py add skill my-skill --from project [--path DIR]
    python claude_configs.py add agent my-agent --from user
    python claude_configs.py add config my-prefs --keys theme,model --from user
    python claude_configs.py add config my-status --keys statusLine --files statusline.py --from user
    python claude_configs.py sync                     git pull --rebase
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent


def claude_dir(scope, project_path=None):
    if scope == "user":
        return Path.home() / ".claude"
    return Path(project_path or Path.cwd()).resolve() / ".claude"


def repo_items():
    """Return [(kind, name)] for everything in the repo."""
    items = []
    for kind, sub in (("skill", "skills"), ("config", "configs")):
        base = REPO / sub
        if base.is_dir():
            items += [(kind, d.name) for d in sorted(base.iterdir()) if d.is_dir()]
    agents = REPO / "agents"
    if agents.is_dir():
        items += [("agent", f.stem) for f in sorted(agents.glob("*.md"))]
    return sorted(items)


def find_item(name):
    matches = [(k, n) for k, n in repo_items() if n == name]
    if not matches:
        sys.exit(f"error: no skill, agent, or config named '{name}' in the repo "
                 f"(run 'list' to see what is available)")
    if len(matches) > 1:
        sys.exit(f"error: '{name}' is ambiguous ({', '.join(k for k, _ in matches)}); "
                 f"rename one of them in the repo")
    return matches[0]


def load_json(path):
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def deep_merge(base, extra):
    """Merge extra into base: dicts recurse, everything else is replaced."""
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def substitute(value, target):
    posix = target.as_posix()
    if isinstance(value, str):
        return value.replace("{claude_dir}", posix)
    if isinstance(value, dict):
        return {k: substitute(v, target) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute(v, target) for v in value]
    return value


def item_status(kind, name, target):
    """'installed', 'differs', or '-' for one item at one .claude dir."""
    if kind == "skill":
        return "installed" if (target / "skills" / name / "SKILL.md").exists() else "-"
    if kind == "agent":
        dest = target / "agents" / f"{name}.md"
        if not dest.exists():
            return "-"
        src = (REPO / "agents" / f"{name}.md").read_text(encoding="utf-8")
        return "installed" if dest.read_text(encoding="utf-8") == src else "differs"
    fragment = substitute(load_json(REPO / "configs" / name / "fragment.json"), target)
    settings = load_json(target / "settings.json")
    if all(settings.get(k) == v for k, v in fragment.items()):
        return "installed"
    if any(k in settings for k in fragment):
        return "differs"
    return "-"


def cmd_list(args):
    user = claude_dir("user")
    project = claude_dir("project", args.path)
    print(f"{'kind':<8} {'name':<28} {'user':<10} project")
    print("-" * 60)
    for kind, name in repo_items():
        print(f"{kind:<8} {name:<28} {item_status(kind, name, user):<10} "
              f"{item_status(kind, name, project)}")
    print(f"\nuser    = {user}\nproject = {project}")


def install_item(kind, name, target):
    if kind == "skill":
        src, dest = REPO / "skills" / name, target / "skills" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
    elif kind == "agent":
        dest = target / "agents" / f"{name}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / "agents" / f"{name}.md", dest)
    else:
        src = REPO / "configs" / name
        for f in (src / "files").rglob("*") if (src / "files").is_dir() else []:
            if f.is_file():
                dest = target / f.relative_to(src / "files")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        fragment = substitute(load_json(src / "fragment.json"), target)
        settings_path = target / "settings.json"
        save_json(settings_path, deep_merge(load_json(settings_path), fragment))
    print(f"installed {kind} '{name}' -> {target}")


def cmd_install(args):
    target = claude_dir(args.scope, args.path)
    items = repo_items() if getattr(args, "all", False) else [find_item(n) for n in args.names]
    if not items:
        sys.exit("error: nothing to install (give item names or --all)")
    for kind, name in items:
        install_item(kind, name, target)
    print("\nRestart Claude Code (or start a new session) to pick up the changes.")


def git(*argv, check=True):
    return subprocess.run(["git", "-C", str(REPO), *argv],
                          capture_output=True, text=True, check=check)


def commit(paths, message):
    git("add", "--", *[str(p.relative_to(REPO)) for p in paths])
    result = git("commit", "-m", message, check=False)
    if result.returncode == 0:
        print(f"committed: {message}\nRun 'git -C {REPO} push' to publish.")
    else:
        print(f"note: files staged but not committed "
              f"({result.stderr.strip() or result.stdout.strip()})")


def cmd_add(args):
    source = claude_dir(args.source, args.path)
    name = args.name
    if args.kind == "skill":
        src = source / "skills" / name
        if not src.is_dir():
            sys.exit(f"error: {src} not found")
        dest = REPO / "skills" / name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        touched = [dest]
    elif args.kind == "agent":
        src = source / "agents" / f"{name}.md"
        if not src.is_file():
            sys.exit(f"error: {src} not found")
        dest = REPO / "agents" / f"{name}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        touched = [dest]
    else:
        if not args.keys:
            sys.exit("error: add config requires --keys key1,key2,...")
        settings = load_json(source / "settings.json")
        missing = [k for k in args.keys.split(",") if k not in settings]
        if missing:
            sys.exit(f"error: key(s) not present in {source / 'settings.json'}: "
                     f"{', '.join(missing)}")
        fragment = {k: settings[k] for k in args.keys.split(",")}
        posix = source.as_posix()
        raw = json.dumps(fragment, indent=2, ensure_ascii=False).replace(posix, "{claude_dir}")
        dest = REPO / "configs" / name
        (dest / "fragment.json").parent.mkdir(parents=True, exist_ok=True)
        (dest / "fragment.json").write_text(raw + "\n", encoding="utf-8", newline="\n")
        touched = [dest / "fragment.json"]
        for fname in filter(None, (args.files or "").split(",")):
            src_file = source / fname
            if not src_file.is_file():
                sys.exit(f"error: {src_file} not found")
            file_dest = dest / "files" / fname
            file_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, file_dest)
            touched.append(file_dest)
    print(f"added {args.kind} '{name}' to the repo from {source}")
    commit(touched, f"Add {args.kind} '{name}' (from {args.source} scope)")


def cmd_sync(args):
    result = git("pull", "--rebase", check=False)
    print(result.stdout.strip() or result.stderr.strip())


def cmd_interactive():
    items = repo_items()
    user = claude_dir("user")
    project = claude_dir("project")
    print(f"{'#':<4}{'kind':<8} {'name':<28} {'user':<10} project")
    print("-" * 64)
    for i, (kind, name) in enumerate(items, 1):
        print(f"{i:<4}{kind:<8} {name:<28} {item_status(kind, name, user):<10} "
              f"{item_status(kind, name, project)}")
    print(f"\nproject scope = {project.parent}")
    choice = input("\nInstall which item? (number, 'a' for all, blank to quit): ").strip()
    if not choice:
        return
    picked = items if choice.lower() == "a" else [items[int(choice) - 1]]
    scope = input("Scope - [u]ser or [p]roject? ").strip().lower()
    target = user if scope.startswith("u") else project
    for kind, name in picked:
        install_item(kind, name, target)
    print("\nRestart Claude Code (or start a new session) to pick up the changes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("list", help="show repo items and their install status")
    p.add_argument("--path", help="project directory (default: current directory)")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("install", help="install items at user or project scope")
    p.add_argument("names", nargs="*", help="item names (see 'list')")
    p.add_argument("--all", action="store_true", help="install everything")
    scope = p.add_mutually_exclusive_group(required=True)
    scope.add_argument("--user", dest="scope", action="store_const", const="user")
    scope.add_argument("--project", dest="scope", action="store_const", const="project")
    p.add_argument("--path", help="project directory (default: current directory)")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("add", help="copy an item from a machine into the repo")
    p.add_argument("kind", choices=("skill", "agent", "config"))
    p.add_argument("name")
    p.add_argument("--from", dest="source", choices=("user", "project"), default="project",
                   help="scope to copy from (default: project)")
    p.add_argument("--path", help="project directory (default: current directory)")
    p.add_argument("--keys", help="config only: comma-separated settings.json keys")
    p.add_argument("--files", help="config only: comma-separated files inside .claude to bundle")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("sync", help="git pull --rebase")
    p.set_defaults(func=cmd_sync)

    args = parser.parse_args()
    if args.command is None:
        cmd_interactive()
    else:
        args.func(args)


if __name__ == "__main__":
    main()
