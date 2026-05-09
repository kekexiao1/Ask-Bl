import { useCallback, useRef } from "react";
import { sendQueryStream } from "../api/query";
import { useChatStore } from "./useHistory";

export function useQuery() {
  const store = useChatStore();
  const abortRef = useRef<AbortController | null>(null);

  const submitQuery = useCallback(
    async (queryText: string) => {
      if (!queryText.trim() || store.isLoading) return;

      store.addMessage({ role: "user", content: queryText, status: "success" });

      const assistant = store.addMessage({
        role: "assistant",
        content: "",
        status: "pending",
      });

      store.setLoading(true);

      // 取消上次未完成的请求
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const result = await sendQueryStream(
          queryText,
          store.currentSessionId,
          (current, total, message) => {
            store.updateMessage(assistant.id, {
              content: `[${current}/${total}] ${message}`,
            });
          },
          controller.signal,
        );
        store.updateMessage(assistant.id, {
          status: result.success ? "success" : "error",
          content: "",
          result,
        });
      } catch (err: unknown) {
        const isAbort = err instanceof DOMException && err.name === "AbortError";
        const errMsg = isAbort
          ? "查询已取消"
          : err && typeof err === "object" && "error" in err
            ? (err as { error: string }).error
            : "请求失败，请检查网络连接";
        store.updateMessage(assistant.id, {
          status: "error",
          content: "",
          result: {
            success: false,
            error: errMsg,
            elapsed_ms: 0,
            sql_elapsed_ms: 0,
          },
        });
      } finally {
        store.setLoading(false);
        if (abortRef.current === controller) abortRef.current = null;
      }
    },
    [store],
  );

  const cancelQuery = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { submitQuery, cancelQuery };
}
