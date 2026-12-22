/// <reference types="vite/client" />

// 定义数据结构 ImportMetaEnv：约束前后端字段契约
interface ImportMetaEnv {
  // 处理readonly VITE_API_BASE?: string
  readonly VITE_API_BASE?: string
  // 处理readonly VITE_API_TARGET?: string
  readonly VITE_API_TARGET?: string
  // 处理readonly VITE_DEMO_ACCOUNT?: string
  readonly VITE_DEMO_ACCOUNT?: string
}

// 定义数据结构 ImportMeta：约束前后端字段契约
interface ImportMeta {
  // 处理readonly env: ImportMetaEnv
  readonly env: ImportMetaEnv
}
