import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  base: "/priora/",
  plugins: [vue()],
  server: {
    proxy: {
      "/priora/api": {
        target: process.env.API_PROXY_TARGET || "http://127.0.0.1:7370",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/priora/, ""),
      },
      "/priora/oauthcallback": {
        target: process.env.API_PROXY_TARGET || "http://127.0.0.1:7370",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/priora/, ""),
      },
      "/api": {
        target: process.env.API_PROXY_TARGET || "http://127.0.0.1:7370",
        changeOrigin: true,
      },
      "/oauthcallback": {
        target: process.env.API_PROXY_TARGET || "http://127.0.0.1:7370",
        changeOrigin: true,
      },
    },
  },
});
