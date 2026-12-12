# Security policy

Agent resume types commands into your terminals and runs as a hook inside your coding agents, so a bug here can matter. Thanks for reporting one privately.

## Reporting a vulnerability

Please don't open a public issue. Use GitHub's private reporting instead: open this repository's **Security** tab and choose **Report a vulnerability**. Only the maintainers can see the report.

Useful things to include:
- what an attacker controls (a folder name, a session file, a hook payload, a terminal label, ...) and what they get (a command typed or run, a file written, ...);
- the steps or a proof of concept, and your OS, shell, Herdr and agent versions;
- the output of `agent_resume.py status` if it shows the problem.

You should get a first reply within a week. Once a fix is out, the advisory is published with credit to you, unless you'd rather stay anonymous.

## Scope

In scope: anything in this repository. That includes the resume pass typing something other than an agent's resume command, a hook that leaks data or gets in an agent's way, and the installer writing outside the files it lists.

Problems that are also in [upstream herdr-agent-resume](https://github.com/thuanlm215/herdr-agent-resume) (the Linux and macOS code) are in scope here too; we'll pass them on. Problems in Herdr itself, or in the agents, belong to those projects.

## Supported versions

Only the latest commit on `main` gets fixes.
