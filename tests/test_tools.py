"""Unit tests for the stdlib-only tools: filesystem, terminal, code execution."""
from __future__ import annotations

import asyncio
import shutil
import unittest
import uuid

from tools import code_exec, filesystem, terminal


def run(coro):
    return asyncio.run(coro)


class TestFilesystem(unittest.TestCase):
    def setUp(self):
        self.name = f"kimi-test-{uuid.uuid4().hex}"
        self.dir = filesystem.WORKSPACE / self.name

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_write_then_read_roundtrip(self):
        path = f"{self.name}/a.txt"
        written = run(filesystem.write_file(path, "hello\nworld"))
        self.assertEqual(written["status"], "written")
        read = run(filesystem.read_file(path))
        self.assertEqual(read["content"], "hello\nworld")
        self.assertEqual(read["lines"], 2)
        self.assertEqual(read["size"], len("hello\nworld"))

    def test_read_missing_file_returns_error(self):
        result = run(filesystem.read_file(f"missing-{uuid.uuid4().hex}.txt"))
        self.assertIn("error", result)

    def test_list_files_lists_written_file(self):
        run(filesystem.write_file(f"{self.name}/a.txt", "x"))
        listed = run(filesystem.list_files(self.name))
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["files"][0]["name"], "a.txt")
        self.assertEqual(listed["files"][0]["type"], "file")

    def test_list_missing_path_returns_error(self):
        result = run(filesystem.list_files(f"nope-{uuid.uuid4().hex}"))
        self.assertIn("error", result)
        self.assertEqual(result["files"], [])


class TestTerminal(unittest.TestCase):
    def test_disallowed_command_rejected(self):
        r = run(terminal.run_terminal("sudo whoami"))
        self.assertEqual(r["exit_code"], -1)
        self.assertIn("not allowed", r["stderr"])

    def test_recursive_force_delete_rejected(self):
        r = run(terminal.run_terminal("rm -rf /tmp/whatever"))
        self.assertEqual(r["exit_code"], -1)
        self.assertIn("-rf", r["stderr"])

    def test_empty_command_rejected(self):
        r = run(terminal.run_terminal("   "))
        self.assertEqual(r["exit_code"], -1)
        self.assertIn("Empty", r["stderr"])

    def test_echo_runs(self):
        r = run(terminal.run_terminal("echo hello"))
        self.assertEqual(r["exit_code"], 0)
        self.assertEqual(r["stdout"], "hello")


class TestCodeExec(unittest.TestCase):
    def test_prints_result(self):
        r = run(code_exec.execute_code("print(2 + 2)"))
        self.assertEqual(r["exit_code"], 0)
        self.assertEqual(r["stdout"].strip(), "4")

    def test_allowed_modules_preimported(self):
        r = run(code_exec.execute_code("print(json.dumps({'ok': True}))"))
        self.assertEqual(r["exit_code"], 0)
        self.assertIn('"ok": true', r["stdout"])

    def test_exception_reported_in_stderr(self):
        r = run(code_exec.execute_code("1 / 0"))
        self.assertIn("ZeroDivisionError", r["stderr"])

    def test_timeout_kills_process(self):
        r = run(code_exec.execute_code("while True: pass", timeout=1))
        self.assertEqual(r["exit_code"], -1)
        self.assertIn("timed out", r["error"])
