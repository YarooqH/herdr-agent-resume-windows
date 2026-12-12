## What this changes

<!-- What the change does and why. Link the issue it fixes, if there is one. -->

## How it was tested

<!-- CI can't run Herdr or the agents. Say what you tried for real. -->

- OS and shell:
- Herdr app / herdr-core:
- Agents and versions:
- What you did and saw:

## Checklist

- [ ] `py -3 -m unittest discover -s tests -p "test_*.py"` (or `npm test` on Linux/macOS) passes
- [ ] `herdr-app check mods/agent-resume` passes
- [ ] A behavior change comes with a test (Windows behavior in `tests/test_windows.py`)
- [ ] Linux and macOS behavior is unchanged, or the change is meant for upstream too
- [ ] `README.md` and `RECIPE.md` are updated if users would notice
- [ ] The commit messages follow Conventional Commits
