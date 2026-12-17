import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from brain.tool_registry import TOOL_REGISTRY
from tools.git_tools import (
    git_status,
    git_log,
    git_branch,
    git_diff,
    git_commit,
    resolve_repo,
    MAX_DIFF_CHARS
)


class GitToolsTests(unittest.TestCase):
    def test_git_registry_permissions(self):
        self.assertEqual(TOOL_REGISTRY["git_status"]["permission"], "SAFE")
        self.assertEqual(TOOL_REGISTRY["git_log"]["permission"], "SAFE")
        self.assertEqual(TOOL_REGISTRY["git_branch"]["permission"], "SAFE")
        self.assertEqual(TOOL_REGISTRY["git_diff"]["permission"], "SAFE")
        self.assertEqual(TOOL_REGISTRY["git_commit"]["permission"], "CONFIRM")

    def test_unauthorized_repo_blocked(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            # temp_dir is not in allowed_repositories
            res = git_status(repo_path=temp_dir)
            self.assertFalse(res["success"])
            self.assertIn("chưa được cấp quyền", res["error"])

    def test_nonexistent_repo_fails(self):
        with patch("tools.git_tools._get_allowed_repositories", return_value=[Path("D:/NonExistentPath")]):
            res = git_status(repo_path="D:/NonExistentPath")
            self.assertFalse(res["success"])
            self.assertIn("không tồn tại", res["error"])

    def test_git_operations_in_allowed_mock_repo(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir).resolve()
            (temp_path / ".git").mkdir()

            with patch("tools.git_tools._get_allowed_repositories", return_value=[temp_path]):
                # Test git_status
                with patch("tools.git_tools._run_git", return_value={"success": True, "output": "## main\n M file.txt"}):
                    res = git_status()
                    self.assertTrue(res["success"])
                    self.assertIn("## main", res["status"])

                # Test git_log with limit validation
                res_bad_limit = git_log(limit=100)
                self.assertFalse(res_bad_limit["success"])

                with patch("tools.git_tools._run_git", return_value={"success": True, "output": "abc1234 initial commit"}):
                    res = git_log(limit=5)
                    self.assertTrue(res["success"])
                    self.assertIn("initial commit", res["log"])

                # Test git_branch
                with patch("tools.git_tools._run_git", return_value={"success": True, "output": "* main\n  feature"}):
                    res = git_branch()
                    self.assertTrue(res["success"])
                    self.assertIn("* main", res["branches"])

                # Test git_diff
                with patch("tools.git_tools._run_git", return_value={"success": True, "output": "+ new code"}):
                    res = git_diff()
                    self.assertTrue(res["success"])
                    self.assertIn("+ new code", res["diff"])
                    self.assertFalse(res["truncated"])

                # Test git_diff truncation
                long_diff = "x" * (MAX_DIFF_CHARS + 500)
                with patch("tools.git_tools._run_git", return_value={"success": True, "output": long_diff}):
                    res = git_diff()
                    self.assertTrue(res["success"])
                    self.assertTrue(res["truncated"])

                # Test git_commit validation
                res_empty_msg = git_commit("")
                self.assertFalse(res_empty_msg["success"])

                res_long_msg = git_commit("a" * 501)
                self.assertFalse(res_long_msg["success"])

                with patch("tools.git_tools._run_git", return_value={"success": True, "output": "[main 12345] feat: update"}):
                    res = git_commit("feat: update")
                    self.assertTrue(res["success"])
                    self.assertIn("[main 12345]", res["result"])


if __name__ == "__main__":
    unittest.main()
