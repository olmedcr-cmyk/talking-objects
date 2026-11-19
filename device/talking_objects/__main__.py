"""`python -m talking_objects [--config config.env]`"""

from __future__ import annotations

import argparse
import asyncio
import logging

from . import config
from .app import App
from .status import serve


async def _main(env_file: str) -> None:
    app = App(config.load(env_file))
    await serve(app, app.settings.status_port)
    await app.run()


def print_tools(env_file: str) -> None:
    """Print each action's name, description and parameters (JSON Schema).

    They are the values to copy into the agent's client tools on ElevenLabs:
    a tool the agent has not been told about is never called.
    """
    import json

    app = App(config.load(env_file))
    tools = [
        {"name": a["name"], "description": a["description"], "parameters": a["input_schema"]}
        for a in app.actions.describe()
    ]
    print(json.dumps(tools, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(prog="talking_objects")
    parser.add_argument("--config", default="config.env", help="path to config.env")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--print-tools", action="store_true",
                        help="print the actions (name, description, parameters) and exit")
    args = parser.parse_args()
    if args.print_tools:
        logging.basicConfig(level=logging.ERROR)
        print_tools(args.config)
        return
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    try:
        asyncio.run(_main(args.config))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
