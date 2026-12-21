#!/usr/bin/env bash
# 条令知识工程平台 · 一键部署（Linux / macOS）
# 前置：已安装 Docker 与 Docker Compose
# 用法：chmod +x deploy.sh && ./deploy.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "==> 1/4 检查 Docker"
command -v docker >/dev/null 2>&1 || { echo "未安装 Docker，请先安装：https://docs.docker.com/get-docker/"; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker Compose 插件缺失，请安装 docker compose"; exit 1; }

echo "==> 2/4 准备环境变量"
if [ ! -f .env ]; then
  cp .env.docker.example .env
  # 生成随机 JWT 密钥
  SECRET="$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets;print(secrets.token_hex(32))')"
  if [ "$(uname)" = "Darwin" ]; then
    sed -i '' "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env
  else
    sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env
  fi
  echo "已生成 .env（JWT_SECRET 已自动填充随机值）"
  echo "!! 请立即编辑 .env，把 DEFAULT_ADMIN_PASSWORD 改为强密码 !!"
  read -r -p "修改完成后按回车继续，或按 Ctrl+C 退出后编辑: " _
fi

echo "==> 3/4 构建并启动"
docker compose up -d --build

echo "==> 4/4 健康检查"
for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8765/api/v1/health || true)
  if [ "$code" = "200" ]; then
    echo "部署成功！访问 http://<服务器IP>:8765"
    echo "登录账号：admin / 密码见 .env 中的 DEFAULT_ADMIN_PASSWORD"
    exit 0
  fi
  sleep 2
done
echo "健康检查未通过，请查看日志：docker compose logs -f"
exit 1
