import os
import subprocess


APP_ALLOWLIST = {
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ],

    "notepad": [
        r"C:\Windows\System32\notepad.exe"
    ],

    "vscode": [
        os.path.expandvars(
            r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"
        )
    ]
}


def open_application(app_name):
    try:
        app_name = app_name.strip().lower()

        if app_name not in APP_ALLOWLIST:
            from memory.memory_service import get_alias
            alias = get_alias(app_name)
            if alias.get("found") and alias["alias"]["target_type"] == "application":
                app_name = alias["alias"]["target_value"].lower()

        if app_name not in APP_ALLOWLIST:
            return {
                "success": False,
                "error": "Ứng dụng không nằm trong allowlist."
            }

        for path in APP_ALLOWLIST[app_name]:
            if os.path.exists(path):

                subprocess.Popen(
                    [path],
                    shell=False
                )

                return {
                    "success": True,
                    "app": app_name
                }

        return {
            "success": False,
            "error": "Không tìm thấy ứng dụng."
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    print(open_application("chrome"))
