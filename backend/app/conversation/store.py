"""
内存会话存储模块。

使用 dict 存储多轮对话的历史消息，支持 TTL 自动清理和线程安全。
每条会话存储格式：
{
    "history": [
        {"role": "user",    "content": "用户问题"},
        {"role": "assistant", "sql": "...", "explanation": "...",
         "chart_type": "bar", "result_summary": "..."},
        ...
    ],
    "last_access": monotonic_timestamp,
}
"""

import logging
import threading
import time
from typing import Any

logger = logging.getLogger("askbi.conversation")

# 默认 TTL：30 分钟无访问则自动清理
_TTL_SECONDS = 30 * 60

# 清理检查间隔：5 分钟
_CLEANUP_INTERVAL = 5 * 60


class ConversationStore:
    """内存会话存储，支持 TTL 清理和线程安全。"""

    def __init__(self, ttl: int = _TTL_SECONDS) -> None:
        self._ttl = ttl
        self._lock = threading.Lock()
        self._store: dict[str, dict[str, Any]] = {}
        self._last_cleanup = time.monotonic()

    # ── 内部清理 ──────────────────────────

    def _cleanup(self) -> None:
        """定期清理过期会话，避免内存泄漏。"""
        now = time.monotonic()
        if now - self._last_cleanup < _CLEANUP_INTERVAL:
            return
        expired = [
            sid for sid, s in self._store.items()
            if now - s["last_access"] > self._ttl
        ]
        for sid in expired:
            del self._store[sid]
            logger.info("  cleaned up expired session: %s", sid[:8])
        if expired:
            logger.info("  cleanup: removed %d expired sessions, %d active remain",
                        len(expired), len(self._store))
        self._last_cleanup = now

    # ── 公开接口 ──────────────────────────

    def get_history(self, session_id: str) -> list[dict]:
        """获取会话历史记录。

        如果 session_id 为空或不存在，返回空列表。
        每次访问会刷新 last_access 时间戳。
        """
        if not session_id:
            return []
        with self._lock:
            self._cleanup()
            session = self._store.get(session_id)
            if session is not None:
                session["last_access"] = time.monotonic()
                logger.debug("  session %s: history %d turns",
                             session_id[:8], len(session["history"]) // 2)
                return list(session["history"])
            logger.debug("  session %s: not found (new)", session_id[:8])
            return []

    def append_turn(self, session_id: str, user_msg: str, assistant_msg: dict) -> None:
        """追加一轮对话。

        如果 session_id 不存在，自动创建新会话。
        assistant_msg 包含 sql / explanation / chart_type / result_summary 等字段。
        """
        if not session_id:
            logger.warning("  append_turn called with empty session_id")
            return
        with self._lock:
            self._cleanup()
            now = time.monotonic()
            if session_id not in self._store:
                self._store[session_id] = {
                    "history": [],
                    "last_access": now,
                }
                logger.info("  session %s: created", session_id[:8])
            session = self._store[session_id]
            session["last_access"] = now
            session["history"].append({"role": "user", "content": user_msg})
            session["history"].append({"role": "assistant", **assistant_msg})
            turn_num = len(session["history"]) // 2
            logger.info("  session %s: turn %d appended (history=%d entries)",
                        session_id[:8], turn_num, len(session["history"]))

    def clear_session(self, session_id: str) -> None:
        """清空并删除指定会话。"""
        if not session_id:
            return
        with self._lock:
            removed = self._store.pop(session_id, None)
            if removed is not None:
                logger.info("  session cleared: %s (%d turns)",
                            session_id[:8], len(removed["history"]) // 2)
            else:
                logger.debug("  session %s: not found for clear", session_id[:8])

    @property
    def active_sessions(self) -> int:
        """当前活跃（未过期）的会话数。"""
        with self._lock:
            self._cleanup()
            return len(self._store)

    @property
    def session_count(self) -> int:
        """同 active_sessions，兼容性别名。"""
        return self.active_sessions
