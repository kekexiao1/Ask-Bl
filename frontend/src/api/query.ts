import apiClient from "./client";
import type { QueryResult, SchemaResult } from "../types";

export async function sendQuery(
  query: string,
  sessionId: string,
): Promise<QueryResult> {
  const res = await apiClient.post<QueryResult>("/api/query", {
    query,
    session_id: sessionId,
  });
  return res.data;
}

export async function sendQueryStream(
  query: string,
  sessionId: string,
  onStep: (current: number, total: number, message: string) => void,
): Promise<QueryResult> {
  const response = await fetch("/api/query/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, session_id: sessionId }),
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
    buffer = lines.pop() || ""; // keep incomplete line in buffer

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
}

export async function fetchSchema(): Promise<string> {
  const res = await apiClient.get<SchemaResult>("/api/schema");
  if (!res.data.success || !res.data.schema_text) {
    throw new Error(res.data.error || "获取 Schema 失败");
  }
  return res.data.schema_text;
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
