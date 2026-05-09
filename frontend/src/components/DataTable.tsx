import { CopyOutlined, DownloadOutlined, InboxOutlined } from "@ant-design/icons";
import { Button, Dropdown, Empty, Table, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { MenuProps } from "antd";

interface Props {
  columns: string[];
  rows: Record<string, unknown>[];
  elapsedMs: number;
  rowCount: number;
}

function smartWidth(col: string): number | undefined {
  const short = new Set(["id", "age", "sex", "qty", "num", "cnt", "rank"]);
  const long = new Set(["email", "phone", "mobile", "address", "remark", "content", "description", "product_name", "nickname"]);
  const key = col.toLowerCase();
  if (short.has(key)) return 80;
  if (long.has(key)) return 200;
  if (key.includes("email") || key.includes("phone") || key.includes("mobile")) return 200;
  if (key.includes("name")) return 150;
  if (key.includes("time") || key.includes("date")) return 170;
  return undefined;
}

export default function DataTable({ columns, rows, elapsedMs, rowCount }: Props) {
  const antColumns: ColumnsType<Record<string, unknown>> = [
    ...columns.map((col) => ({
      title: col,
      dataIndex: col,
      key: col,
      width: smartWidth(col),
      sorter: (a: Record<string, unknown>, b: Record<string, unknown>) => {
        const va = a[col];
        const vb = b[col];
        if (typeof va === "number" && typeof vb === "number") return va - vb;
        return String(va).localeCompare(String(vb));
      },
      ellipsis: true,
      onCell: () => ({
        style: {
          maxWidth: smartWidth(col) ?? 300,
          overflow: "hidden",
          textOverflow: "ellipsis",
        } as React.CSSProperties,
      }),
    })),
    {
      title: "",
      key: "_action",
      width: 50,
      fixed: "right",
      render: (_: unknown, row: Record<string, unknown>) => (
        <Button
          type="text"
          size="small"
          icon={<CopyOutlined />}
          onClick={(e) => {
            e.stopPropagation();
            navigator.clipboard.writeText(JSON.stringify(row, null, 2));
            message.success("已复制");
          }}
        />
      ),
    },
  ];

  const dataSource = rows.map((row, i) => ({ ...row, _key: i }));

  const exportMenu: MenuProps = {
    items: [
      {
        key: "csv",
        label: "导出 CSV",
        icon: <DownloadOutlined />,
        onClick: () => {
          const header = columns.join(",");
          const body = rows.map((r) => columns.map((c) => `"${String(r[c] ?? "")}"`).join(",")).join("\n");
          const blob = new Blob(["\uFEFF" + header + "\n" + body], { type: "text/csv;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = "export.csv";
          a.click();
          URL.revokeObjectURL(url);
        },
      },
      {
        key: "json",
        label: "导出 JSON",
        icon: <DownloadOutlined />,
        onClick: () => {
          const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = "export.json";
          a.click();
          URL.revokeObjectURL(url);
        },
      },
    ],
  };

  const elapsedSec = (elapsedMs / 1000).toFixed(1);
  const isSlow = elapsedMs > 5000;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 0" }}>
        <span style={{ color: isSlow ? "#faad14" : "#8c8c8c", fontSize: 12 }}>
          {rowCount} 条记录 · {elapsedSec}s
        </span>
        <Dropdown menu={exportMenu} trigger={["click"]}>
          <Button size="small" icon={<DownloadOutlined />}>
            导出
          </Button>
        </Dropdown>
      </div>
      <Table
        columns={antColumns}
        dataSource={dataSource}
        rowKey="_key"
        pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
        size="small"
        scroll={{ x: "max-content" }}
        locale={{
          emptyText: (
            <div style={{ padding: "40px 0" }}>
              <Empty
                image={<InboxOutlined style={{ fontSize: 48, color: "#d9d9d9" }} />}
                description={
                  <div>
                    <div style={{ color: "#999", marginBottom: 4 }}>暂无数据</div>
                    <div style={{ color: "#bbb", fontSize: 12 }}>尝试扩大时间范围或调整筛选条件</div>
                  </div>
                }
              />
            </div>
          ),
        }}
        style={{ fontSize: 13 }}
      />
      <style>{`
        .table-row-even { background: #fff; }
        .table-row-odd { background: #fff; }
        .ant-table-row:hover td { background: #f5f5f5 !important; }
        .ant-table-thead > tr > th {
          background: #fafafa !important;
          color: #595959 !important;
          font-size: 12px !important;
          font-weight: 600 !important;
          border-bottom: 1px solid #f0f0f0 !important;
        }
        .ant-table-thead > tr > th::before { display: none !important; }
        .ant-table-tbody > tr > td {
          border-bottom: 1px solid #f0f0f0 !important;
          padding: 12px 8px !important;
          line-height: 24px !important;
        }
        .ant-table-tbody > tr:last-child > td { border-bottom: none !important; }
      `}</style>
    </div>
  );
}
