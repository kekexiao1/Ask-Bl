import apiClient from "./client";
import type { QueryResult, SessionItem } from "../types";

export async function sendQueryStream(
  query: string,
  sessionId: string,
  onStep: (current: number, total: number, message: string) => void,
  signal?: AbortSignal,
): Promise<QueryResult> {
  // ── 合并超时与外部取消信号 ──
  const ctrl = new AbortController();
  const TIMEOUT_MS = 120_000;
  let isTimeout = false;

  const timer = setTimeout(() => {
    isTimeout = true;
    ctrl.abort();
  }, TIMEOUT_MS);

  if (signal) {
    if (signal.aborted) {
      ctrl.abort();
    } else {
      signal.addEventListener("abort", () => ctrl.abort(), { once: true });
    }
  }

  try {
    const response = await fetch("/api/query/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, session_id: sessionId }),
      signal: ctrl.signal,
    });

    if (!response.ok || !response.body) {
      throw new Error(`流式请求失败 (${response.status})`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.trim()) continue;
        try {
          const msg = JSON.parse(line);
          if (msg.type === "step") {
            onStep(msg.current, msg.total, msg.message);
          } else if (msg.type === "result") {
            return msg as QueryResult;
          } else if (msg.type === "error") {
            throw {
              success: false,
              error: msg.message,
              elapsed_ms: msg.elapsed_ms ?? 0,
              sql_elapsed_ms: msg.sql_elapsed_ms ?? 0,
            };
          }
        } catch (e) {
          if (e && typeof e === "object" && "success" in e) throw e;
          console.warn("parse stream line:", line, e);
        }
      }
    }
    throw new Error("流式响应意外结束");
  } catch (err) {
    if ((err as any)?.name === "AbortError") {
      if (isTimeout) throw new Error("请求超时，请检查后端服务或数据库连接");
      throw err;
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export async function validateSql(sql: string): Promise<boolean> {
  const res = await apiClient.post<{ valid: boolean }>("/api/validate-sql", {
    sql,
  });
  return res.data.valid;
}

export async function updateSettings(
  settings: Record<string, unknown>,
): Promise<void> {
  await apiClient.post("/api/settings/update", settings);
}

export interface BackendSettings {
  db_host: string;
  db_port: number;
  db_user: string;
  db_password: string;
  db_database: string;
  sql_max_rows: number;
  sql_timeout_seconds: number;
}

export async function fetchSettings(): Promise<BackendSettings> {
  const res = await apiClient.get<BackendSettings>("/api/settings");
  return res.data;
}

// ── 会话管理 API ─────────────────────────

export async function fetchSessions(): Promise<SessionItem[]> {
  const res = await apiClient.get<{ sessions: SessionItem[] }>("/api/sessions");
  return res.data.sessions;
}

export async function fetchSessionHistory(sessionId: string): Promise<any[]> {
  const res = await apiClient.get<{ messages: any[] }>(`/api/sessions/${sessionId}`);
  return res.data.messages || [];
}

export async function deleteSession(sessionId: string): Promise<void> {
  await apiClient.delete(`/api/sessions/${sessionId}`);
}

export async function renameSession(sessionId: string, title: string): Promise<void> {
  await apiClient.put(`/api/sessions/${sessionId}/rename`, { title });
}
