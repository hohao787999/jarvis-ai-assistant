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
            from tools.app_tools import APP_ALLOWLIST, resolve_app_entry, _is_blocked_name_or_path
            target_value = target_value.lower()
            if _is_blocked_name_or_path(target_value) or (target_value not in APP_ALLOWLIST and not resolve_app_entry(target_value)):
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
# GENERAL MEMORY & HYBRID SEMANTIC RAG
# ======================================

import math
import re

_VI_CONCEPT_CLUSTERS = [
    {"tên", "ten", "danh xưng", "gọi tôi", "chủ nhân", "user_name", "name"},
    {"đồ uống", "nước uống", "thức uống", "uống", "cà phê", "cafe", "coffee", "trà", "tra", "sữa", "bia", "nước"},
    {"đồ ăn", "món ăn", "ăn", "phở", "bún", "cơm", "lẩu", "nướng", "ẩm thực"},
    {"nơi ở", "địa chỉ", "nhà", "sống ở", "quận", "tp", "thành phố", "phường", "quê"},
    {"sở thích", "yêu thích", "thích", "ưa thích", "đam mê", "hobby", "preference"},
    {"công việc", "nghề", "lập trình", "code", "dự án", "project", "công ty", "trường"},
    {"sinh nhật", "ngày sinh", "tuổi", "birthday"},
    {"liên hệ", "email", "gmail", "số điện thoại", "sdt", "zalo"},
]


def _compute_semantic_features(text: str) -> dict:
    """Tính toán vector đặc trưng ngữ nghĩa nhẹ (từ khóa + cụm khái niệm + char n-grams) cho tiếng Việt."""
    s = (text or "").lower().strip()
    words = re.findall(r'\w+', s)
    features = {}
    for w in words:
        if len(w) >= 2:
            features[f"w:{w}"] = features.get(f"w:{w}", 0.0) + 1.5
    # Bigrams
    for i in range(len(words) - 1):
        bg = f"{words[i]}_{words[i+1]}"
        features[f"bg:{bg}"] = features.get(f"bg:{bg}", 0.0) + 2.0
    # Concept cluster expansion
    for idx, cluster in enumerate(_VI_CONCEPT_CLUSTERS):
        if any(term in s for term in cluster):
            features[f"concept:{idx}"] = 2.5
    # Normalize L2
    norm = math.sqrt(sum(v * v for v in features.values())) or 1.0
    return {k: round(v / norm, 4) for k, v in features.items()}


def _cosine_dict(vec_a: dict, vec_b: dict) -> float:
    if not vec_a or not vec_b:
        return 0.0
    common = set(vec_a.keys()) & set(vec_b.keys())
    return sum(vec_a[k] * vec_b[k] for k in common)


def save_memory(
    key,
    value,
    category="general"
):
    try:
        key = key.strip()
        value = str(value).strip()
        if not key or not value:
            return {"success": False, "error": "Key và value không được để trống."}

        initialize_database()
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

        # Lưu vector đặc trưng ngữ nghĩa vào bảng memory_vectors (Phase 3 Hybrid RAG)
        try:
            combined_text = f"{key.replace('_', ' ')}: {value} ({category})"
            vec_json = json.dumps(_compute_semantic_features(combined_text), ensure_ascii=False)
            cursor.execute(
                """
                INSERT INTO memory_vectors (source_type, source_id, title, text_content, embedding_json, updated_at)
                VALUES ('memory', ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(source_type, source_id)
                DO UPDATE SET
                    title = excluded.title,
                    text_content = excluded.text_content,
                    embedding_json = excluded.embedding_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key, key, combined_text, vec_json)
            )
        except Exception:
            pass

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
        try:
            cursor.execute("DELETE FROM memory_vectors WHERE source_type = 'memory' AND source_id = ?", (key,))
        except Exception:
            pass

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


def search_memories(query=""):
    """
    Tìm kiếm bộ nhớ lai (Hybrid Search):
      1. Khớp từ khóa trực tiếp SQL LIKE
      2. Tìm kiếm tương đồng ngữ nghĩa & khái niệm (Semantic Vector & Concept Matching)
    """
    try:
        q = str(query).strip()
        connection = get_connection()
        cursor = connection.cursor()
        if not q:
            cursor.execute("SELECT * FROM memories ORDER BY updated_at DESC LIMIT 10")
            rows = cursor.fetchall()
            connection.close()
            return {
                "success": True,
                "memories": [dict(row) for row in rows]
            }

        cursor.execute(
            "SELECT * FROM memories WHERE key LIKE ? OR value LIKE ? ORDER BY updated_at DESC LIMIT 10",
            (f"%{q}%", f"%{q}%")
        )
        direct_rows = [dict(row) for row in cursor.fetchall()]
        seen_keys = {r["key"] for r in direct_rows}

        # Bổ sung kết quả theo tương đồng ngữ nghĩa nếu người dùng hỏi khác từ khóa
        cursor.execute("SELECT * FROM memories ORDER BY updated_at DESC LIMIT 100")
        all_rows = [dict(row) for row in cursor.fetchall()]
        connection.close()

        q_vec = _compute_semantic_features(q)
        scored = []
        for r in all_rows:
            if r["key"] in seen_keys:
                continue
            cand_text = f"{r['key'].replace('_', ' ')} {r['value']} {r.get('category', '')}"
            cand_vec = _compute_semantic_features(cand_text)
            sim = _cosine_dict(q_vec, cand_vec)
            if sim >= 0.18:
                scored.append((sim, r))

        scored.sort(key=lambda x: x[0], reverse=True)
        combined = direct_rows + [r for _, r in scored[:max(0, 10 - len(direct_rows))]]

        return {
            "success": True,
            "memories": combined
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def auto_extract_memory_facts(user_message: str) -> list:
    """
    Tự động rút trích thông tin cá nhân/thói quen của người dùng từ câu trò chuyện tự nhiên
    mà không cần người dùng gõ lệnh 'Ghi nhớ:'.
    """
    if not isinstance(user_message, str) or len(user_message.strip()) < 6:
        return []

    text = user_message.strip()
    lower = text.lower()
    # Bỏ qua câu hỏi
    if "?" in text or any(w in lower for w in ["là gì", "bao nhiêu", "không", "chưa", "ở đâu", "nào"]):
        return []

    patterns = [
        (r"(?:tên\s+(?:của\s+)?tôi|mình\s+tên)\s+là\s+([^\.,!;\n]{2,40})", "user_name", "profile"),
        (r"tôi\s+(?:rất\s+)?thích\s+(?:uống\s+|ăn\s+)?([^\.,!;\n]{2,60})", "user_preference", "preference"),
        (r"tôi\s+(?:đang\s+)?(?:sống|ở)\s+tại\s+([^\.,!;\n]{2,60})", "user_location", "profile"),
        (r"sinh\s+nhật\s+(?:của\s+)?tôi\s+là\s+([^\.,!;\n]{2,40})", "user_birthday", "profile"),
        (r"email\s+(?:của\s+)?tôi\s+là\s+([^\s,;]{5,60})", "user_email", "contact"),
    ]

    extracted = []
    for pat, key_name, cat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            if val:
                res = save_memory(key_name, val, category=cat)
                if res.get("success"):
                    extracted.append({"key": key_name, "value": val, "category": cat})
    return extracted
