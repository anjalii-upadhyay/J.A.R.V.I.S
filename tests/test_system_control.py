# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-48 class GuardTests
# L51-74 class RunCommandTests
# L77-108 class RestartTests
# L111-150 class ReadingTests
# L153-169 class WiringTests
# ==== END FILE MAP ====
"""D164: disk space, running programs, open ports, "restart yourself" and approved commands. Offline: psutil,
PowerShell and exiting are fakes; nothing is run, killed or restarted."""

from __future__ import annotations

import subprocess
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock

from jarvis.tools import system_control as sc

ROOT = Path(__file__).resolve().parents[1]
Partition = namedtuple("Partition", "device mountpoint fstype opts")
Usage = namedtuple("Usage", "total used free percent")
Address = namedtuple("Address", "ip port")
Connection = namedtuple("Connection", "fd family type laddr raddr status pid")


class GuardTests(unittest.TestCase):
    def test_disk_wiping_and_key_reading_commands_are_never_offered(self):
        for command in (r"Remove-Item -Recurse -Force C:\ ", "rm -rf /", "format D:", "Format-Volume -DriveLetter D",
                        "diskpart", "vssadmin delete shadows /all", r"reg delete HKLM\Software\X",
                        r"Get-Content D:\JARVIS\.env", r"type C:\Users\me\.jarvis\extension_token.txt",
                        r"del C:\Windows\System32", r"Remove-Item C:\Users -Recurse"):
            with self.subTest(command=command), self.assertRaises(RuntimeError):
                sc.validate({"command": command})

    def test_everyday_commands_pass(self):
        for command in ("Get-Date -Format yyyy", "git log --format oneline", r"python D:\x\y.py",
                        r"del D:\proj\a.txt", "Get-ChildItem $env:TEMP", r"Remove-Item .\build -Recurse",
                        "npm run dev", "Stop-Process -Name node"):
            with self.subTest(command=command):
                self.assertEqual(sc.validate({"command": command})["command"], command)

    def test_empty_long_and_missing_folders_are_refused(self):
        for arguments in ({"command": " "}, {"command": "x" * 2001}, {"command": "dir", "folder": r"Z:\nope\none"}):
            with self.assertRaises(RuntimeError):
                sc.validate(arguments)
        self.assertEqual(sc.validate({"command": "dir", "folder": str(ROOT)})["folder"], str(ROOT.resolve()))


class RunCommandTests(unittest.TestCase):
    def test_output_comes_back_with_secrets_hidden(self):
        done = subprocess.CompletedProcess([], 0, stdout="key=AIzaSyA1234567890abcdefghijk\nok\n", stderr="")
        with mock.patch.object(sc.subprocess, "run", return_value=done) as run:
            result = sc.run_command("python tool.py", str(ROOT))
        self.assertTrue(result.startswith("Done. Output:"))
        self.assertNotIn("AIza", result)
        args, kwargs = run.call_args
        self.assertEqual(args[0][-1], "python tool.py")
        self.assertIn("-NonInteractive", args[0])
        self.assertEqual(kwargs["cwd"], str(ROOT.resolve()))
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)

    def test_failures_and_time_limits_are_reported(self):
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="not found")
        with mock.patch.object(sc.subprocess, "run", return_value=failed):
            self.assertIn("exit code 1", sc.run_command("nope"))
        with mock.patch.object(sc.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 120, output="half")):
            self.assertIn("still running after", sc.run_command("npm run dev"))

    def test_the_guard_also_holds_at_run_time(self):
        with mock.patch.object(sc.subprocess, "run") as run, self.assertRaises(RuntimeError):
            sc.run_command("format C:")
        run.assert_not_called()


class RestartTests(unittest.TestCase):
    def run_restart(self, supervised: bool):
        exits = []
        with mock.patch.object(sc, "supervised", return_value=supervised), \
             mock.patch.object(sc, "_start_again_after") as helper, \
             mock.patch.object(sc, "is_speaking", lambda: False), \
             mock.patch.object(sc.time, "sleep"), \
             mock.patch.dict("os.environ", {"JARVIS_DRY_RUN": "0"}):
            threads = []
            real_thread = sc.threading.Thread

            def capture(*args, **kwargs):
                thread = real_thread(*args, **kwargs)
                threads.append(thread)
                return thread

            with mock.patch.object(sc.threading, "Thread", side_effect=capture):
                result = sc.restart_jarvis(exit=exits.append)
            for thread in threads:
                thread.join(timeout=5)
        return result, exits, helper

    def test_under_the_launcher_it_only_exits_after_speaking(self):
        result, exits, helper = self.run_restart(True)
        self.assertIn("Restarting", result)
        self.assertEqual(exits, [0])
        helper.assert_not_called()

    def test_started_by_hand_a_helper_starts_it_again(self):
        result, exits, helper = self.run_restart(False)
        helper.assert_called_once()
        self.assertEqual(exits, [0])


class ReadingTests(unittest.TestCase):
    def test_disk_space_lists_every_drive(self):
        parts = [Partition("C:\\", "C:\\", "NTFS", "rw,fixed"), Partition("D:\\", "D:\\", "NTFS", "rw,fixed"),
                 Partition("E:\\", "E:\\", "", "cdrom")]
        usage = {"C:\\": Usage(500 * 2**30, 400 * 2**30, 100 * 2**30, 80.0),
                 "D:\\": Usage(1000 * 2**30, 100 * 2**30, 900 * 2**30, 10.0)}
        with mock.patch("psutil.disk_partitions", return_value=parts), \
             mock.patch("psutil.disk_usage", side_effect=lambda m: usage[m]):
            result = sc.disk_space()
        self.assertEqual(result, "Drives: C: 100 GB free of 500 GB (80% used); D: 900 GB free of 1000 GB (10% used).")

    def test_open_ports_name_the_program_and_scope(self):
        import psutil

        connections = [Connection(1, 2, 1, Address("127.0.0.1", 8765), (), psutil.CONN_LISTEN, 10),
                       Connection(2, 2, 1, Address("0.0.0.0", 3000), (), psutil.CONN_LISTEN, 20),
                       Connection(3, 2, 1, Address("10.0.0.2", 51000), Address("1.1.1.1", 443), "ESTABLISHED", 20)]
        names = {10: "python.exe", 20: "node.exe"}
        process = lambda pid: mock.Mock(name=f"p{pid}", **{"name.return_value": names[pid]})
        with mock.patch("psutil.net_connections", return_value=connections), mock.patch("psutil.Process", process):
            everything, one = sc.open_ports(), sc.open_ports("3000")
        self.assertIn("3000 TCP node (open to the network)", everything)
        self.assertIn("8765 TCP python (this laptop only)", everything)
        self.assertNotIn("51000", everything)
        self.assertEqual(one, "Listening: 3000 TCP node (open to the network).")

    def test_running_programs_are_grouped_and_filtered(self):
        def fake(name, mb, cpu):
            process = mock.Mock()
            process.info = {"name": name, "memory_info": mock.Mock(rss=mb * 2**20)}
            process.cpu_percent.return_value = cpu
            return process

        processes = [fake("chrome.exe", 300, 8), fake("chrome.exe", 200, 8), fake("Code.exe", 400, 4)]
        with mock.patch("psutil.process_iter", return_value=processes), mock.patch("psutil.cpu_count", return_value=4), \
             mock.patch.object(sc.time, "sleep"):
            everything, only = sc.running_programs(), sc.running_programs("chrome")
        self.assertTrue(everything.startswith("2 programs running, by memory: chrome (2): 500 MB, CPU 4%; Code (1)"))
        self.assertIn("chrome (2)", only)
        self.assertNotIn("Code", only)


class WiringTests(unittest.TestCase):
    def test_levels_screen_only_tasks_and_prompt(self):
        from jarvis.actions import engine
        from jarvis.brain import planner
        from jarvis.core import activity
        from jarvis.core.tools import TOOLS
        from jarvis.tools import tasks

        self.assertIn("run_command", engine.ACTION_PROPERTIES)
        self.assertFalse(activity.is_trusted("run_command", {"command": "dir"}))
        self.assertEqual(activity.action_level("restart_jarvis"), 1)
        self.assertTrue({"disk_space", "running_programs", "open_ports"} <= set(TOOLS) & tasks.READ_TOOLS)
        self.assertIn("run_command", planner.SYSTEM_INSTRUCTION)
        server = (ROOT / "jarvis" / "web" / "server.py").read_text(encoding="utf-8")
        self.assertIn('SCREEN_ONLY_ACTIONS = frozenset({"delete_file", "wifi_off", "run_command"})', server)
        with self.assertRaises(RuntimeError):  # the engine checks it before the card is shown
            engine._validate_action({"name": "run_command", "arguments": {"command": "diskpart"}}, "wipe it")


if __name__ == "__main__":
    unittest.main()
