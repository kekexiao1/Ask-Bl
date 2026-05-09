import { Button } from "antd";
import { useNavigate } from "react-router-dom";
import SettingsForm from "../components/SettingsForm";

export default function SettingsPage() {
  const nav = useNavigate();
  return (
    <div style={{ maxWidth: 700, margin: "24px auto", padding: "0 16px" }}>
      <SettingsForm />
      <div style={{ marginTop: 12 }}>
        <Button onClick={() => nav("/")}>返回</Button>
      </div>
    </div>
  );
}
