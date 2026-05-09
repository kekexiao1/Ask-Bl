import { Drawer } from "antd";
import SettingsForm from "./SettingsForm";

interface Props {
  open: boolean;
  onClose: () => void;
}

export default function SettingsPanel({ open, onClose }: Props) {
  return (
    <Drawer title="系统设置" open={open} onClose={onClose} width={440}>
      <SettingsForm />
    </Drawer>
  );
}
