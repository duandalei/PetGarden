"""PetGarden CLI：serve（开发）/ portable（U 盘启动器同入口）。"""

import argparse
import sys

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def main() -> None:
    parser = argparse.ArgumentParser(prog="petgarden", description="PetGarden 班级宠物园")
    sub = parser.add_subparsers(dest="command", required=True)

    serve_p = sub.add_parser("serve", help="开发模式启动服务（仅本机 127.0.0.1）")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8000)
    sub.add_parser("portable", help="U 盘便携启动（单实例+全屏窗口）")

    args = parser.parse_args()

    if args.command == "portable":
        from petgarden.launcher import main as launcher_main

        raise SystemExit(launcher_main())

    if args.command == "serve":
        # 便携版删除局域网模式：只允许回环地址，0.0.0.0 直接拒绝
        if args.host not in _LOOPBACK_HOSTS:
            parser.error("只允许监听本机地址（127.0.0.1），不支持局域网访问。")
        import uvicorn

        from petgarden.config import Settings
        from petgarden.main import create_app

        app = create_app(Settings())
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
    sys.exit(0)
