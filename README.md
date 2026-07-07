# claude_configs

Portable Claude Code configuration: skills, agents, and settings fragments that
follow me across machines (Windows and Linux) and projects.

## New machine setup

```bash
git clone https://github.com/davidbaines/claude_configs.git
cd claude_configs
python claude_configs.py install --all --user
```

Then restart Claude Code. Requires Python 3.8+ and git; no other dependencies.

## Everyday use

```bash
python claude_configs.py               # interactive: list everything, pick, choose scope
python claude_configs.py list          # show items and whether each is installed
python claude_configs.py sync          # pull the latest from GitHub
```

Install a single item at user scope (all projects on this machine) or project
scope (the current directory's `.claude/`):

```bash
python claude_configs.py install prose --user
python claude_configs.py install writing-reviewer --project --path /path/to/project
```

## Adding things to the repo

When a project (or your user config) has a skill, agent, or setting worth
keeping everywhere, run these from the repo directory:

```bash
# a skill in <project>/.claude/skills/my-skill/
python claude_configs.py add skill my-skill --from project --path /path/to/project

# an agent in ~/.claude/agents/my-agent.md
python claude_configs.py add agent my-agent --from user

# settings keys, optionally with companion files from the .claude directory
python claude_configs.py add config my-statusline --keys statusLine --files statusline.py --from user
```

`add` commits locally; push with `git push` when ready.

## Layout

| Path | Contents |
|---|---|
| `skills/<name>/` | one skill (SKILL.md and supporting files) |
| `agents/<name>.md` | one agent definition |
| `configs/<name>/fragment.json` | keys deep-merged into `settings.json` on install |
| `configs/<name>/files/` | files copied into the target `.claude/` directory |

In fragments, the placeholder `{claude_dir}` is replaced at install time with
the target `.claude` directory (forward slashes on every OS), so commands like
the status line work on Windows and Linux alike.

## What's here

- **prose** (skill) — review/tighten prose in British English
- **writing-reviewer** (agent) — reviews Markdown prose and marketing copy
- **spinner-working** (config) — spinner always says "Working" instead of made-up verbs
- **statusline-model-colours** (config) — status line showing the model coloured by
  cost tier (Haiku pale blue → Sonnet teal → Opus violet → Fable soft red) and
  context usage (green < 60%, orange 60–90%, red > 90%)
- **preferences** (config) — model, theme, and TUI preferences

Never add `~/.claude/.credentials.json` or other secrets to this repo.
