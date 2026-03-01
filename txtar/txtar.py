import asyncio
import os
from typing import Dict


def parse_txtar(content: str) -> Dict[str, str]:
    files: Dict[str, str] = {}
    current_file = None
    current_content = []

    for line in content.splitlines(keepends=True):
        marker = " --\n"
        if len(line) >= len(marker) + 3 and line.startswith("-- ") and line.endswith(marker):
            if current_file:
                files[current_file] = "".join(current_content)
                current_content = []
            current_file = line[3:len(line) - len(marker)].strip()
        elif current_file is not None:
            current_content.append(line)

    if current_file:
        files[current_file] = "".join(current_content)

    return files


def format_txtar(files: Dict[str, str]) -> str:
    output = []
    for filename, content in files.items():
        output.append(f"-- {filename} --\n")
        output.append(content)
    return "".join(output)


async def write_txtar(layout: str, filename: str, content: str) -> None:
    loop = asyncio.get_event_loop()

    def read_write() -> None:
        files: Dict[str, str] = {}
        if os.path.exists(layout):
            with open(layout, "r") as f:
                files = parse_txtar(f.read())

        files[filename] = content

        with open(layout, "w") as f:
            f.write(format_txtar(files))

    try:
        await loop.run_in_executor(None, read_write)
    except OSError as e:
        raise RuntimeError(f"Failed to write to {layout}: {e}") from e


async def delete_txtar(layout: str, filename: str) -> None:
    loop = asyncio.get_event_loop()

    def read_write() -> None:
        files: Dict[str, str] = {}
        if os.path.exists(layout):
            with open(layout, "r") as f:
                files = parse_txtar(f.read())

        if filename not in files:
            raise RuntimeError(f"File {filename} not found in {layout}")

        del files[filename]

        with open(layout, "w") as f:
            f.write(format_txtar(files))

    try:
        await loop.run_in_executor(None, read_write)
    except OSError as e:
        raise RuntimeError(f"Failed to delete from {layout}: {e}") from e
