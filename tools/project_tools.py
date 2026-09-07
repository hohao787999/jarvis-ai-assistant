import os
import subprocess

from memory.memory_service import (
    get_project,
    get_last_opened_project,
    update_project_last_opened
)
from memory.memory_service import get_alias


def open_project(name):
    try:
        result = get_project(
            name
        )

        if not result.get("found"):
            alias = get_alias(name)
            if alias.get("found") and alias["alias"]["target_type"] == "project":
                result = get_project(alias["alias"]["target_value"])

        if not result.get("found"):
            return {
                "success": False,
                "error": "Không tìm thấy project trong memory."
            }

        project = result["project"]

        path = project["path"]

        if not os.path.isdir(path):
            return {
                "success": False,
                "error": "Đường dẫn project không tồn tại."
            }

        subprocess.Popen(
            [
                "explorer.exe",
                path
            ],
            shell=False
        )

        update_project_last_opened(
            project["name"]
        )

        return {
            "success": True,
            "name": project["name"],
            "path": path
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def open_last_project(
    project_type=None
):
    try:
        result = get_last_opened_project(
            project_type
        )

        if not result.get("found"):
            return {
                "success": False,
                "error": (
                    "Không có project đã mở trước đó "
                    "trong memory."
                )
            }

        project = result["project"]

        path = project["path"]

        if not os.path.isdir(path):
            return {
                "success": False,
                "error": "Đường dẫn project không tồn tại."
            }

        subprocess.Popen(
            [
                "explorer.exe",
                path
            ],
            shell=False
        )

        update_project_last_opened(
            project["name"]
        )

        return {
            "success": True,
            "name": project["name"],
            "path": path
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
