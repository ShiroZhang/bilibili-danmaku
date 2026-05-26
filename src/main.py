"""B站直播弹幕抓取工具 - 主程序入口

用法:
    python -m src.main <room_id>
    python -m src.main <room_id> --config config/config.yaml
    python -m src.main <room_id> --web --port 8080
    python -m src.main <room_id> --no-display-enter
"""

from __future__ import annotations

import argparse
import asyncio
import signal
import sys
from pathlib import Path

import uvicorn

from .core.client import BilibiliLiveClient
from .utils.config import Config
from .utils.display import Display
from .utils.logger import Logger
from .web.server import DanmakuWebServer


def parse_args() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="B站直播弹幕实时抓取工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.main 123456              # 抓取直播间123456
  python -m src.main 123456 --uid 123    # 带UID连接
  python -m src.main 123456 -v           # 详细日志
  python -m src.main 123456 --web        # Web面板模式
  python -m src.main 123456 --show-enter # 显示进场消息
        """,
    )
    parser.add_argument("room_id", type=int, help="直播间ID")
    parser.add_argument(
        "--config", "-c",
        type=str,
        default="config/config.yaml",
        help="配置文件路径 (默认: config/config.yaml)",
    )
    parser.add_argument("--uid", type=int, default=0, help="用户UID (默认: 游客)")
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志 (DEBUG)")
    parser.add_argument("--show-enter", action="store_true", help="显示进场消息")
    parser.add_argument("--cookie", type=str, default="", help="SESSDATA cookie (登录后获取完整用户名)")
    parser.add_argument("--no-color", action="store_true", help="禁用彩色输出")
    parser.add_argument("--no-stats", action="store_true", help="禁用统计分析")
    parser.add_argument("--no-file-log", action="store_true", help="禁用文件日志")
    parser.add_argument("--web", action="store_true", help="启动Web面板 (FastAPI + SSE)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Web服务器地址 (默认: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Web服务器端口 (默认: 8080)")
    return parser.parse_args()


def apply_args(config: Config, args: argparse.Namespace) -> Config:
    """将命令行参数覆盖到配置"""
    config.room_id = args.room_id

    if args.uid:
        config.uid = args.uid
    if args.verbose:
        config.logging.level = "DEBUG"
    if args.show_enter:
        config.display.show_enter = True
    if args.cookie:
        config.cookie = args.cookie
    if args.no_color:
        config.display.colorize = False
    if args.no_stats:
        config.analysis.enabled = False
    if args.no_file_log:
        config.logging.file = False
    if args.host:
        config.web.host = args.host
    if args.port:
        config.web.port = args.port

    return config


async def async_main() -> None:
    """异步主函数"""
    args = parse_args()

    # 加载配置
    config_path = Path(args.config)
    if config_path.exists():
        config = Config.load(config_path)
    else:
        config = Config()

    config = apply_args(config, args)

    # 校验配置
    errors = config.validate()
    if errors:
        print("配置错误:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    # 初始化日志和显示
    logger = Logger(config.logging)
    display = Display(config.display)

    # 创建客户端（确保stats开启，web面板需要统计数据）
    config.analysis.enabled = config.analysis.enabled or args.web
    client = BilibiliLiveClient(config, logger, display)

    # Web 模式
    web_server: DanmakuWebServer | None = None
    if args.web:
        web_server = DanmakuWebServer(stats=client._stats)
        client.on_message(web_server.broadcast)
        logger.info("Web面板已启动: http://%s:%d", config.web.host, config.web.port)

    # 信号处理
    loop = asyncio.get_running_loop()

    def handle_signal(sig: int) -> None:
        logger.info("收到信号 %s，正在停止...", signal.Signals(sig).name)
        asyncio.create_task(client.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, handle_signal, sig)
        except NotImplementedError:
            try:
                signal.signal(sig, lambda s, _: asyncio.create_task(client.stop()))
            except AttributeError:
                pass

    # 启动
    server_task: asyncio.Task | None = None
    try:
        if web_server:
            uvicorn_config = uvicorn.Config(
                web_server.app,
                host=config.web.host,
                port=config.web.port,
                log_level="warning",
            )
            server = uvicorn.Server(uvicorn_config)
            server_task = asyncio.create_task(server.serve())
            try:
                await client.start()
            finally:
                server.should_exit = True
                server_task.cancel()
                try:
                    await server_task
                except (asyncio.CancelledError, Exception):
                    pass
        else:
            await client.start()
    except KeyboardInterrupt:
        pass
    finally:
        await client.stop()


def main() -> None:
    """主入口"""
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        print("\n用户中断，退出程序。")


if __name__ == "__main__":
    main()
