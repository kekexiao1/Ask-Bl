import { create } from "zustand";

interface SettingsState {
  sqlConfirmEnabled: boolean;
  maxRows: number;
  llmModel: string;
  dbHost: string;
  dbPort: number;
  dbUser: string;
  dbDatabase: string;

  set: (partial: Partial<SettingsState>) => void;
}

export const useSettingsStore = create<SettingsState>((set) => ({
  sqlConfirmEnabled: false,
  maxRows: 1000,
  llmModel: "",
  dbHost: "127.0.0.1",
  dbPort: 3306,
  dbUser: "root",
  dbDatabase: "",

  set: (partial) => set(partial),
}));
