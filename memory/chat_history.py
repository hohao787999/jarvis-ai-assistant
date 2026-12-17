"""
Chat History Management for Jarvis Butler.
Persists conversation history in SQLite database.
"""
from datetime import datetime
import logging
import sqlite3
from memory.database import get_connection

logger = logging.getLogger("AI_Assistant")


def init_chat_table():
    try:
        conn = get_connection()
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT NOT NULL,
                    message TEXT NOT NULL,
                    tool_used TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        conn.close()
    except Exception as exc:
        logger.error("Failed to initialize chat_history table: %s", exc)


def add_chat_message(sender: str, message: str, tool_used: str = None) -> int:
    """Lưu tin nhắn vào lịch sử chat."""
    init_chat_table()
    try:
        conn = get_connection()
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO chat_history (sender, message, tool_used, created_at)
                VALUES (?, ?, ?, datetime('now', 'localtime'))
                """,
                (sender, message, tool_used)
            )
            msg_id = cursor.lastrowid
        conn.close()
        return msg_id
    except Exception as exc:
        logger.error("Error saving chat message: %s", exc)
        return -1


def get_chat_history(limit: int = 100) -> list:
    """Lấy danh sách tin nhắn gần nhất theo thứ tự thời gian."""
    init_chat_table()
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, sender, message, tool_used, created_at
            FROM (
                SELECT id, sender, message, tool_used, created_at
                FROM chat_history
                ORDER BY id DESC
                LIMIT ?
            )
            ORDER BY id ASC
            """,
            (limit,)
        )
        rows = cursor.fetchall()
        conn.close()

        results = []
        for r in rows:
            results.append({
                "id": r["id"],
                "sender": r["sender"],
                "message": r["message"],
                "tool_used": r["tool_used"],
                "created_at": r["created_at"]
            })
        return results
    except Exception as exc:
        logger.error("Error fetching chat history: %s", exc)
        return []


def clear_chat_history() -> bool:
    """Xóa toàn bộ lịch sử trò chuyện."""
    init_chat_table()
    try:
        conn = get_connection()
        with conn:
            conn.execute("DELETE FROM chat_history")
        conn.close()
        logger.info("Cleared chat history")
        return True
    except Exception as exc:
        logger.error("Error clearing chat history: %s", exc)
        return False
