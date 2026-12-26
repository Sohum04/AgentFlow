import asyncio
import sys
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path
from time import monotonic

from .inference import ConfigurationError
from .toolbox import Arguments, registry

audit: ContextVar[Callable[[str, str, str, int], None] | None] = ContextVar(
    "audit", default=None
)


def authorize(value: str, permissions: list[str]) -> str:
    name = value.partition(":")[2]
    if name not in registry or name not in permissions:
        raise ConfigurationError(
            "Select an enabled tool and an agent granting permission."
        )
    return name


async def invoke(node: str, name: str, text: str) -> str:
    args = Arguments(name=name, text=text)
    start = monotonic()
    status = "failed"
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        str(Path(__file__).with_name("toolbox.py")),
        env={},
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(5):
            out, _ = await process.communicate(args.model_dump_json().encode())
        if process.returncode or not out:
            raise ValueError("Tool rejected input")
        status = "succeeded"
        return out.decode()
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
        if log := audit.get():
            log(node, name, status, int((monotonic() - start) * 1000))
