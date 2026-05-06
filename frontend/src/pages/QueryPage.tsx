import { useState } from "react";
import Codemirror from "@uiw/react-codemirror";
import { sql as sqlLang } from "@codemirror/lang-sql";
import { oneDark } from "@codemirror/theme-one-dark";
import { SendOutlined } from "@ant-design/icons";
import { Button, Input, Skeleton, Tabs } from "antd";
import { sendQuery } from "../api/query";
import { useChatStore } from "../hooks/useHistory";
import type { QueryResult } from "../types";
import ChartCard from "../components/ChartCard";
import DataTable from "../components/DataTable";
import SqlBlock from "../components/SqlBlock";
import SummaryBar from "../components/SummaryBar";

const { TextArea } = Input;

export default function QueryPage() {
  const [question, setQuestion] = useState("");
  const [sql, setSql] = useState("");
  const [result, setResult] = useState<QueryResult | null>(null);
  const [loading, setLoading] = useState(false);
  const addMessage = useChatStore((s) => s.addMessage);
  const currentSessionId = useChatStore((s) => s.currentSessionId);

  const handleAsk = async () => {
    const q = question.trim();
    if (!q || loading) return;
    setLoading(true);
    setResult(null);
    addMessage({ role: "user", content: q, status: "success" });
    try {
      const res = await sendQuery(q, currentSessionId);
      setResult(res);
      if (res.success && res.sql) setSql(res.sql);
    } catch (err: unknown) {
      const msg =
        err && typeof err === "object" && "error" in err
          ? (err as { error: string }).error
          : "请求失败";
      setResult({ success: false, error: msg, elapsed_ms: 0 });
    } finally {
      setLoading(false);
    }
  };

  const handleExecuteSql = async () => {
    if (!sql.trim() || loading) return;
    setLoading(true);
    setResult(null);
    try {
      const res = await sendQuery(sql.trim(), currentSessionId);
      setResult(res);
    } catch (err: unknown) {
      const msg =
        err && typeof err === "object" && "error" in err
          ? (err as { error: string }).error
          : "请求失败";
      setResult({ success: false, error: msg, elapsed_ms: 0 });
    } finally {
      setLoading(false);
    }
  };

  const tabItems = [
    {
      key: "table",
      label: "数据表格",
      children: loading ? (
        <Skeleton active paragraph={{ rows: 6 }} />
      ) : result?.success && result.data ? (
        <>
          <SummaryBar elapsedMs={result.elapsed_ms} rowCount={result.data.total_rows} />
          <DataTable columns={result.data.columns} rows={result.data.rows} />
        </>
      ) : result && !result.success ? (
        <div style={{ color: "red", padding: 16 }}>{result.error}</div>
      ) : (
        <div style={{ padding: 40, textAlign: "center", color: "#bbb" }}>查询结果将在此展示</div>
      ),
    },
    {
      key: "chart",
      label: "可视化图表",
      children: loading ? (
        <Skeleton active paragraph={{ rows: 6 }} />
      ) : result?.chart?.plotly_json ? (
        <ChartCard plotlyJson={result.chart.plotly_json} />
      ) : result?.success ? (
        <div style={{ padding: 40, textAlign: "center", color: "#bbb" }}>当前数据不适合图表展示</div>
      ) : (
        <div style={{ padding: 40, textAlign: "center", color: "#bbb" }}>查询结果将在此展示</div>
      ),
    },
    {
      key: "log",
      label: "执行日志",
      children: (
        <div style={{ padding: 16 }}>
          {result?.sql && <SqlBlock sql={result.sql} />}
          <div style={{ marginTop: 8, color: "#666", fontSize: 13 }}>
            执行耗时：{result?.elapsed_ms ?? "-"}ms<br />
            状态：{result?.success ? "成功" : result?.error || "等待执行"}
          </div>
        </div>
      ),
    },
  ];

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        height: "calc(100vh - 48px)",
        padding: 12,
        gap: 8,
      }}
    >
      {/* Natural Language Input */}
      <div
        style={{
          display: "flex",
          gap: 8,
          padding: "12px",
          background: "#fff",
          borderRadius: 6,
          border: "1px solid #f0f0f0",
          boxShadow: "0 2px 8px rgba(0,0,0,0.06)",
        }}
      >
        <TextArea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="输入自然语言问题，例如：上个月销售额最高的产品是什么？"
          rows={2}
          onPressEnter={(e) => {
            if (!e.shiftKey) { e.preventDefault(); handleAsk(); }
          }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleAsk}
          loading={loading}
          style={{ height: 52, width: 52, flexShrink: 0 }}
        />
      </div>

      {/* AI-generated SQL (read-only editor, user can edit) */}
      {sql && (
        <div
          style={{
            borderRadius: 6,
            overflow: "hidden",
            border: "1px solid #e8e8e8",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              padding: "4px 12px",
              background: "#282c34",
              color: "#abb2bf",
              fontSize: 12,
            }}
          >
            <span>AI 生成的 SQL {result?.sql !== sql ? "(已编辑)" : ""}</span>
            <Button type="primary" size="small" onClick={handleExecuteSql} loading={loading}>
              执行 SQL
            </Button>
          </div>
          <Codemirror
            value={sql}
            height="120px"
            theme={oneDark}
            extensions={[sqlLang()]}
            onChange={(v) => setSql(v)}
            basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: true }}
          />
        </div>
      )}

      {/* Result Area */}
      <div
        style={{
          flex: 1,
          background: "#fff",
          borderRadius: 6,
          border: "1px solid #f0f0f0",
          boxShadow: "0 2px 8px rgba(0,0,0,0.08)",
          overflow: "auto",
        }}
      >
        <Tabs items={tabItems} style={{ padding: "0 12px" }} />
      </div>
    </div>
  );
}
