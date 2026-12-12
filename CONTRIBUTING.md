# Contributing

Bug reports, test runs on setups that haven't been tried, and small focused changes are all welcome.

This repo is [thuanlm215/herdr-agent-resume](https://github.com/thuanlm215/herdr-agent-resume) with Windows support added. Some problems belong elsewhere:
- **Linux or macOS only:** the code there is upstream's, so report it upstream too.
- **Herdr's own windows, terminals or mod API:** report it to Herdr.
- **How Claude Code, Codex or another agent resumes a session:** report it to that tool.

## Reporting a problem

Open an issue with the bug form. It asks for your OS, Herdr, agent and shell versions, and for the output of the dry run:

```powershell
py -3 $env:USERPROFILE\.config\herdr-app\mods\agent-resume\agent_resume.py status   # Windows
```
```sh
python3 ~/.config/herdr-app/mods/agent-resume/agent_resume.py status                # Linux, macOS
```

Session ids are fine to share. Leave out conversation text, and mask folder names you'd rather not show.

Tried it on a setup the README lists as unchecked (the real Codex, Grok, Antigravity or Pi hooks on Windows, a `cmd.exe` terminal, macOS)? A "Tried it on my machine" report helps, even when everything worked.

## Setting up

You need Python 3.9 or newer (standard library only, through the `py` launcher on Windows) and Node 22 or newer for the toast tests. There are no packages and no build step. To try a change in the app, install your checkout over the current one:

```powershell
py -3 scripts\install.py --dry-run --update
py -3 scripts\install.py --update
```

On Linux and macOS use `python3 scripts/install.py`, and add `--auto` to try automatic resume.

The installer refuses to overwrite installed files that differ from its record. Edit in `mods/agent-resume/` and reinstall, rather than editing the installed copy.

### Trying it without touching your own sessions

The quickest test, on any OS, needs no restart at all:
1. Start a terminal that Herdr doesn't show.
2. Run a stand-in agent in it that pipes a `SessionStart` payload into `agent_resume.py hook claude`, the way the real agent does.
3. Mark the terminal's label as lost by giving it another boot (`"boot": "winboot:1"` on Windows) or another `shell` pid.

```powershell
hc run --bg --no-parent --name agres-test -- powershell.exe
# run your stand-in in it, then: hc label <terminal> agent-resume=<the label JSON, edited>
py -3 $env:USERPROFILE\.config\herdr-app\mods\agent-resume\agent_resume.py status
```

Don't use `hc server stop` on your own core: it ends every terminal you have open, the one you're working in included. `hc server restart` keeps programs running, so it isn't a test either. On Linux and macOS a second herdr-core with its own session works (not tried on Windows):

```sh
HC_SESSION=agres-test HERDR_APP_HOME=/tmp/agres-app hc server start
HC_SESSION=agres-test hc run --keep --bg -- /bin/fish
HC_SESSION=agres-test hc server stop     # then start again: the terminal comes back as a shell
```

Unset `HC_TERMINAL_ID`, `HC_TERMINAL_SOCKET` and `HC_SCOPE` first when you run these from inside a Herdr terminal. Otherwise `hc` talks to your real core, and `hc send` wraps text for agents.

## Where things live

- `mods/agent-resume/agent_resume.py`: the hook, the watcher, the resume pass and `here` (automatic resume, POSIX only). Decisions are pure functions (`plan`, `decide_here`, `lost`, `same_boot`, `at_shell`, `shell_kind`, `command`, `windows_command`, `placement`). Keep new ones that way, so they can be tested without herdr-core. The Win32 calls sit in the `if WINDOWS:` block near the top.
- `mods/agent-resume/main.js`: the Ctrl+Shift+R popup.
- `mods/agent-resume/summary.js`: the toast text, no `herdr` imports.
- `scripts/install.py`: the installer for every OS, including the shell startup lines for `--auto`. Its `FILES` list must name every file in `mods/agent-resume/` (CI checks this).
- `scripts/pi_extension.js`: the Pi extension template; the installer fills in the script path.
- `tests/test_agent_resume.py`, `tests/test_install.py`: upstream's tests. The first covers POSIX behaviour and skips itself on Windows.
- `tests/test_windows.py`: the Windows side. The pure parts run on every OS by patching the module's `WINDOWS` flag; the Win32 calls run only on Windows.
- `RECIPE.md`, `preview.png`: the herdr.dev listing. Keep them in step with what the mod does.

## Before opening a pull request

```powershell
py -3 -m unittest discover -s tests -p "test_*.py"
node --test tests/check-mode.test.mjs tests/summary.test.mjs
herdr-app check mods/agent-resume
```

On Linux or macOS, `npm test` runs both. CI runs:
- the Python tests on Linux (3.10, 3.13), macOS (3.9, 3.13) and Windows (3.9, 3.13);
- the Node tests;
- a syntax check of the fish, bash and zsh startup lines and of the Pi extension;
- checks of the JSON files and the file list.

It can't run Herdr or the agents, so say in the PR what you tried for real, on which OS, shell and versions.

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat: ...`, `fix(windows): ...`, `docs: ...`, `test: ...`, `ci: ...`.

Some guidelines:

- A behavior change comes with a test in `tests/`. Windows behavior goes in `tests/test_windows.py`.
- Linux and macOS behavior must not change unless the change is meant for upstream too. Gate Windows code on `WINDOWS`, and run the full suite on Linux (WSL works) before sending a change to shared code.
- The hook must never get in the agent's way: no output, short timeouts, every error swallowed into the log. The same goes for `here` and the shell that runs it.
- Nothing typed or run may come from unchecked input. Session ids must match `SESSION_RE`. Folders must match `TYPABLE_PATH_RE` (POSIX), `WIN_PATH_RE` (PowerShell) or `CMD_PATH_RE` (cmd) before they're typed.
- Windows gotchas:
  - never call `os.kill(pid, 0)`: on Windows it sends Ctrl+C to the process group;
  - read and write text files as UTF-8 explicitly, since Windows' default codepage mangles anything else;
  - start child processes with `CREATE_NO_WINDOW` (or `windowsHide` in Node), or a console window flashes up.
- No network requests, and no changes to files outside these, always backed up first:
  - the app home;
  - `~/.claude/settings.json`, `~/.codex/hooks.json`, `~/.grok/hooks/agent-resume.json`, `~/.gemini/config/hooks.json`, `~/.kiro/hooks/agent-resume.json`;
  - `~/.pi/agent/extensions/herdr-agent-resume.js`;
  - with `--auto`, the shell startup files.
- Update `README.md` and `RECIPE.md` when users would notice the change.

By contributing you agree your work is released under the [MIT License](LICENSE).
