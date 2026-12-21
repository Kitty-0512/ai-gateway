"""交互式配置本机 MySQL；管理员密码只在终端输入，不写入文件。"""

from __future__ import annotations

import getpass
import re
import secrets
from pathlib import Path

import pymysql


BACKEND_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_ROOT / ".env"
ENV_EXAMPLE = BACKEND_ROOT / ".env.example"
DATABASE = "ai_analyzer"


def set_env_value(contents: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
    line = f"{key}={value}"
    return pattern.sub(line, contents) if pattern.search(contents) else contents.rstrip() + "\n" + line + "\n"


def main() -> None:
    admin_user = input("MySQL 管理员用户名 [root]: ").strip() or "root"
    admin_password = getpass.getpass("MySQL 管理员密码（输入时不显示）: ")
    app_user = "ecommerce_" + secrets.token_hex(4)
    app_password = secrets.token_hex(20)
    admin_token = secrets.token_urlsafe(32)

    try:
        connection = pymysql.connect(
            host="127.0.0.1", port=3306, user=admin_user,
            password=admin_password, autocommit=True,
            connect_timeout=5,
        )
    except pymysql.err.OperationalError as exc:
        if exc.args and exc.args[0] == 1045:
            raise SystemExit(
                f"MySQL 拒绝 {admin_user}@localhost 登录。请核对 MySQL 用户名和密码；"
                "此处不是 Windows 用户名，连接失败时 .env 不会修改。"
            ) from None
        raise SystemExit(f"无法连接本机 MySQL（错误码 {exc.args[0]}）。请检查 MySQL 服务和端口 3306。") from None
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DATABASE}` CHARACTER SET utf8mb4")
            cursor.execute("CREATE USER %s@'localhost' IDENTIFIED BY %s", (app_user, app_password))
            cursor.execute(f"GRANT ALL PRIVILEGES ON `{DATABASE}`.* TO %s@'localhost'", (app_user,))
    finally:
        connection.close()

    contents = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ENV_EXAMPLE.read_text(encoding="utf-8")
    for key, value in {
        "MYSQL_HOST": "localhost",
        "MYSQL_PORT": "3306",
        "MYSQL_USER": app_user,
        "MYSQL_PASSWORD": app_password,
        "MYSQL_DATABASE": DATABASE,
        "ECOMMERCE_ADMIN_TOKEN": admin_token,
        "MCP_SERVER_ENABLED": "false",
        "FS_MCP_SERVER_ENABLED": "false",
        "FETCH_MCP_SERVER_ENABLED": "false",
    }.items():
        contents = set_env_value(contents, key, value)
    ENV_FILE.write_text(contents, encoding="utf-8")
    print("MySQL 数据库和项目专用账号已创建，连接信息已写入 backend/.env。")
    print("管理员密码未保存；请不要把 backend/.env 发给他人。")


if __name__ == "__main__":
    main()
