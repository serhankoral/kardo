from __future__ import annotations

import argparse
import asyncio
import json
import sys
import threading

import uvicorn

from .app import create_app
from .config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Kardo's loopback-only backend")
    parser.add_argument("--port", type=int, default=49173)
    arguments = parser.parse_args()
    if not 0 <= arguments.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    configuration = Settings.from_environment()
    asyncio.run(serve(configuration, arguments.port))


async def serve(configuration: Settings, port: int) -> None:
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(configuration),
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_config=None,
        )
    )

    def read_shutdown_request() -> None:
        command = sys.stdin.readline()
        if command == "" or command.strip() == "shutdown":
            server.should_exit = True

    threading.Thread(target=read_shutdown_request, name="kardo-shutdown", daemon=True).start()
    serving = asyncio.create_task(server.serve())
    while not server.started and not serving.done():
        await asyncio.sleep(0.01)
    if serving.done():
        await serving
        return

    actual_port = server.servers[0].sockets[0].getsockname()[1]
    print(json.dumps({"event": "ready", "port": actual_port}), flush=True)
    await serving


if __name__ == "__main__":
    main()
