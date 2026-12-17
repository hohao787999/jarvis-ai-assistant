"""Safe Git operations restricted to configured allowed_repositories."""
import json
from pathlib import Path
import subprocess
import os
from paths import get_settings_path

SETTINGS_PATH = get_settings_path()
MAX_DIFF_CHARS = 10000


def _get_allowed_repositories():
    if not SETTINGS_PATH.exists():
        return []
    try:
        config = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        repos = config.get("git", {}).get("allowed_repositories", [])
        return [Path(r).resolve() for r in repos if isinstance(r, str) and r.strip()]
    except Exception:
        return []


def resolve_repo(repo_path=None):
    allowed = _get_allowed_repositories()
    if not allowed:
        raise PermissionError("Chưa có kho lưu trữ nào được cấp quyền trong git.allowed_repositories.")

    if repo_path is None or (isinstance(repo_path, str) and not repo_path.strip()):
        target = allowed[0]
    else:
        target = Path(repo_path).resolve()

    if not target.exists() or not target.is_dir():
        raise ValueError(f"Thư mục không tồn tại: {target}")

    # Kiểm tra target có nằm trong allowlist
    target_str = str(target).casefold()
    is_allowed = False
    for allowed_repo in allowed:
        allowed_str = str(allowed_repo).casefold()
        if target_str == allowed_str:
            is_allowed = True
            break

    if not is_allowed:
        raise PermissionError(f"Kho lưu trữ {target} chưa được cấp quyền truy cập.")

    # Đảm bảo là git repo
    if not (target / ".git").exists():
        raise ValueError(f"Thư mục {target} không phải là một Git repository hợp lệ.")
    git_directory = target / '.git'
    if not git_directory.is_dir() or not git_directory.resolve().is_relative_to(target):
        raise PermissionError('Git directory ngoài repository cần được cấp quyền riêng.')

    return target


def _run_git(args, cwd, timeout=15):
    try:
        environment = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
        cmd = ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
               "-c", "commit.gpgsign=false", "-c", "core.pager=cat", "-C", str(cwd)] + args
        # Even status/diff may invoke clean/process filters from .gitattributes.
        config = subprocess.run(cmd[:-len(args)] + ['config', '--null', '--list'],
                                capture_output=True, timeout=timeout, env=environment,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if config.returncode:
            return {'success': False, 'error': 'Không đọc được cấu hình Git an toàn.'}
        overrides = []
        for entry in config.stdout.decode('utf-8', errors='replace').split('\0'):
            key = entry.split('\n', 1)[0]
            if key.startswith('filter.') and key.rsplit('.', 1)[-1] in {'clean', 'smudge', 'process', 'required'}:
                overrides += ['-c', key + ('=false' if key.endswith('.required') else '=')]
        cmd[1:1] = overrides
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if result.returncode != 0:
            err = result.stderr.strip() or result.stdout.strip() or f"Mã lỗi {result.returncode}"
            return {"success": False, "error": f"Lỗi Git: {err}"}
        return {"success": True, "output": result.stdout.strip()}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Lệnh Git vượt quá {timeout} giây."}
    except Exception as exc:
        return {"success": False, "error": f"Không thể thực thi Git: {exc}"}


def git_status(repo_path=None):
    """Xem trạng thái git status trong kho lưu trữ được phép."""
    try:
        repo = resolve_repo(repo_path)
        res = _run_git(["status", "-s", "-b"], repo)
        if not res["success"]:
            return res
        output = res["output"] or "Thư mục làm việc sạch (working tree clean)."
        return {"success": True, "repo": str(repo), "status": output}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def git_log(repo_path=None, limit=10):
    """Xem danh sách commit gần nhất (tối đa 50 commit)."""
    try:
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("limit phải là số nguyên từ 1 đến 50.")
        repo = resolve_repo(repo_path)
        res = _run_git(["log", f"-n{limit}", "--oneline"], repo)
        if not res["success"]:
            return res
        output = res["output"] or "Chưa có commit nào."
        return {"success": True, "repo": str(repo), "log": output}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def git_branch(repo_path=None):
    """Xem danh sách branch trong kho lưu trữ."""
    try:
        repo = resolve_repo(repo_path)
        res = _run_git(["branch", "-a"], repo)
        if not res["success"]:
            return res
        return {"success": True, "repo": str(repo), "branches": res["output"]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def git_diff(repo_path=None, staged=False):
    """Xem thay đổi mã nguồn (git diff hoặc git diff --staged)."""
    try:
        if type(staged) is not bool:
            raise ValueError("staged phải là boolean.")
        repo = resolve_repo(repo_path)
        args = ["diff", "--no-ext-diff", "--no-textconv"] + (["--staged"] if staged else [])
        res = _run_git(args, repo)
        if not res["success"]:
            return res
        diff_text = res["output"]
        truncated = False
        if len(diff_text) > MAX_DIFF_CHARS:
            diff_text = diff_text[:MAX_DIFF_CHARS] + "\n... [Đã cắt bớt do quá dài]"
            truncated = True
        return {
            "success": True,
            "repo": str(repo),
            "staged": bool(staged),
            "diff": diff_text or "Không có thay đổi nào.",
            "truncated": truncated
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def git_commit(message, repo_path=None):
    """Commit các thay đổi đã stage kèm message (yêu cầu người dùng xác nhận)."""
    try:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("Thông điệp commit không được để trống.")
        if len(message) > 500:
            raise ValueError("Thông điệp commit tối đa 500 ký tự.")
        repo = resolve_repo(repo_path)
        res = _run_git(["commit", "-m", message.strip()], repo)
        if not res["success"]:
            return res
        return {"success": True, "repo": str(repo), "result": res["output"]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
