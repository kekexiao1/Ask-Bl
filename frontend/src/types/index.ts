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

// Schema response from GET /api/schema
export interface SchemaResult {
  success: boolean;
  schema_text?: string;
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

// App config stored in zustand / persisted to localStorage
export interface AppSettings {
  sqlConfirmEnabled: boolean;
  maxRows: number;
  llmModel: string;
  dbHost: string;
  dbPort: number;
  dbUser: string;
  dbDatabase: string;
}
