import {
  DeleteOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  PlusOutlined,
  SettingOutlined,
} from "@ant-design/icons";
import { Badge, Breadcrumb, Button, Layout, theme, Modal } from "antd";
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

  const sessions = useChatStore((s) => s.sessions);
  const currentSessionId = useChatStore((s) => s.currentSessionId);
  const switchSession = useChatStore((s) => s.switchSession);
  const deleteSession = useChatStore((s) => s.deleteSession);
  const newSession = useChatStore((s) => s.newSession);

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
            <div
              style={{
                padding: "12px 16px 4px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontSize: 12, color: "#8c8c8c" }}>会话列表</span>
              <Button size="small" icon={<PlusOutlined />} onClick={newSession}>
                新建
              </Button>
            </div>
            {sessions.length === 0 && (
              <div style={{ padding: "12px 16px", fontSize: 13, color: "#bfbfbf" }}>
                暂无会话
              </div>
            )}
            {sessions.map((session) => {
              const isActive = session.id === currentSessionId;
              return (
                <div
                  key={session.id}
                  onClick={() => switchSession(session.id)}
                  style={{
                    padding: "8px 16px",
                    cursor: "pointer",
                    background: isActive ? "#e6f4ff" : "transparent",
                    borderBottom: `1px solid ${token.colorBorderSecondary}`,
                    transition: "background 0.2s",
                  }}
                  onMouseEnter={(e) => {
                    if (!isActive)
                      e.currentTarget.style.background = "#f5f5f5";
                  }}
                  onMouseLeave={(e) => {
                    if (!isActive)
                      e.currentTarget.style.background = "transparent";
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <span
                      style={{
                        fontSize: 13,
                        color: token.colorText,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                        flex: 1,
                      }}
                    >
                      {session.title || "新会话"}
                    </span>
                    <Button
                      size="small"
                      type="text"
                      icon={<DeleteOutlined />}
                      onClick={(e) => {
                        e.stopPropagation();
                        Modal.confirm({
                          title: "删除会话",
                          content: "确定要删除该会话及其所有消息吗？",
                          okText: "删除",
                          okType: "danger",
                          cancelText: "取消",
                          onOk: () => deleteSession(session.id),
                        });
                      }}
                    />
                  </div>
                  <div
                    style={{
                      fontSize: 11,
                      color: "#999",
                      marginTop: 2,
                    }}
                  >
                    {session.message_count} 条消息
                  </div>
                </div>
              );
            })}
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
