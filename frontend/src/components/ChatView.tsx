import { useEffect, useRef, useState } from "react";
import { Alert, Button, Input, Spin } from "antd";
import { SendOutlined } from "@ant-design/icons";
import { useChatStore } from "../hooks/useHistory";
import { useQuery } from "../hooks/useQuery";
import type { Message } from "../types";
import ChartCard from "./ChartCard";
import DataTable from "./DataTable";
import SqlBlock from "./SqlBlock";

const { TextArea } = Input;

function AssistantMessage({ msg }: { msg: Message }) {
  const result = msg.result;

  if (msg.status === "pending") {
    return (
      <div style={{ padding: 12, color: "#999" }}>
        <Spin size="small" /> 查询中...
      </div>
    );
  }

  if (!result) return null;

  if (!result.success) {
    return <Alert type="error" message={result.error || "查询失败"} />;
  }

  return (
    <div>
      {result.sql && <SqlBlock sql={result.sql} />}
      {result.chart?.plotly_json && <ChartCard plotlyJson={result.chart.plotly_json} />}
      {result.data && result.data.columns.length > 0 && (
        <DataTable columns={result.data.columns} rows={result.data.rows} />
      )}
      {result.explanation && (
        <div style={{ color: "#666", lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
          {result.explanation}
        </div>
      )}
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
        maxWidth: 900,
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
              <div style={{ maxWidth: "100%", width: "100%" }}>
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
