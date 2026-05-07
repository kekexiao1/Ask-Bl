import { useEffect, useRef, useState } from "react";
import Codemirror from "@uiw/react-codemirror";
import { sql as sqlLang } from "@codemirror/lang-sql";
import { oneDark } from "@codemirror/theme-one-dark";
import { Alert, Button, Input, Spin, Tabs } from "antd";
import { CheckOutlined, CopyOutlined, SendOutlined } from "@ant-design/icons";
import { useChatStore } from "../hooks/useHistory";
import { useQuery } from "../hooks/useQuery";
import type { Message } from "../types";
import ChartCard from "./ChartCard";
import DataTable from "./DataTable";
import SummaryBar from "./SummaryBar";

const { TextArea } = Input;

function AssistantMessage({ msg }: { msg: Message }) {
  const result = msg.result;
  const { submitQuery } = useQuery();
  const [editingSql, setEditingSql] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (result?.sql && !editingSql) {
      setEditingSql(result.sql);
    }
  }, [result?.sql]); // eslint-disable-line react-hooks/exhaustive-deps

  if (msg.status === "pending") {
    return (
      <div style={{ padding: 16, color: "#666" }}>
        <Spin size="small" style={{ marginRight: 8 }} />
        <span style={{ fontSize: 13, verticalAlign: "middle" }}>
          {msg.content || "正在处理..."}
        </span>
      </div>
    );
  }

  if (!result) return null;

  if (!result.success) {
    return <Alert type="error" message={result.error || "查询失败"} />;
  }

  const isEmpty = result.data && (
    result.data.total_rows === 0 ||
    (result.data.rows.length > 0 && result.data.rows.every((row) =>
      Object.values(row as Record<string, unknown>).every((v) => v === null || v === undefined),
    ))
  );

  const tabItems = [
    result.data && {
      key: "table",
      label: "数据表格",
      children: (
        <>
          <SummaryBar elapsedMs={result.elapsed_ms} rowCount={result.data.total_rows} />
          <DataTable columns={result.data.columns} rows={result.data.rows} />
        </>
      ),
    },
    result.chart?.plotly_json && {
      key: "chart",
      label: "可视化图表",
      children: <ChartCard plotlyJson={result.chart.plotly_json} />,
    },
    result.sql && {
      key: "log",
      label: "SQL",
      children: (
        <div>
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
              <span>AI 生成的 SQL</span>
              <div style={{ display: "flex", gap: 6 }}>
                <Button
                  size="small"
                  icon={copied ? <CheckOutlined /> : <CopyOutlined />}
                  onClick={() => {
                    navigator.clipboard.writeText(editingSql);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                >
                  {copied ? "已复制" : "复制"}
                </Button>
                <Button
                  type="primary"
                  size="small"
                  onClick={() => submitQuery(editingSql)}
                >
                  重新执行
                </Button>
              </div>
            </div>
            <Codemirror
              value={editingSql}
              height="240px"
              theme={oneDark}
              extensions={[sqlLang()]}
              onChange={(v) => setEditingSql(v)}
              basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: true }}
            />
          </div>
          {result.explanation && (
            <div
              style={{
                marginTop: 12,
                background: "#f6f8fa",
                border: "1px solid #e8e8e8",
                borderRadius: 6,
                padding: "12px 16px",
                fontSize: 13,
                lineHeight: 1.7,
                color: "#333",
                whiteSpace: "pre-wrap",
              }}
            >
              <div style={{ fontWeight: 600, marginBottom: 6, color: "#1677ff", fontSize: 12 }}>
                📋 分析说明
              </div>
              {result.explanation}
            </div>
          )}
          <div style={{ marginTop: 12, color: "#666", fontSize: 13 }}>
            SQL 执行耗时：{result.sql_elapsed_ms}ms<br />
            状态：成功
          </div>
        </div>
      ),
    },
  ].filter(Boolean) as { key: string; label: string; children: React.ReactNode }[];

  return (
    <div>
      {isEmpty && (
        <Alert
          type="info"
          message="未查询到数据"
          description="当前查询条件没有匹配到任何记录，请尝试调整筛选条件或扩大时间范围。"
          style={{ marginBottom: 12 }}
          showIcon
        />
      )}
      {tabItems.length > 0 && <Tabs items={tabItems} destroyInactiveTabPane={false} />}
    </div>
  );
}

export default function ChatView() {
  const messages = useChatStore((s) => s.messages);
  const isLoading = useChatStore((s) => s.isLoading);
  const { submitQuery } = useQuery();
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || isLoading) return;
    submitQuery(text);
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        height: "calc(100vh - 48px)",
        maxWidth: 960,
        margin: "0 auto",
        padding: 16,
      }}
    >
      <div style={{ flex: 1, overflow: "auto", marginBottom: 12 }}>
        {messages.length === 0 && (
          <div
            style={{
              textAlign: "center",
              marginTop: 160,
              color: "#bbb",
              fontSize: 16,
            }}
          >
            输入自然语言问题，自动生成 SQL 查询并展示结果
          </div>
        )}
        {messages.map((msg) => (
          <div
            key={msg.id}
            style={{
              display: "flex",
              justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
              marginBottom: 16,
            }}
          >
            {msg.role === "user" ? (
              <div
                style={{
                  maxWidth: "70%",
                  padding: "10px 16px",
                  borderRadius: 16,
                  background: "#1677ff",
                  color: "#fff",
                  fontSize: 14,
                  lineHeight: 1.5,
                }}
              >
                {msg.content}
              </div>
            ) : (
              <div style={{ width: "100%" }}>
                <AssistantMessage msg={msg} />
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div style={{ display: "flex", gap: 8, padding: "8px 0" }}>
        <TextArea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          rows={2}
          placeholder="输入你的问题，例如：上个月销售额最高的产品是什么？"
          onKeyDown={handleKeyDown}
          disabled={isLoading}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          loading={isLoading}
          style={{ height: 52, width: 52, flexShrink: 0 }}
        />
      </div>
    </div>
  );
}
