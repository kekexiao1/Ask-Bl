import {
  DeleteOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  SettingOutlined,
} from "@ant-design/icons";
import { Badge, Breadcrumb, Button, Layout, theme } from "antd";
import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useChatStore } from "../hooks/useHistory";
import { useSettingsStore } from "../hooks/useSettings";
import SettingsPanel from "../components/SettingsPanel";
import { useDbStatus } from "../hooks/useDbStatus";
import { fetchSettings } from "../api/query";

const { Sider, Content, Header } = Layout;

export default function MainLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const messages = useChatStore((s) => s.messages);
  const isLoading = useChatStore((s) => s.isLoading);
  const clearHistory = useChatStore((s) => s.clearHistory);
  const { token } = theme.useToken();
  const loc = useLocation();
  const dbConnected = useDbStatus();

  useEffect(() => {
    fetchSettings()
      .then((cfg) => {
        useSettingsStore.getState().set({
          dbHost: cfg.db_host,
          dbPort: cfg.db_port,
          dbUser: cfg.db_user,
          dbPassword: cfg.db_password,
          dbDatabase: cfg.db_database,
          maxRows: cfg.sql_max_rows,
        });
      })
      .catch(() => {
        /* 静默失败，使用 store 默认值 */
      });
  }, []);

  const recentQueries = messages
    .filter((m) => m.role === "user")
    .slice(-20)
    .reverse();

  const breadcrumbItems = [
    { title: "AskBI" },
    ...(loc.pathname === "/settings" ? [{ title: "系统设置" }] : [])
      .filter(Boolean),
  ];

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider
        trigger={null}
        collapsible
        collapsed={collapsed}
        width={300}
        collapsedWidth={56}
        style={{
          borderRight: `1px solid ${token.colorBorderSecondary}`,
          background: token.colorBgContainer,
          overflow: "auto",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: collapsed ? "center" : "space-between",
            height: 48,
            padding: collapsed ? 0 : "0 16px",
            borderBottom: `1px solid ${token.colorBorderSecondary}`,
          }}
        >
          {!collapsed && (
            <span style={{ fontWeight: 600, fontSize: 16, color: token.colorPrimary }}>
              AskBI
            </span>
          )}
          <Button
            type="text"
            size="small"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={() => setCollapsed(!collapsed)}
          />
        </div>

        {!collapsed && (
          <>
            <div style={{ padding: "12px 16px 4px", fontSize: 12, color: "#8c8c8c" }}>
              查询历史
            </div>
            {recentQueries.length === 0 && (
              <div style={{ padding: "12px 16px", fontSize: 13, color: "#bfbfbf" }}>
                暂无查询记录
              </div>
            )}
            {recentQueries.map((m, i) => (
              <div
                key={m.id}
                style={{
                  padding: "8px 16px",
                  fontSize: 13,
                  cursor: "default",
                  background: i === 0 && isLoading ? "#e6f4ff" : "transparent",
                  borderBottom: `1px solid ${token.colorBorderSecondary}`,
                  color: token.colorText,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {m.content}
              </div>
            ))}
            {recentQueries.length > 0 && (
              <div style={{ padding: "8px 16px", textAlign: "center" }}>
                <Button size="small" icon={<DeleteOutlined />} onClick={clearHistory}>
                  清空历史
                </Button>
              </div>
            )}
          </>
        )}
      </Sider>

      <Layout>
        <Header
          style={{
            height: 48,
            lineHeight: "48px",
            background: token.colorBgContainer,
            borderBottom: `1px solid ${token.colorBorderSecondary}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "0 16px",
          }}
        >
          <Breadcrumb items={breadcrumbItems} />
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            <Badge status={dbConnected ? "success" : "error"} text={dbConnected ? "已连接" : "未连接"} style={{ fontSize: 12 }} />
            <Button type="text" size="small" icon={<SettingOutlined />} onClick={() => setSettingsOpen(true)} />
          </div>
        </Header>

        <Content style={{ padding: 0, overflow: "auto" }}>
          <Outlet />
        </Content>
      </Layout>

      <SettingsPanel open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </Layout>
  );
}
