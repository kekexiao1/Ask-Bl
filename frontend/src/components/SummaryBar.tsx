import { ClockCircleOutlined, DatabaseOutlined, TableOutlined } from "@ant-design/icons";
import { Tag } from "antd";

interface Props {
  elapsedMs: number;
  rowCount: number;
  tableCount?: number;
}

export default function SummaryBar({ elapsedMs, rowCount, tableCount }: Props) {
  return (
    <div style={{ display: "flex", gap: 8, margin: "8px 0", flexWrap: "wrap" }}>
      <Tag icon={<ClockCircleOutlined />} color="default">
        执行耗时 {elapsedMs}ms
      </Tag>
      <Tag icon={<TableOutlined />} color="default">
        返回 {rowCount} 行
      </Tag>
      {tableCount !== undefined && (
        <Tag icon={<DatabaseOutlined />} color="default">
          涉及 {tableCount} 张表
        </Tag>
      )}
    </div>
  );
}
