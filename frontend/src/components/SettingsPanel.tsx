import {
  Badge,
  Button,
  Drawer,
  Form,
  Input,
  InputNumber,
  message,
  Switch,
} from "antd";
import { useState } from "react";
import { fetchSchema, updateSettings } from "../api/query";
import { useSettingsStore } from "../hooks/useSettings";

interface Props {
  open: boolean;
  onClose: () => void;
}

export default function SettingsPanel({ open, onClose }: Props) {
  const store = useSettingsStore();
  const [form] = Form.useForm();
  const [testing, setTesting] = useState(false);
  const [dbOk, setDbOk] = useState<boolean | null>(null);

  const handleTest = async () => {
    setTesting(true);
    setDbOk(null);
    try {
      await fetchSchema();
      setDbOk(true);
      message.success("数据库连接成功");
    } catch {
      setDbOk(false);
      message.error("数据库连接失败");
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    const vals = form.getFieldsValue();
    store.set(vals);
    try {
      await updateSettings({
        db_host: vals.dbHost,
        db_port: vals.dbPort,
        db_user: vals.dbUser,
        db_password: vals.dbPassword || undefined,
        db_database: vals.dbDatabase,
        llm_model: vals.llmModel || undefined,
        sql_max_rows: vals.maxRows,
        sql_timeout_seconds: vals.timeoutSeconds,
      });
      message.success("配置已保存");
      onClose();
    } catch {
      message.error("保存失败");
    }
  };

  return (
    <Drawer
      title="系统设置"
      open={open}
      onClose={onClose}
      width={440}
      extra={
        <Button type="primary" onClick={handleSave}>
          保存
        </Button>
      }
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{
          dbHost: store.dbHost,
          dbPort: store.dbPort,
          dbUser: store.dbUser,
          dbPassword: "",
          dbDatabase: store.dbDatabase,
          llmModel: store.llmModel,
          maxRows: store.maxRows,
          sqlConfirmEnabled: store.sqlConfirmEnabled,
          timeoutSeconds: 30,
        }}
      >
        <Form.Item label="主机" name="dbHost">
          <Input />
        </Form.Item>
        <div style={{ display: "flex", gap: 12 }}>
          <Form.Item label="端口" name="dbPort" style={{ flex: 1 }}>
            <InputNumber min={1} max={65535} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item label="用户名" name="dbUser" style={{ flex: 1 }}>
            <Input />
          </Form.Item>
        </div>
        <Form.Item label="密码" name="dbPassword">
          <Input.Password placeholder="留空则不修改" />
        </Form.Item>
        <Form.Item label="数据库名" name="dbDatabase">
          <Input />
        </Form.Item>
        <Button onClick={handleTest} loading={testing} size="small" style={{ marginBottom: 16 }}>
          测试连接
        </Button>
        {dbOk === true && <Badge status="success" text="连接成功" style={{ marginLeft: 8 }} />}
        {dbOk === false && <Badge status="error" text="连接失败" style={{ marginLeft: 8 }} />}

        <Form.Item label="模型名称" name="llmModel">
          <Input placeholder="gpt-4o" />
        </Form.Item>
        <Form.Item label="最大返回行数" name="maxRows">
          <InputNumber min={10} max={10000} style={{ width: "100%" }} />
        </Form.Item>
        <Form.Item label="查询超时（秒）" name="timeoutSeconds">
          <InputNumber min={5} max={300} style={{ width: "100%" }} />
        </Form.Item>
        <Form.Item label="执行前确认 SQL" name="sqlConfirmEnabled" valuePropName="checked">
          <Switch />
        </Form.Item>
      </Form>
    </Drawer>
  );
}
