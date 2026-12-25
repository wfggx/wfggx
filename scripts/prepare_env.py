"""交付包本地启动环境初始化（M37）。

职责：在单端口启动前确保 .env 存在且包含有效的随机 JWT_SECRET 与管理员口令，
避免把明文口令硬编码进脚本或日志；已存在的自定义配置保持不变。
"""
from __future__ import annotations  # 延迟注解求值，兼容低版本 Python

import secrets  # 生成密码学安全的随机密钥与口令
import sys  # 读取命令行参数并控制退出码
from pathlib import Path  # 定位并读写环境文件

ROOT = Path(__file__).resolve().parents[1]  # 项目根目录
ENV_PATH = ROOT / ".env"  # 环境配置文件路径
PLACEHOLDERS = ("CHANGE_ME", "请替换", "请设置为")  # 模板占位符特征


def parse_env(text: str) -> dict[str, str]:  # 解析 KEY=VALUE 形式的环境文件
    """保留键值对与顺序，忽略空行与注释行。"""
    result: dict[str, str] = {}  # 解析结果字典
    for raw in text.splitlines():  # 逐行扫描环境配置
        line = raw.strip()  # 去除首尾空白
        if not line or line.startswith("#") or "=" not in line:  # 跳过空行、注释与非法行
            continue  # 进入下一行
        key, value = line.split("=", 1)  # 仅按第一个等号切分，保留值中的等号
        result[key.strip()] = value.strip()  # 记录规范化后的键值
    return result  # 返回有序键值字典


def is_placeholder(value: str) -> bool:  # 判定配置项是否仍为模板占位符
    """模板值或空值都需要替换为真实随机值。"""
    return not value or any(p in value for p in PLACEHOLDERS)  # 命中任一占位特征即视为无效


def main() -> int:  # 执行环境初始化并返回进程退出码
    """首次创建或补全 .env，不回显任何明文口令。"""
    created = not ENV_PATH.exists()  # 判断是否首次初始化
    values = parse_env(ENV_PATH.read_text(encoding="utf-8")) if not created else {}  # 读取既有配置
    changed = False  # 记录是否发生写入

    if is_placeholder(values.get("JWT_SECRET", "")) or len(values["JWT_SECRET"]) < 32:  # 密钥缺失或过短
        values["JWT_SECRET"] = secrets.token_hex(32)  # 生成 64 位十六进制随机密钥
        changed = True  # 标记配置已变更
    if is_placeholder(values.get("DEFAULT_ADMIN_PASSWORD", "")):  # 管理员口令缺失或为占位符
        values["DEFAULT_ADMIN_PASSWORD"] = secrets.token_urlsafe(18)  # 生成随机强口令
        changed = True  # 标记配置已变更
    values.setdefault("ENV", "production")  # 默认生产环境
    values.setdefault("SERVE_FRONTEND", "1")  # 默认单端口同源托管
    values.setdefault("LLM_MODE", "ollama")  # 默认优先本机 Ollama，不可用时自动降级到规则通道
    values.setdefault("MAX_CLEARANCE_LEVEL", "3")  # 默认密级上限

    if created or changed:  # 仅在必要时写盘
        ENV_PATH.write_text(  # 写入规范化环境配置
            "\n".join(f"{k}={v}" for k, v in values.items()) + "\n",  # 逐行拼接键值对
            encoding="utf-8",  # 统一 UTF-8 编码
        )  # 写入完成
        try:  # 尝试收紧文件权限
            ENV_PATH.chmod(0o600)  # 仅属主可读写
        except OSError:  # Windows 不支持时忽略
            pass  # 保持默认权限

    if created:  # 首次初始化提示
        print("==> 已生成 .env（随机密钥与管理员口令已写入文件）")  # 提示初始化完成
    elif changed:  # 补全配置提示
        print("==> 已补全 .env 中的安全配置项")  # 提示补全完成
    print("==> 登录账号 admin，密码见 .env 中的 DEFAULT_ADMIN_PASSWORD")  # 口令获取指引
    return 0  # 返回成功退出码


if __name__ == "__main__":  # 仅作为脚本直接执行时进入主流程
    sys.exit(main())  # 执行初始化并返回退出码
