import { create } from "zustand";
import type { Message, SessionItem } from "../types";
import {
  fetchSessions,
  fetchSessionHistory,
  deleteSession as apiDeleteSession,
  renameSession as apiRenameSession,
} from "../api/query";

function genId(): string {
  return crypto.randomUUID();
}

// ── localStorage 恢复 ─────────────────────

const savedSessionId = localStorage.getItem("askbi_session_id") || (() => {
  const id = genId();
  localStorage.setItem("askbi_session_id", id);
  return id;
})();
const savedMessages: Message[] = (() => {
  try {
    const raw = localStorage.getItem("askbi_messages");
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
})();

// ── 后端历史格式 → 前端 Message ──────────

function convertHistoryToMessages(history: any[]): Message[] {
  const messages: Message[] = [];
  for (const entry of history) {
    if (entry.role === "user") {
      messages.push({
        id: genId(),
        role: "user",
        content: entry.content || "",
        timestamp: Date.now(),
        status: "success",
      });
    } else if (entry.role === "assistant") {
      messages.push({
        id: genId(),
        role: "assistant",
        content: entry.explanation || entry.result_summary || "",
        timestamp: Date.now(),
        status: "success",
        result: {
          success: true,
          sql: entry.sql || "",
          explanation: entry.explanation || "",
          history_summary: entry.result_summary || "",
          elapsed_ms: 0,
          sql_elapsed_ms: 0,
        },
      });
    }
  }
  return messages;
}

// ── Store 接口 ────────────────────────────

interface ChatState {
  messages: Message[];
  currentSessionId: string;
  sessions: SessionItem[];
  isLoading: boolean;

  addMessage: (msg: Omit<Message, "id" | "timestamp">) => Message;
  updateMessage: (id: string, partial: Partial<Message>) => void;
  clearHistory: () => void;
  setLoading: (v: boolean) => void;

  // 新方法
  loadSessions: () => Promise<void>;
  switchSession: (id: string) => Promise<void>;
  deleteSession: (id: string) => Promise<void>;
  renameSession: (id: string, title: string) => Promise<void>;
  newSession: () => void;
}

// ── Store 实现 ────────────────────────────

export const useChatStore = create<ChatState>((set, get) => ({
  // ── 初始状态 ──
  messages: savedMessages,
  currentSessionId: savedSessionId,
  sessions: [],
  isLoading: false,

  // ── 现有方法（增强持久化） ──

  addMessage: (msg) => {
    const full: Message = { ...msg, id: genId(), timestamp: Date.now() };
    set((s) => {
      const wasEmpty = s.messages.length === 0;
      const newMessages = [...s.messages, full];
      // 持久化到 localStorage
      localStorage.setItem("askbi_messages", JSON.stringify(newMessages));
      // 如果是从空会话发出的第一条消息，刷新会话列表
      if (wasEmpty) {
        setTimeout(() => {
          useChatStore.getState().loadSessions();
        }, 0);
      }
      return { messages: newMessages };
    });
    return full;
  },

  updateMessage: (id, partial) => {
    set((s) => {
      const newMessages = s.messages.map((m) =>
        m.id === id ? { ...m, ...partial } : m,
      );
      // 同步更新 localStorage 缓存
      localStorage.setItem("askbi_messages", JSON.stringify(newMessages));
      // 查询完成后刷新会话列表
      if (partial.status === "success" || partial.status === "error") {
        setTimeout(() => {
          useChatStore.getState().loadSessions();
        }, 100);
      }
      return { messages: newMessages };
    });
  },

  clearHistory: () => {
    const newId = genId();
    localStorage.setItem("askbi_session_id", newId);
    localStorage.removeItem("askbi_messages");
    set({ messages: [], currentSessionId: newId });
  },

  setLoading: (v) => set({ isLoading: v }),

  // ── 新增方法 ──

  loadSessions: async () => {
    try {
      const sessions = await fetchSessions();
      set({ sessions });
    } catch (err) {
      console.warn("loadSessions failed:", err);
    }
  },

  switchSession: async (id: string) => {
    if (id === get().currentSessionId) return;
    set({ currentSessionId: id, messages: [], isLoading: true });
    localStorage.setItem("askbi_session_id", id);
    try {
      const rawHistory = await fetchSessionHistory(id);
      if (rawHistory && rawHistory.length > 0) {
        const messages = convertHistoryToMessages(rawHistory);
        set({ messages });
        localStorage.setItem("askbi_messages", JSON.stringify(messages));
      } else {
        // 服务端无历史，清空本地缓存
        localStorage.removeItem("askbi_messages");
      }
    } catch (err) {
      console.warn("switchSession failed:", err);
      localStorage.removeItem("askbi_messages");
    } finally {
      set({ isLoading: false });
      // 刷新会话列表
      get().loadSessions();
    }
  },

  deleteSession: async (id: string) => {
    try {
      await apiDeleteSession(id);
      const state = get();
      // 如果删除的是当前会话，切换到新会话
      if (id === state.currentSessionId) {
        get().newSession();
      }
      // 刷新会话列表
      await get().loadSessions();
    } catch (err) {
      console.warn("deleteSession failed:", err);
    }
  },

  renameSession: async (id: string, title: string) => {
    try {
      await apiRenameSession(id, title);
      // 刷新会话列表
      await get().loadSessions();
    } catch (err) {
      console.warn("renameSession failed:", err);
    }
  },

  newSession: () => {
    const newId = genId();
    localStorage.setItem("askbi_session_id", newId);
    localStorage.removeItem("askbi_messages");
    set({ currentSessionId: newId, messages: [] });
    // 刷新会话列表（新建的会话将在第一条消息后才出现在后端）
    get().loadSessions();
  },
}));

// ── 初始化函数（在 App 启动时调用） ──────

export async function initChatStore() {
  const state = useChatStore.getState();
  // 1. 加载会话列表
  await state.loadSessions();
  // 2. 尝试从服务端同步当前会话
  try {
    const rawHistory = await fetchSessionHistory(state.currentSessionId);
    if (rawHistory && rawHistory.length > 0) {
      const messages = convertHistoryToMessages(rawHistory);
      useChatStore.setState({ messages });
      localStorage.setItem("askbi_messages", JSON.stringify(messages));
    }
    // 如果服务端没有当前会话的历史，保留本地缓存的消息
  } catch {
    // 服务端错误，保留本地缓存
  }
}
