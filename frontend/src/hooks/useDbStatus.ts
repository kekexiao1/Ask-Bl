import { useEffect, useState } from "react";
import apiClient from "../api/client";

export function useDbStatus() {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let cancelled = false;

    const check = async () => {
      try {
        const res = await apiClient.get<{ connected: boolean }>("/api/health/db");
        if (!cancelled) setConnected(res.data.connected);
      } catch {
        if (!cancelled) setConnected(false);
      }
    };

    // 初始检查
    check();

    // 每 30 秒轮询
    const timer = setInterval(check, 30000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  return connected;
}
