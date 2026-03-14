import axios from "axios";
import { ElMessage } from "element-plus";

const service = axios.create({
  baseURL: "http://127.0.0.1:8000",
  timeout: 120000, // 【修复点】：调高到 120 秒（2分钟），防止 Broken Pipe
});

// 请求拦截器：每发一个请求，自动把 localStorage 里的 Token 塞进 Header
service.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

// 响应拦截器：处理 401（Token过期）
service.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      ElMessage.error("登录已过期，请重新登录");
      localStorage.clear();
      window.location.reload(); // 刷新页面回到登录状态
    }
    return Promise.reject(error);
  },
);

export default service;
