import json
from pathlib import Path

from memory.database import (
    get_connection,
    initialize_database
)




# ======================================
# ALIAS
# ======================================

def save_alias(
    alias,
    target_type,
    target_value
):
    try:
        alias = alias.strip().lower()
        target_type = target_type.strip().lower()
        target_value = target_value.strip()

        if target_type not in {"application", "project"}:
            return {"success": False, "error": "Loại alias phải là application hoặc project."}
        if target_type == "application":
            from tools.app_tools import APP_ALLOWLIST
            target_value = target_value.lower()
            if target_value not in APP_ALLOWLIST:
                return {"success": False, "error": "Ứng dụng không nằm trong allowlist."}
        else:
            project = get_project(target_value)
            if not project.get("found"):
                return {"success": False, "error": "Project đích chưa được lưu."}
            target_value = project["project"]["name"]

        if not alias:
            return {
                "success": False,
                "error": "Alias không được để trống."
            }

        if not target_value:
            return {
                "success": False,
                "error": "Target không được để trống."
            }

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO aliases (
                alias,
                target_type,
                target_value
            )
            VALUES (?, ?, ?)

            ON CONFLICT(alias)
            DO UPDATE SET
                target_type = excluded.target_type,
                target_value = excluded.target_value,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                alias,
                target_type,
                target_value
            )
        )

        connection.commit()
        connection.close()

        return {
            "success": True,
            "alias": alias,
            "target_type": target_type,
            "target_value": target_value
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_alias(alias):
    try:
        alias = alias.strip().lower()

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM aliases
            WHERE alias = ?
            """,
            (alias,)
        )

        row = cursor.fetchone()

        connection.close()

        if row is None:
            return {
                "success": False,
                "found": False
            }

        return {
            "success": True,
            "found": True,
            "alias": dict(row)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def list_aliases():
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM aliases
            ORDER BY alias ASC
            """
        )

        rows = cursor.fetchall()

        connection.close()

        return {
            "success": True,
            "aliases": [
                dict(row)
                for row in rows
            ]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def delete_alias(alias):
    try:
        alias = alias.strip().lower()

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM aliases
            WHERE alias = ?
            """,
            (alias,)
        )

        deleted = cursor.rowcount

        connection.commit()
        connection.close()

        return {
            "success": True,
            "deleted": deleted > 0
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ======================================
# PROJECTS
# ======================================

def save_project(
    name,
    path,
    project_type=None
):
    try:
        name = name.strip()
        path = path.strip()

        if not name or not Path(path).is_absolute() or not Path(path).is_dir():
            return {"success": False, "error": "Tên không được rỗng; đường dẫn phải là thư mục tuyệt đối có thật."}
        path = str(Path(path).resolve())
        project_type = project_type.strip().lower() if project_type else None
        existing = get_project(name)
        if existing.get("found"):
            name = existing["project"]["name"]

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO projects (
                name,
                path,
                project_type
            )
            VALUES (?, ?, ?)

            ON CONFLICT(name)
            DO UPDATE SET
                path = excluded.path,
                project_type = excluded.project_type,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                name,
                path,
                project_type
            )
        )

        connection.commit()
        connection.close()

        return {
            "success": True,
            "name": name,
            "path": path,
            "project_type": project_type
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_project(name):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM projects
            WHERE LOWER(name) = LOWER(?)
            """,
            (name,)
        )

        row = cursor.fetchone()

        connection.close()

        if row is None:
            return {
                "success": False,
                "found": False
            }

        return {
            "success": True,
            "found": True,
            "project": dict(row)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def list_projects():
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM projects
            ORDER BY
                CASE
                    WHEN last_opened IS NULL THEN 1
                    ELSE 0
                END,
                last_opened DESC,
                name ASC
            """
        )

        rows = cursor.fetchall()

        connection.close()

        return {
            "success": True,
            "projects": [
                dict(row)
                for row in rows
            ]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def update_project_last_opened(name):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE projects
            SET
                last_opened = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE LOWER(name) = LOWER(?)
            """,
            (name,)
        )

        updated = cursor.rowcount

        connection.commit()
        connection.close()

        return {
            "success": True,
            "updated": updated > 0
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_last_opened_project(
    project_type=None
):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        if project_type:

            cursor.execute(
                """
                SELECT *
                FROM projects
                WHERE LOWER(project_type) = LOWER(?)
                AND last_opened IS NOT NULL
                ORDER BY last_opened DESC, id DESC
                LIMIT 1
                """,
                (project_type,)
            )

        else:

            cursor.execute(
                """
                SELECT *
                FROM projects
                WHERE last_opened IS NOT NULL
                ORDER BY last_opened DESC, id DESC
                LIMIT 1
                """
            )

        row = cursor.fetchone()

        connection.close()

        if row is None:
            return {
                "success": False,
                "found": False
            }

        return {
            "success": True,
            "found": True,
            "project": dict(row)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def delete_project(name):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM projects
            WHERE LOWER(name) = LOWER(?)
            """,
            (name,)
        )

        deleted = cursor.rowcount

        connection.commit()
        connection.close()

        return {
            "success": True,
            "deleted": deleted > 0
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ======================================
# TOOL HISTORY
# ======================================

def log_tool_execution(
    tool_name,
    arguments,
    success,
    result_summary=None
):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO tool_history (
                tool_name,
                arguments,
                success,
                result_summary
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                tool_name,
                json.dumps(
                    arguments,
                    ensure_ascii=False
                ),
                1 if success else 0,
                result_summary
            )
        )

        connection.commit()
        connection.close()

        return {
            "success": True
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_tool_history(limit=20):
    try:
        limit = int(limit)

        if limit < 1:
            limit = 1

        if limit > 100:
            limit = 100

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM tool_history
            ORDER BY executed_at DESC
            LIMIT ?
            """,
            (limit,)
        )

        rows = cursor.fetchall()

        connection.close()

        return {
            "success": True,
            "history": [
                dict(row)
                for row in rows
            ]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def clear_tool_history():
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM tool_history
            """
        )

        connection.commit()
        connection.close()

        return {
            "success": True
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ======================================
# GENERAL MEMORY
# ======================================

def save_memory(
    key,
    value,
    category="general"
):
    try:
        key = key.strip()

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO memories (
                key,
                value,
                category
            )
            VALUES (?, ?, ?)

            ON CONFLICT(key)
            DO UPDATE SET
                value = excluded.value,
                category = excluded.category,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                key,
                value,
                category
            )
        )

        connection.commit()
        connection.close()

        return {
            "success": True,
            "key": key
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_memory(key):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM memories
            WHERE key = ?
            """,
            (key,)
        )

        row = cursor.fetchone()

        connection.close()

        if row is None:
            return {
                "success": False,
                "found": False
            }

        return {
            "success": True,
            "found": True,
            "memory": dict(row)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def list_memories():
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM memories
            ORDER BY updated_at DESC
            """
        )

        rows = cursor.fetchall()

        connection.close()

        return {
            "success": True,
            "memories": [
                dict(row)
                for row in rows
            ]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def delete_memory(key):
    try:
        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM memories
            WHERE key = ?
            """,
            (key,)
        )

        deleted = cursor.rowcount

        connection.commit()
        connection.close()

        return {
            "success": True,
            "deleted": deleted > 0
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
