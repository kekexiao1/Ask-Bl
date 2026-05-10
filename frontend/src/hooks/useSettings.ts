import { create } from "zustand";

interface SettingsState {
  maxRows: number;
  dbHost: string;
  dbPort: number;
  dbUser: string;
  dbPassword: string;
  dbDatabase: string;

  set: (partial: Partial<SettingsState>) => void;
}

export const useSettingsStore = create<SettingsState>((set) => ({
  maxRows: 1000,
  dbHost: "127.0.0.1",
  dbPort: 3306,
  dbUser: "root",
  dbPassword: "",
  dbDatabase: "",

  set: (partial) => set(partial),
}));
