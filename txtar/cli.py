import argparse
import sys

from .txtar import write_txtar, delete_txtar


async def main() -> None:
    parser = argparse.ArgumentParser(description="Write/update file contents in txtar from stdin")
    parser.add_argument("--layout", "-l", required=True, help="Txtar file to update/create")
    parser.add_argument("--delete", action="store_true", help="Delete the specified file from the txtar")
    parser.add_argument("filename", help="Target file to write/update/delete within txtar")
    args = parser.parse_args()

    if args.delete:
        await delete_txtar(args.layout, args.filename)
    else:
        content = sys.stdin.read()
        await write_txtar(args.layout, args.filename, content)
