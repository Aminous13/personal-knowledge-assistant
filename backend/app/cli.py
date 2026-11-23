from argparse import ArgumentParser
from getpass import getpass
from pathlib import Path
from secrets import token_urlsafe
import os
import sys
from urllib.parse import urlsplit

import uvicorn

from app.config import DEFAULT_MODEL, MODEL_NAMES, default_database
from app.db import database_engine, new_id, transaction
from app.integrations.backup import MaintenanceError, backup, checksum, exclusive_instance, restore
from app.integrations.credentials import Credentials, CredentialsError
from app.main import create_app
from app.maintenance import prepare_database
from app.modules.audit import record
from app.modules.model_connections import active_connection, load_key, save_connection


def _parser():
    parser = ArgumentParser(description="AI Personal OS V0.1 本机后端")
    parser.add_argument("--db", type=Path, default=default_database())
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="启动回环 HTTP 服务")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--dev-origin", help="受控开发代理的回环 Origin，例如 http://127.0.0.1:5173")
    commands.add_parser("migrate", help="校验及迁移数据库")
    backup_command = commands.add_parser("backup", help="生成一致性 SQLite 备份")
    backup_command.add_argument("--directory", type=Path)
    restore_command = commands.add_parser("restore", help="从已验证的备份恢复")
    restore_command.add_argument("source", type=Path)
    restore_command.add_argument("--directory", type=Path)
    restore_command.add_argument("--sha256", required=True)
    restore_command.add_argument("--confirm", help="传入命令显示的完整恢复确认文字，或在终端输入")
    configure = commands.add_parser("set-credential", help="在本机 Windows 凭据管理器中配置密钥")
    configure.add_argument("--model", choices=MODEL_NAMES)
    return parser


def _start(args, path, parser):
    if not 1 <= args.port <= 65535:
        parser.error("端口须为 1–65535。")
    if args.dev_origin:
        try:
            origin = urlsplit(args.dev_origin)
            valid = (origin.scheme == "http" and origin.hostname == "127.0.0.1" and origin.port
                     and args.dev_origin == f"http://127.0.0.1:{origin.port}")
        except ValueError:
            valid = False
        if not valid:
            parser.error("开发代理 Origin 必须是显式端口的 127.0.0.1 HTTP 地址。")
    explicit = os.getenv("PERSONAL_OS_SESSION_TOKEN")
    if explicit is not None and (len(explicit) < 32 or not explicit.isascii() or any(c.isspace() for c in explicit)):
        parser.error("PERSONAL_OS_SESSION_TOKEN 必须是至少 32 个无空白的 ASCII 字符。")
    if explicit is None and not sys.stdout.isatty():
        parser.error("非交互启动须设置 PERSONAL_OS_SESSION_TOKEN。")
    startup = token_urlsafe(32) if explicit is None else None
    if startup:
        print(f"一次性启动码（两分钟内兑换）\n{startup}", flush=True)
    app = create_app(path, session_token=explicit, startup_code=startup, port=args.port, dev_origin=args.dev_origin)
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


def _check_restored_credentials(path):
    engine = database_engine(path)
    try:
        with transaction(engine) as db:
            row = active_connection(db)
            reference = row.credential_reference if row else None
        if reference and not load_key(Credentials(), reference):
            print("备份引用的 Windows 凭据在当前账户不可用，请重新配置。", file=sys.stderr)
    finally:
        engine.dispose()


def _configure_credential(path, model):
    if sys.platform != "win32" or not sys.stdin.isatty():
        raise CredentialsError("请在 Windows 交互终端配置凭据。")
    secret = getpass("百炼 API Key（不回显） ").strip()
    if not secret:
        raise CredentialsError("百炼 API Key 不能为空。")
    engine = database_engine(path)
    credentials = Credentials()
    reference = new_id()
    try:
        with transaction(engine) as db:
            row = active_connection(db)
            previous = row.credential_reference if row else None
            expected = row.revision if row else 0
            model = model or (row.model_name if row else DEFAULT_MODEL)
        credentials.put(reference, secret)
        try:
            if credentials.get(reference) != secret:
                raise CredentialsError("Windows 凭据读回失败。")
            with transaction(engine, write=True) as db:
                row = save_connection(db, expected, model, credential_reference=reference)
                record(db, new_id(), "model.credential_updated", "model_connection", row.id)
        except BaseException:
            try:
                credentials.delete(reference)
            except CredentialsError:
                pass
            raise
        if previous:
            try:
                credentials.delete(previous)
            except CredentialsError:
                print("新凭据已启用，旧凭据未能由系统移除。", file=sys.stderr)
    finally:
        engine.dispose()


def main():
    parser = _parser()
    args = parser.parse_args()
    path = args.db.resolve()
    if args.command == "serve":
        _start(args, path, parser)
        return
    directory = (getattr(args, "directory", None) or path.parent / "backups").resolve()
    try:
        with exclusive_instance(path):
            if args.command == "restore":
                phrase = f"RESTORE {path} {args.sha256.lower()}"
                if args.confirm is None and sys.stdin.isatty():
                    print(f"请完整输入以下确认文字\n{phrase}")
                    args.confirm = input().strip()
                if args.confirm != phrase:
                    parser.error(f"恢复需要确认完整文字：{phrase}")
                previous = restore(path, args.source, args.sha256, directory)
                _check_restored_credentials(path)
                print(f"已恢复 {path}")
                if previous:
                    print(f"原库备份 {previous}")
            elif args.command == "backup":
                snapshot = backup(path, directory)
                print(f"{snapshot}\nSHA-256 {checksum(snapshot)}")
            else:
                prepare_database(path, directory)
                if args.command == "set-credential":
                    _configure_credential(path, args.model)
                    print("已配置 Windows 模型凭据。")
                else:
                    print(f"已校验数据库 {path}")
    except (CredentialsError, MaintenanceError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
