import { Modal } from "antd";

interface Props {
  open: boolean;
  sql: string;
  onClose: () => void;
  onExecute: (editedSql: string) => void;
}

export default function SqlEditor({ open, sql: _sql, onClose, onExecute: _onExecute }: Props) {
  return (
    <Modal title="编辑 SQL" open={open} onCancel={onClose} footer={null}>
      {/* Phase 2: 实现 SQL 编辑确认 */}
    </Modal>
  );
}
