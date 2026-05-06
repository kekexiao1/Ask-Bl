import { CopyOutlined } from "@ant-design/icons";
import { Button, message } from "antd";
import { Light as SyntaxHighlighter } from "react-syntax-highlighter";
import sql from "react-syntax-highlighter/dist/esm/languages/hljs/sql";
import vs2015 from "react-syntax-highlighter/dist/esm/styles/hljs/vs2015";

SyntaxHighlighter.registerLanguage("sql", sql);

interface Props {
  sql: string;
  onEdit?: () => void;
}

export default function SqlBlock({ sql: sqlText, onEdit }: Props) {
  const handleCopy = () => {
    navigator.clipboard.writeText(sqlText);
    message.success("已复制");
  };

  return (
    <div
      style={{
        borderRadius: 6,
        overflow: "hidden",
        border: "1px solid #e8e8e8",
        marginBottom: 8,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "4px 12px",
          background: "#1e1e1e",
          color: "#999",
          fontSize: 12,
        }}
      >
        <span>SQL</span>
        <div style={{ display: "flex", gap: 4 }}>
          {onEdit && (
            <Button size="small" type="text" style={{ color: "#999" }} onClick={onEdit}>
              编辑
            </Button>
          )}
          <Button
            size="small"
            type="text"
            icon={<CopyOutlined />}
            style={{ color: "#999" }}
            onClick={handleCopy}
          >
            复制
          </Button>
        </div>
      </div>
      <SyntaxHighlighter
        language="sql"
        style={vs2015}
        customStyle={{ margin: 0, padding: "12px 16px", fontSize: 13 }}
      >
        {sqlText}
      </SyntaxHighlighter>
    </div>
  );
}
