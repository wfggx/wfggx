// 模块依赖：import { defineConfig } from 'vite'，供本文件使用
import { defineConfig } from 'vite'
// 模块依赖：import react from '@vitejs/plugin-react'，供本文件使用
import react from '@vitejs/plugin-react'
// 模块依赖：节点，供本文件使用
import path from 'node:path'

// 模块依赖：导出，供本文件使用
export default defineConfig({
  // 处理plugins: [react()],
  plugins: [react()],
  // 处理resolve: {
  resolve: {
    // 处理别名
    alias: { '@': path.resolve(__dirname, './src') },
  },
  // 处理server: {
  server: {
    // 处理host: '127.0.0.1',
    host: '127.0.0.1',
    // 处理port: 5173,
    port: 5173,
    // 处理proxy: {
    proxy: {
      // 开发期把 /api 代理到后端，避免跨域；Base URL 仍由环境变量控制
      '/api': {
        // 处理target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8765',
        target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8765',
        // 处理changeOrigin: true,
        changeOrigin: true,
      },
    },
  },
})
