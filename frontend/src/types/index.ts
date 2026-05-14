// API response from POST /api/query
export interface QueryResult {
  success: boolean;
  sql?: string;
  explanation?: string;
  data?: {
    columns: string[];
    rows: Record<string, unknown>[];
    total_rows: number;
  };
  chart?: {
    chart_type: "bar" | "line" | "pie" | "scatter" | "table";
    x_col: string;
    y_col: string;
    title: string;
    plotly_json?: Record<string, unknown>;
  };
  elapsed_ms: number;
  sql_elapsed_ms: number;
  error?: string;
}

// Chat message within a session
export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  result?: QueryResult;
  timestamp: number;
  status: "pending" | "success" | "error";
}

// Session item from list API
export interface SessionItem {
  id: string;
  title: string;
  message_count: number;
  updated_at: number;
}

// App config stored in zustand / persisted to localStorage
export interface AppSettings {
  maxRows: number;
  llmModel: string;
  dbHost: string;
  dbPort: number;
  dbUser: string;
  dbDatabase: string;
}
