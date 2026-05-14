"""
内存 + JSON 文件双存储会话模块。

使用 dict + JSON 文件持久化存储多轮对话的历史消息，支持 TTL 自动清理和线程安全。
每条会话存储格式：
{
    "history": [
        {"role": "user",    "content": "用户问题"},
        {"role": "assistant", "sql": "...", "explanation": "...",
         "chart_type": "bar", "result_summary": "..."},
        ...
    ],
    "last_access": unix_timestamp,
    "title": "会话标题（首条消息前 20 字）",
}
"""

import json
import logging
import os
import threading
import time
from typing import Any

logger = logging.getLogger("askbi.conversation")

# 默认 TTL：30 分钟无访问则自动清理
_TTL_SECONDS = 30 * 60

# 清理检查间隔：5 分钟
_CLEANUP_INTERVAL = 5 * 60

# 持久化路径（相对 backend/ 根目录）
_PERSIST_PATH = os.path.join("data", "conversations.json")


class ConversationStore:
    """内存 + JSON 文件双存储会话，支持 TTL 清理和线程安全。"""

    def __init__(self, ttl: int = _TTL_SECONDS,
                 persist_path: str = _PERSIST_PATH) -> None:
        self._ttl = ttl
        self._lock = threading.Lock()
        self._store: dict[str, dict[str, Any]] = {}
        self._persist_path = persist_path
        # 初始为 0，确保第一次操作时触发清理（处理进程重启后文件中的过期会话）
        self._last_cleanup = 0.0
        self._load_from_file()

    # ── 文件持久化 ─────────────────────────

    def _ensure_data_dir(self) -> None:
        """确保 data/ 目录存在。"""
        dirpath = os.path.dirname(self._persist_path)
        if dirpath and not os.path.exists(dirpath):
            os.makedirs(dirpath, exist_ok=True)
            logger.info("  created data directory: %s", dirpath)

    def _load_from_file(self) -> None:
        """启动时从 JSON 文件恢复会话历史。"""
        if not os.path.exists(self._persist_path):
            logger.debug("  persist file not found, starting fresh: %s",
                         self._persist_path)
            return
        try:
            with open(self._persist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            now = time.time()
            loaded = 0
            for sid, session in data.items():
                # 跳过过期会话
                if now - session.get("last_access", 0) > self._ttl:
                    continue
                self._store[sid] = session
                loaded += 1
            logger.info("  loaded %d sessions from %s", loaded, self._persist_path)
        except Exception as e:
            logger.warning("  failed to load sessions from %s: %s",
                           self._persist_path, e)

    def _save_to_file(self) -> None:
        """将会话持久化到 JSON 文件。调用者必须持有 self._lock。"""
        data = {}
        for sid, s in self._store.items():
            data[sid] = {
                "history": s["history"],
                "last_access": s["last_access"],
                "title": s.get("title", ""),
            }
        if not data:
            # 如果没有会话，删除文件
            try:
                if os.path.exists(self._persist_path):
                    os.remove(self._persist_path)
                    logger.info("  removed empty persist file")
            except Exception as e:
                logger.warning("  failed to remove empty persist file: %s", e)
            return
        self._ensure_data_dir()
        tmp_path = self._persist_path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._persist_path)
        except Exception as e:
            logger.error("  failed to persist sessions: %s", e)

    # ── 内部清理 ──────────────────────────

    def _cleanup(self) -> None:
        """定期清理过期会话，从内存和文件同时删除。"""
        now = time.time()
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
            self._save_to_file()
        self._last_cleanup = now

    # ── 公开接口 ──────────────────────────

    def get_history(self, session_id: str) -> list[dict]:
        """获取会话历史记录。

        如果 session_id 为空或不存在，返回空列表。
        每次访问会刷新 last_access 时间戳。
        先从内存查，miss 则尝试从文件加载。
        """
        if not session_id:
            return []
        with self._lock:
            self._cleanup()
            session = self._store.get(session_id)
            if session is not None:
                session["last_access"] = time.time()
                logger.debug("  session %s: history %d entries",
                             session_id[:8], len(session["history"]))
                return list(session["history"])
            logger.debug("  session %s: not found (new)", session_id[:8])
            return []

    def append_turn(self, session_id: str, user_msg: str,
                    assistant_msg: dict) -> None:
        """追加一轮对话。

        如果 session_id 不存在，自动创建新会话。
        assistant_msg 包含 sql / explanation / chart_type / result_summary 等字段。
        每次追加后同步写入文件。
        """
        if not session_id:
            logger.warning("  append_turn called with empty session_id")
            return
        with self._lock:
            self._cleanup()
            now = time.time()
            if session_id not in self._store:
                self._store[session_id] = {
                    "history": [],
                    "last_access": now,
                    "title": "",
                }
                logger.info("  session %s: created", session_id[:8])
            session = self._store[session_id]
            session["last_access"] = now
            # 如果是第一条用户消息，设置标题
            if not session["history"] and user_msg:
                session["title"] = user_msg[:20]
            session["history"].append({"role": "user", "content": user_msg})
            session["history"].append({"role": "assistant", **assistant_msg})
            turn_num = len(session["history"]) // 2
            logger.info("  session %s: turn %d appended (history=%d entries)",
                        session_id[:8], turn_num, len(session["history"]))
            self._save_to_file()

    def clear_session(self, session_id: str) -> None:
        """清空并删除指定会话，同步从文件删除。"""
        if not session_id:
            return
        with self._lock:
            removed = self._store.pop(session_id, None)
            if removed is not None:
                self._save_to_file()
                logger.info("  session cleared: %s (%d turns)",
                            session_id[:8], len(removed["history"]) // 2)
            else:
                logger.debug("  session %s: not found for clear", session_id[:8])

    def list_sessions(self) -> list[dict]:
        """返回所有会话列表，按最后访问时间倒序。

        每个条目包含：id, title, message_count, updated_at
        """
        with self._lock:
            self._cleanup()
            sessions = []
            for sid, s in self._store.items():
                sessions.append({
                    "id": sid,
                    "title": s.get("title", ""),
                    "message_count": len(s["history"]),
                    "updated_at": int(s["last_access"]),
                })
            sessions.sort(key=lambda x: x["updated_at"], reverse=True)
            return sessions

    def get_session(self, session_id: str) -> dict | None:
        """获取指定会话的完整数据，刷新访问时间。"""
        if not session_id:
            return None
        with self._lock:
            self._cleanup()
            session = self._store.get(session_id)
            if session is not None:
                session["last_access"] = time.time()
                return {
                    "history": list(session["history"]),
                    "title": session.get("title", ""),
                    "message_count": len(session["history"]),
                }
            return None

    def rename_session(self, session_id: str, new_title: str) -> bool:
        """重命名会话。成功返回 True，会话不存在返回 False。"""
        if not session_id:
            return False
        with self._lock:
            session = self._store.get(session_id)
            if session is None:
                logger.debug("  session %s: not found for rename", session_id[:8])
                return False
            session["title"] = new_title
            self._save_to_file()
            logger.info("  session %s: renamed to %s", session_id[:8], new_title)
            return True

    @property
    def active_sessions(self) -> int:
        """当前活跃（未过期）的会话数。"""
        with self._lock:
            self._cleanup()
            return len(self._store)
