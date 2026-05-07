import axios from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "",
  timeout: 120000,
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response) {
      return Promise.reject({
        success: false,
        error: `服务器错误 (${error.response.status}): ${error.response.statusText}`,
        elapsed_ms: 0,
        sql_elapsed_ms: 0,
      });
    }
    if (error.code === "ECONNABORTED") {
      return Promise.reject({
        success: false,
        error: "请求超时，请稍后重试",
        elapsed_ms: 0,
        sql_elapsed_ms: 0,
      });
    }
    return Promise.reject({
      success: false,
      error: `网络错误: ${error.message}`,
      elapsed_ms: 0,
      sql_elapsed_ms: 0,
    });
  },
);

export default apiClient;
