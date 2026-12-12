"""The Windows side of agent_resume.py and the installer.

The pure parts (resume commands for PowerShell and cmd, boot ids, process names, npm
wrappers, hook commands) run on every OS by switching the module's WINDOWS flag. The
Win32 calls (process table, command lines, locks) only run on Windows.
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).parents[1]

spec = importlib.util.spec_from_file_location("agent_resume_win", ROOT / "mods/agent-resume/agent_resume.py")
ar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ar)

spec = importlib.util.spec_from_file_location("installer_win", ROOT / "scripts/install.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

SID = "4f1c2a9e-7b3d-4e8a-9c51-2d6f0a8b3e17"
ON_WINDOWS = os.name == "nt"


def label(agent="claude", cwd="C:\\work\\api", args=None, env=None):
    out = {"agent": agent, "session": SID, "cwd": cwd}
    if args is not None:
        out["args"] = args
    if env is not None:
        out["env"] = env
    return out


class PowerShellCommandTests(unittest.TestCase):
    def test_changes_folder_then_resumes_only_if_that_worked(self):
        self.assertEqual(ar.command(label(), "ps"),
                         f"Set-Location -LiteralPath C:\\work\\api; if ($?) {{ claude --resume {SID} }}")

    def test_quotes_a_folder_with_spaces_and_doubles_single_quotes(self):
        typed = ar.command(label(cwd="C:\\Users\\Ann Lee\\it's here"), "ps")
        self.assertTrue(typed.startswith("Set-Location -LiteralPath 'C:\\Users\\Ann Lee\\it''s here'; "), typed)

    def test_each_agent_uses_its_resume_words(self):
        for agent, words in {"codex": "codex resume", "grok": "grok --resume", "agy": "agy --conversation",
                             "pi": "pi --session"}.items():
            self.assertIn(f"{{ {words} {SID} }}", ar.command(label(agent=agent), "ps"))

    def test_keeps_launch_flags_and_quotes_values_that_need_it(self):
        typed = ar.command(label(args=["fix it", "--model", "opus", "--add-dir", "C:\\other dir"]), "ps")
        self.assertIn(f"claude --resume {SID} --model opus --add-dir 'C:\\other dir' }}", typed)
        self.assertNotIn("fix it", typed)

    def test_drops_a_flag_whose_value_cant_be_typed(self):
        for bad in ('say "hi"', "back`tick", "line\nbreak"):
            typed = ar.command(label(args=["--model", "opus", "--add-dir", bad]), "ps")
            self.assertNotIn("--add-dir", typed, bad)
            self.assertIn("--model opus", typed)

    def test_sets_the_agents_config_folder_first(self):
        typed = ar.command(label(env={"CLAUDE_CONFIG_DIR": "C:\\Users\\me\\.claude-work"}), "ps")
        self.assertIn("if ($?) { $env:CLAUDE_CONFIG_DIR='C:\\Users\\me\\.claude-work'; claude --resume", typed)

    def test_refuses_folders_that_arent_windows_paths_or_hold_a_double_quote(self):
        for cwd in ("/home/me/api", "relative\\dir", 'C:\\a"b', "C:\\tab\there", None):
            self.assertIsNone(ar.command(label(cwd=cwd), "ps"), cwd)

    def test_unc_paths_are_fine(self):
        self.assertIn("-LiteralPath \\\\server\\share\\api;", ar.command(label(cwd="\\\\server\\share\\api"), "ps"))

    def test_kiro_is_not_resumed_on_windows(self):
        self.assertIsNone(ar.command(label(agent="kiro"), "ps"))
        self.assertIsNone(ar.command(label(agent="kiro"), "cmd"))


class CmdCommandTests(unittest.TestCase):
    def test_changes_drive_and_folder_then_resumes(self):
        self.assertEqual(ar.command(label(cwd="D:\\my work"), "cmd"), f'cd /d "D:\\my work" && claude --resume {SID}')

    def test_refuses_percent_signs_in_the_folder(self):
        self.assertIsNone(ar.command(label(cwd="C:\\100%done"), "cmd"))

    def test_drops_flags_with_cmd_metacharacters(self):
        typed = ar.command(label(args=["--model", "opus", "--add-dir", "C:\\a&b"]), "cmd")
        self.assertNotIn("--add-dir", typed)
        self.assertIn("--model opus", typed)

    def test_sets_the_config_folder(self):
        typed = ar.command(label(agent="codex", env={"CODEX_HOME": "C:\\cx"}), "cmd")
        self.assertEqual(typed, f'cd /d "C:\\work\\api" && set "CODEX_HOME=C:\\cx" && codex resume {SID}')


class ShellKindTests(unittest.TestCase):
    def kind(self, name):
        with mock.patch.object(ar, "WINDOWS", True):
            return ar.shell_kind({"foreground": {"name": name}})

    def test_reads_the_foreground_program(self):
        self.assertEqual(self.kind("powershell.exe"), "ps")
        self.assertEqual(self.kind("pwsh.exe"), "ps")
        self.assertEqual(self.kind("C:\\Windows\\System32\\cmd.exe"), "cmd")
        self.assertEqual(self.kind("bash.exe"), "posix")
        self.assertEqual(ar.shell_kind({}), "posix")

    def test_windows_shells_count_as_shells(self):
        self.assertTrue({"powershell", "pwsh", "cmd"} <= ar.SHELLS)


class BootTests(unittest.TestCase):
    def test_windows_boot_ids_allow_two_minutes_of_drift(self):
        self.assertTrue(ar.same_boot("winboot:1000", "winboot:1120"))
        self.assertFalse(ar.same_boot("winboot:1000", "winboot:1121"))
        self.assertFalse(ar.same_boot("winboot:1000", "winboot:nope"))

    def test_other_boot_ids_must_match_exactly(self):
        self.assertTrue(ar.same_boot("abc", "abc"))
        self.assertFalse(ar.same_boot("abc", "abd"))
        self.assertFalse(ar.same_boot("winboot:1000", "1000"))

    def test_lost_uses_the_drift(self):
        lbl = {"boot": "winboot:1000", "shell": 7}
        self.assertFalse(ar.lost({"pid": 7}, lbl, "winboot:1060"))
        self.assertTrue(ar.lost({"pid": 7}, lbl, "winboot:5000"))
        self.assertTrue(ar.lost({"pid": 8}, lbl, "winboot:1000"))


class NameTests(unittest.TestCase):
    def test_windows_names_drop_folders_case_and_extensions(self):
        with mock.patch.object(ar, "WINDOWS", True):
            self.assertEqual(ar._names("C:\\Program Files\\nodejs\\Node.EXE"), {"node"})
            self.assertEqual(ar._names("claude.cmd", "codex.js", "pwsh.exe"), {"claude", "codex", "pwsh"})

    def test_scripts_name_their_agent(self):
        with mock.patch.object(ar, "WINDOWS", True):
            codex = ar._script_names(["C:\\Users\\me\\AppData\\Roaming\\npm\\node_modules\\@openai\\codex\\bin\\codex.js"])
            self.assertIn("codex", codex)
            pi = ar._script_names(["C:/npm/node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js", "--model", "x"])
            self.assertIn("pi", pi)
            self.assertEqual(ar._script_names(["--inspect", "C:\\tools\\other.js", "claude"]), {"other"})

    def test_posix_names_are_unchanged(self):
        with mock.patch.object(ar, "WINDOWS", False):
            self.assertEqual(ar._names("/usr/bin/Claude"), {"Claude"})


class WrapperTests(unittest.TestCase):
    def test_the_outermost_same_named_wrapper_is_the_agent(self):
        # powershell (10) -> node codex.js (20) -> codex.exe (30), the hook runs under 30.
        tree = {
            30: {"ppid": 20, "names": {"codex"}},
            20: {"ppid": 10, "names": {"node", "codex"}},
            10: {"ppid": 1, "names": {"powershell"}},
        }
        with mock.patch.object(ar, "WINDOWS", True):
            self.assertEqual(ar.find_agent("codex", 30, tree.get), 20)
        with mock.patch.object(ar, "WINDOWS", False):
            self.assertEqual(ar.find_agent("codex", 30, tree.get), 30)


class InstallerTests(unittest.TestCase):
    def test_windows_hook_command_is_quoted_with_forward_slashes(self):
        cmd = installer.hook_command(Path("C:/Users/Ann Lee/.config/herdr-app/mods/agent-resume/agent_resume.py"),
                                     "claude", windows=True)
        self.assertEqual(cmd, 'py -3 "C:/Users/Ann Lee/.config/herdr-app/mods/agent-resume/agent_resume.py" hook claude')

    def test_posix_hook_command_is_unchanged(self):
        self.assertEqual(installer.hook_command("/home/me/agent_resume.py", "codex", windows=False),
                         "python3 '/home/me/agent_resume.py' hook codex")

    def test_recognises_its_hooks_however_they_are_quoted(self):
        for cmd in ("python3 '/a/agent_resume.py' hook claude", 'py -3 "C:/a/agent_resume.py" hook claude',
                    "py -3 C:/a/agent_resume.py hook claude"):
            self.assertTrue(installer.is_ours({"hooks": [{"command": cmd}]}), cmd)
        self.assertFalse(installer.is_ours({"hooks": [{"command": "py -3 other.py hook claude"}]}))

    def test_an_unquoted_hook_is_replaced_not_duplicated(self):
        old = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "py -3 C:/a/agent_resume.py hook claude"}]}]}}
        new = installer.add_hook(old, installer.hook_command("C:/b/agent_resume.py", "claude", windows=True))
        groups = new["hooks"]["SessionStart"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["hooks"][0]["command"], 'py -3 "C:/b/agent_resume.py" hook claude')

    def test_no_shell_startup_files_on_windows(self):
        with tempfile.TemporaryDirectory() as home:
            Path(home, ".bashrc").write_text("# mine\n")
            self.assertEqual(installer.shell_files(Path(home), windows=True), [])
            self.assertEqual([s for s, _ in installer.shell_files(Path(home), windows=False)], ["bash"])

    def test_pi_extension_picks_the_launcher_at_run_time(self):
        text = installer.pi_extension("C:\\Users\\me\\agent_resume.py")
        self.assertIn('const script = "C:\\\\Users\\\\me\\\\agent_resume.py";', text)
        self.assertIn('windows ? "py" : "python3"', text)


@unittest.skipUnless(ON_WINDOWS, "Win32 calls")
class Win32Tests(unittest.TestCase):
    def test_reads_this_process(self):
        me = ar.proc(os.getpid())
        self.assertIn("python", {n.rstrip("0123456789.w") for n in me["names"]} | me["names"])
        self.assertGreater(me["ppid"], 0)
        self.assertIsInstance(me["start"], int)

    def test_reads_this_process_command_line(self):
        argv = ar.proc_argv(os.getpid())
        self.assertTrue(argv and any("unittest" in a or a.endswith(".py") for a in argv), argv)

    def test_alive(self):
        self.assertTrue(ar.alive(os.getpid()))
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        self.assertFalse(ar.alive(child.pid))

    def test_a_node_script_is_named_by_its_script(self):
        node = ar.shutil.which("node")
        if not node:
            self.skipTest("node isn't on PATH")
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder, "codex.js")
            script.write_text("setTimeout(() => {}, 5000);\n")
            child = subprocess.Popen([node, str(script), "--model", "x"])
            try:
                deadline = ar.time.monotonic() + 5
                names = set()
                while ar.time.monotonic() < deadline and "codex" not in names:
                    ar._win_cache["at"] = -1.0
                    names = (ar.proc(child.pid) or {}).get("names", set())
                self.assertIn("codex", names)
                self.assertEqual(ar.proc_argv(child.pid)[1:], ["--model", "x"])
            finally:
                child.kill()
                child.wait()

    def test_shell_age_and_boot_id(self):
        self.assertLess(abs(ar.shell_age(os.getpid())), 3600)
        self.assertRegex(ar.boot_id(), r"^winboot:\d+$")

    def test_runtime_lock_is_exclusive_until_released(self):
        name = f"test-{os.getpid()}"
        first = ar.runtime_lock(name)
        self.assertIsNotNone(first)
        self.assertIsNone(ar.runtime_lock(name))
        ar.runtime_unlock(first)
        again = ar.runtime_lock(name)
        self.assertIsNotNone(again)
        ar.runtime_unlock(again)

    def test_automatic_resume_commands_do_nothing(self):
        for command in ("here", "after", "launch-kiro"):
            self.assertEqual(ar.main(["agent_resume.py", command]), 0)

    def test_plan_types_powershell_into_a_powershell_terminal(self):
        lbl = {"agent": "claude", "session": SID, "cwd": "C:\\work", "transcript": "C:\\t.jsonl",
               "pid": 2, "shell": 1, "boot": "winboot:1", "at": 1}
        term = {"address": "t1", "state": "live", "pid": 3, "labels": {"where": "api / 1", ar.LABEL: json.dumps(lbl)},
                "foreground": {"pid": 3, "name": "powershell.exe"}}
        todo, skipped = ar.plan([term], "winboot:1", folder_ok=lambda p: True, file_ok=lambda p: True)
        self.assertEqual(skipped, [])
        self.assertEqual(todo[0]["command"], f"Set-Location -LiteralPath C:\\work; if ($?) {{ claude --resume {SID} }}")


if __name__ == "__main__":
    unittest.main()
