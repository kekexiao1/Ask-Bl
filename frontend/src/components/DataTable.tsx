import { CopyOutlined, DownloadOutlined } from "@ant-design/icons";
import { Button, Dropdown, Table, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { MenuProps } from "antd";

interface Props {
  columns: string[];
  rows: Record<string, unknown>[];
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

export default function DataTable({ columns, rows }: Props) {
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

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", padding: "8px 0" }}>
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
        rowClassName={(_, i) => (i % 2 === 0 ? "table-row-even" : "table-row-odd")}
        style={{ fontSize: 13 }}
      />
      <style>{`
        .table-row-even { background: #fafafa; }
        .table-row-odd { background: #fff; }
        .ant-table-row:hover td { background: #f5f7fa !important; }
        .ant-table-thead > tr > th { background: #f0f0f0 !important; border-bottom: 2px solid #e8e8e8 !important; }
      `}</style>
    </div>
  );
}
