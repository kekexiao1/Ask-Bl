import { create } from "zustand";
import type { Message } from "../types";

function genId(): string {
  return crypto.randomUUID();
}

interface ChatState {
  messages: Message[];
  currentSessionId: string;
  isLoading: boolean;

  addMessage: (msg: Omit<Message, "id" | "timestamp">) => Message;
  updateMessage: (id: string, partial: Partial<Message>) => void;
  clearHistory: () => void;
  setLoading: (v: boolean) => void;
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  currentSessionId: genId(),
  isLoading: false,

  addMessage: (msg) => {
    const full: Message = { ...msg, id: genId(), timestamp: Date.now() };
    set((s) => ({ messages: [...s.messages, full] }));
    return full;
  },

  updateMessage: (id, partial) => {
    set((s) => ({
      messages: s.messages.map((m) => (m.id === id ? { ...m, ...partial } : m)),
    }));
  },

  clearHistory: () => {
    set({ messages: [], currentSessionId: genId() });
  },

  setLoading: (v) => set({ isLoading: v }),
}));
