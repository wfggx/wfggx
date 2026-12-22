#!/usr/bin/env bash
# 条令知识工程平台 · 一键部署（Linux / macOS）
# 前置：已安装 Docker 与 Docker Compose
# 用法：chmod +x deploy.sh && ./deploy.sh
set -euo pipefail

# 部署命令：ROOT="$(cd "$(dirname "$0")" && pwd)"，完成环境准备或服务启停
ROOT="$(cd "$(dirname "$0")" && pwd)"
# 部署命令：cd "$ROOT"，完成环境准备或服务启停
cd "$ROOT"

# 部署命令：echo "==> 1/4 检查 Docker"，完成环境准备或服务启停
echo "==> 1/4 检查 Docker"
# 部署命令：command -v docker >/dev/null 2>&1 || { echo "未安装 Docker，请先安装，完成环境准备或服务启停
command -v docker >/dev/null 2>&1 || { echo "未安装 Docker，请先安装：https://docs.docker.com/get-docker/"; exit 1; }
# 部署命令：版本，完成环境准备或服务启停
docker compose version >/dev/null 2>&1 || { echo "Docker Compose 插件缺失，请安装 docker compose"; exit 1; }

# 部署命令：echo "==> 2/4 准备环境变量"，完成环境准备或服务启停
echo "==> 2/4 准备环境变量"
# 条件分支：if [ ! -f .env ]; then，按判定结果选择执行路径
if [ ! -f .env ]; then
  # 部署命令：cp .env.docker.example .env，完成环境准备或服务启停
  cp .env.docker.example .env
  # 生成随机 JWT 密钥
  SECRET="$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets;print(secrets.token_hex(32))')"
  # 条件分支：if [ "$(uname)" = "Darwin" ]; then，按判定结果选择执行路径
  if [ "$(uname)" = "Darwin" ]; then
    # 部署命令：sed -i '' "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env，完成环境准备或服务启停
    sed -i '' "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env
  # 部署命令：else，完成环境准备或服务启停
  else
    # 部署命令：sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env，完成环境准备或服务启停
    sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${SECRET}|" .env
  # 部署命令：fi，完成环境准备或服务启停
  fi
  # 部署命令：echo "已生成 .env（JWT_SECRET 已自动填充随机值）"，完成环境准备或服务启停
  echo "已生成 .env（JWT_SECRET 已自动填充随机值）"
  # 部署命令：echo "!! 请立即编辑 .env，把 DEFAULT_ADMIN_PASSWORD 改为强密码 !!"，完成环境准备或服务启停
  echo "!! 请立即编辑 .env，把 DEFAULT_ADMIN_PASSWORD 改为强密码 !!"
  # 部署命令：read -r -p "修改完成后按回车继续，或按 Ctrl+C 退出后编辑: " _，完成环境准备或服务启停
  read -r -p "修改完成后按回车继续，或按 Ctrl+C 退出后编辑: " _
# 部署命令：fi，完成环境准备或服务启停
fi

# 部署命令：echo "==> 3/4 构建并启动"，完成环境准备或服务启停
echo "==> 3/4 构建并启动"
# 部署命令：docker compose up -d --build，完成环境准备或服务启停
docker compose up -d --build

# 部署命令：echo "==> 4/4 健康检查"，完成环境准备或服务启停
echo "==> 4/4 健康检查"
# 遍历处理：for i in $(seq 1 30); do，逐项生成或校验结果
for i in $(seq 1 30); do
  # 部署命令：编码、后端接口客户端，完成环境准备或服务启停
  code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8765/api/v1/health || true)
  # 条件分支：编码，按判定结果选择执行路径
  if [ "$code" = "200" ]; then
    # 部署命令：echo "部署成功！访问 http://<服务器IP>:8765"，完成环境准备或服务启停
    echo "部署成功！访问 http://<服务器IP>:8765"
    # 部署命令：echo "登录账号：admin / 密码见 .env 中的 DEFAULT_ADMIN_PASSWORD"，完成环境准备或服务启停
    echo "登录账号：admin / 密码见 .env 中的 DEFAULT_ADMIN_PASSWORD"
    # 部署命令：exit 0，完成环境准备或服务启停
    exit 0
  # 部署命令：fi，完成环境准备或服务启停
  fi
  # 部署命令：sleep 2，完成环境准备或服务启停
  sleep 2
# 部署命令：done，完成环境准备或服务启停
done
# 部署命令：echo "健康检查未通过，请查看日志：docker compose logs -f"，完成环境准备或服务启停
echo "健康检查未通过，请查看日志：docker compose logs -f"
# 部署命令：exit 1，完成环境准备或服务启停
exit 1
