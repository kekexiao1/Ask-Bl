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
