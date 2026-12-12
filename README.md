# herdr-agent-resume for Windows

**Bring coding-agent sessions back after a reboot in the [Herdr](https://herdr.dev) desktop app, on Windows.**

This is a port of [thuanlm215/herdr-agent-resume](https://github.com/thuanlm215/herdr-agent-resume) (0.4.2), which runs only on Linux and macOS. It adds Windows support. Linux and macOS behave exactly as upstream, and upstream's full test suite still passes there.

When Windows restarts (or you sign out, or herdr-core crashes), Herdr brings every tab and split back. But each terminal comes back as a bare PowerShell in its last folder, and the agent that was running there is gone. Press **Ctrl+Shift+R** and each terminal that lost its agent gets the command to resume it, typed into its shell:

| Was running | Typed into a restored PowerShell |
|---|---|
| Claude Code | `Set-Location -LiteralPath '<folder>'; if ($?) { claude --resume <session> [flags] }` |
| Codex | `... { codex resume <session> [flags] }` |
| Grok | `... { grok --resume <session> [flags] }` |
| Antigravity CLI (`agy`) | `... { agy --conversation <session> [flags] }` |
| Pi | `... { pi --session <session> [flags] }` |

A terminal running `cmd.exe` gets `cd /d "<folder>" && claude --resume <session> [flags]` instead. The agents open idle on their old conversation, with the flags they were started with (`--model`, `--dangerously-skip-permissions`, ...). Nothing runs until you type. A toast says what came back, and which ones didn't and why.

![A restored PowerShell after Ctrl+Shift+R: the typed resume command, the agent back on its session, and the "Resumed 1 agent" toast](preview.png)

While the pass runs, a popup says it's looking:

![The "Looking for agents to resume…" popup above the terminal it just typed into](docs/resuming.png)

(Real screenshots of the Herdr app on Windows 11, taken with `herdr-app shot` and cropped to the terminal. The agent is a stand-in script that runs the same session hook as Claude Code and prints what it was started with. The reboot was simulated by marking its saved session as lost.)

## Install on Windows

You need:
- the Herdr desktop app 0.1.16 or newer;
- Python 3.9 or newer from [python.org](https://www.python.org/downloads/windows/), which installs the `py` launcher the mod uses (`py -3`). Standard library only;
- terminals running Windows PowerShell 5.1, PowerShell 7 or `cmd.exe`;
- one or more of Claude Code, Codex, Grok, Antigravity CLI or Pi.

```powershell
git clone https://github.com/YarooqH/herdr-agent-resume-windows
py -3 herdr-agent-resume-windows\scripts\install.py
```

The installer:
- runs `herdr-app check` on the mod, then copies `mods\agent-resume\` to `%USERPROFILE%\.config\herdr-app\mods\`;
- binds Ctrl+Shift+R to `mod.open:agent-resume` in `keys.json`, refusing a key already in use;
- adds one session hook after the hooks already there, for each agent that is set up on this machine. It backs each file up to `.config\herdr-app\backups\agent-resume\` first:
  - Claude Code: `SessionStart` in `%USERPROFILE%\.claude\settings.json`
  - Codex: `SessionStart` in `%USERPROFILE%\.codex\hooks.json`
  - Grok: `SessionStart` in `%USERPROFILE%\.grok\hooks\agent-resume.json`
  - Antigravity CLI: `SessionStart` and `PreInvocation` under the name `agent-resume` in `%USERPROFILE%\.gemini\config\hooks.json`
  - Pi: an extension at `%USERPROFILE%\.pi\agent\extensions\herdr-agent-resume.js` (Pi has no shell hooks)
- notes the Claude Code sessions already running in Herdr, so they're covered right away.

Each hook is `py -3 "C:/Users/<you>/.config/herdr-app/mods/agent-resume/agent_resume.py" hook <agent>`. The quotes keep a home folder with a space in it working, whichever shell the agent runs its hooks with (cmd, PowerShell or Git Bash).

Then:
- **Codex** asks you to review the new hook the next time it starts ("Hooks need review"). Trust it, or Codex sessions won't be noted.
- **Grok** runs your hooks only in folders you've trusted.
- Agents already running pick up the hook the next time their session starts or resumes.

Update with `--update`, remove everything with `--uninstall`, and add `--dry-run` to see what would change first.

To check it: start an agent in a Herdr terminal, then run `py -3 %USERPROFILE%\.config\herdr-app\mods\agent-resume\agent_resume.py status` (in PowerShell, `$env:USERPROFILE`). It shows what a pass would do, without typing anything. After a reboot, open Herdr and press Ctrl+Shift+R.

## Install on Linux or macOS

Same as upstream:

```sh
git clone https://github.com/YarooqH/herdr-agent-resume-windows
python3 herdr-agent-resume-windows/scripts/install.py          # add --auto for automatic resume
```

`--auto` adds a few marked lines to your shell's startup (fish, bash or zsh), so each restored terminal starts its agent again by itself, with no key press. Kiro CLI V3 is supported there too. Upstream's README has the details: [automatic resume](https://github.com/thuanlm215/herdr-agent-resume#automatic-resume), [which flags come back](https://github.com/thuanlm215/herdr-agent-resume#watch-out) and the Kiro notes.

## How it works

Three small pieces, all in `mods/agent-resume/agent_resume.py`:

1. **A session hook** (`hook claude|codex|grok|agy|pi|kiro`). Every time an agent starts a session in a Herdr terminal, the hook saves it on that terminal as an `agent-resume` label in herdr-core. The label holds the agent, session id, folder, transcript, launch flags, the agent's process, the terminal's shell process, and the boot. Labels live with the terminal and survive a reboot.
2. **A watcher** (`watch`, started by the hook, one per agent process). It waits for the agent to exit. If the terminal's shell is still the same process afterwards, you quit the agent yourself, so it removes the label. A session you quit stays quit. If the shell went with it (reboot, sign-out, core restart), the label stays.
3. **The resume pass** (`resume`, what Ctrl+Shift+R runs). A terminal needs its agent back when its label is from another boot, or when its shell is a different process from the one the agent ran under. If that terminal sits at an idle shell, the pass types the resume command into it (`hc send`). It waits up to 12 s for restored shells that haven't started yet. Then it checks that each agent came up, and the toast quotes the agent's last line when one didn't.

What's different on Windows:

- **Processes** come from the Win32 API through `ctypes`: a Toolhelp snapshot for the process tree, `GetProcessTimes` for start times, and `NtQueryInformationProcess` for command lines (launch flags are kept on Windows, unlike macOS). A parent created after its child is treated as gone, since Windows reuses process ids.
- **npm installs.** Codex and Pi run as `node <script>.js`, and Codex starts `codex.exe` under that. The agent is named by its script, and the hook climbs to the outermost wrapper, since that's what the terminal runs.
- **Boots** are identified by the time Windows started, from `GetTickCount64`, compared with two minutes of slack.
- **The watcher** is a detached process that breaks away from the agent's job, so it outlives the hook. It waits on the agent's process handle.
- **Commands** are written for PowerShell or cmd, depending on the terminal's foreground program. The folder goes through `Set-Location -LiteralPath` (or `cd /d`), and the agent starts only if that worked.
- **Locks** use `msvcrt.locking` in `%TEMP%\herdr-agent-resume-<user>\`.

It skips, and says why:
- a terminal running something else;
- a terminal with incomplete or invalid saved session data (the other terminals still resume);
- a session already open in another terminal, or already resumed in this pass;
- a folder that's gone, or one whose name can't be typed safely (on Windows: a `"`, a control character, or a `%` under cmd);
- a session with no saved conversation (an agent you never typed into).

It never notes:
- subagents and Codex sub-threads;
- an agent started by another agent (a `claude -p` from a tool);
- an agent running inside ssh, WSL or anything else between it and the Herdr terminal.

What the hook, watcher and passes did is logged to `%USERPROFILE%\.config\herdr-app\data\agent-resume\log.jsonl`.

## Watch out on Windows

- **You press the key.** Automatic resume (`--auto`) relies on POSIX job control, so it isn't available on Windows and the installer refuses it. Herdr's shipped layouts run no mod in the background, so press Ctrl+Shift+R once Herdr is open after a restart.
- Closing the Herdr window, or Herdr's "Restart to update", doesn't stop herdr-core, so your agents keep running and there's nothing to resume. Resuming is for reboots, sign-outs and core crashes.
- The resume command is typed into your shell, so it lands in your PowerShell history.
- Only command-line agents in Herdr terminals are covered, not desktop apps like Claude for Windows or the Codex app.
- Kiro CLI isn't resumed on Windows.
- A flag whose value holds a `"` or a backtick (PowerShell), or `%^&|<>` (cmd), is left out of the typed command.
- **What has been checked**, on Windows 11 with Herdr 0.1.21, herdr-core 0.1.23 and Claude Code 2.1.346, in Windows PowerShell 5.1:
  - a real reboot: Claude Code's own `SessionStart` hook had noted its session, and after the restart Ctrl+Shift+R brought that session back in its terminal, on its conversation;
  - a stand-in Claude Code noted, forgotten on exit, and resumed with its flags;
  - install, `--update`, `--dry-run` and `--uninstall` against a home folder with a space in it;
  - the hook command run from PowerShell, cmd and Git Bash.

  Not yet checked on Windows: the real Codex, Grok, Antigravity and Pi hooks firing, and a resume into a live `cmd.exe` terminal (unit tests only). A [Tried it on my machine](https://github.com/YarooqH/herdr-agent-resume-windows/issues/new?template=tested.yml) report helps.
- Like the Herdr TUI's resume, this relies on how each agent CLI resumes today. If a CLI changes its flags or its hook input, it can break.

The full spec of what the mod shows and does is in [RECIPE.md](RECIPE.md).

## Development

```powershell
py -3 -m unittest discover -s tests -p "test_*.py"   # Windows: tests/test_windows.py, Win32 calls included
node --test tests/check-mode.test.mjs tests/summary.test.mjs
herdr-app check mods/agent-resume
```

On Linux or macOS, `npm test` runs upstream's suite too. That suite covers the POSIX behaviour and skips itself on Windows. CI runs everything on Linux, macOS and Windows.

How to report a problem, try a change safely and open a pull request: [CONTRIBUTING.md](CONTRIBUTING.md). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md), and report security problems privately as described in [SECURITY.md](SECURITY.md).

## Credits

The mod, its design and the Linux/macOS code are [thuanlm215/herdr-agent-resume](https://github.com/thuanlm215/herdr-agent-resume). The resume commands follow the Herdr TUI's table ([`src/agent_resume.rs`](https://github.com/herdrdev/herdr/blob/main/src/agent_resume.rs)). The popup follows [herdr-reopen-tab](https://github.com/mustafaTokmak/herdr-reopen-tab).

## License

[MIT](LICENSE), like upstream.
