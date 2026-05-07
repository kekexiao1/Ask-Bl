import { useCallback } from "react";
import { sendQueryStream } from "../api/query";
import { useChatStore } from "./useHistory";

export function useQuery() {
  const store = useChatStore();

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

      try {
        const result = await sendQueryStream(
          queryText,
          store.currentSessionId,
          (current, total, message) => {
            store.updateMessage(assistant.id, {
              content: `[${current}/${total}] ${message}`,
            });
          },
        );
        store.updateMessage(assistant.id, {
          status: result.success ? "success" : "error",
          content: "",
          result,
        });
      } catch (err: unknown) {
        const errMsg =
          err && typeof err === "object" && "error" in err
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
      }
    },
    [store],
  );

  return { submitQuery };
}
