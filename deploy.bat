@echo off
chcp 65001 >nul
REM 条令知识工程平台 · 一键部署（Windows）
REM 前置：已安装 Docker Desktop 并切换到 Windows 容器/Linux 容器均可（本镜像为 Linux）
REM 用法：双击 deploy.bat
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==^> 1/4 检查 Docker
where docker >nul 2>&1 || (echo 未安装 Docker Desktop，请先安装：https://www.docker.com/products/docker-desktop/ & exit /b 1)
docker compose version >nul 2>&1 || (echo Docker Compose 缺失 & exit /b 1)

echo ==^> 2/4 准备环境变量
if not exist .env (
  copy .env.docker.example .env >nul
  echo 已生成 .env
  echo !! 请立即用记事本编辑 .env，修改 JWT_SECRET 和 DEFAULT_ADMIN_PASSWORD !!
  pause
)

echo ==^> 3/4 构建并启动
docker compose up -d --build
if errorlevel 1 (echo 构建失败，请查看上方日志 & exit /b 1)

echo ==^> 4/4 健康检查
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 30;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8765/api/v1/health' -TimeoutSec 2; if($r.StatusCode -eq 200){$ok=$true;break} } catch {}; Start-Sleep -Seconds 2 }; if($ok){ Write-Host '部署成功！访问 http://<服务器IP>:8765'; Write-Host '登录账号：admin / 密码见 .env 中的 DEFAULT_ADMIN_PASSWORD' } else { Write-Host '健康检查未通过，请查看日志：docker compose logs -f'; exit 1 }"
endlocal
