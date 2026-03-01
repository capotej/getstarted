import os
import tempfile

import pytest

from txtar import parse_txtar, format_txtar, write_txtar, delete_txtar


def test_parse_txtar_single_file():
    content = "-- file.txt --\nhello world\n"
    files = parse_txtar(content)
    assert files == {"file.txt": "hello world\n"}


def test_parse_txtar_multiple_files():
    content = "-- file1.txt --\ncontent 1\n-- file2.txt --\ncontent 2\n"
    files = parse_txtar(content)
    assert files == {"file1.txt": "content 1\n", "file2.txt": "content 2\n"}


def test_parse_txtar_empty_content():
    files = parse_txtar("")
    assert files == {}


def test_parse_txtar_multiline_content():
    content = "-- file.txt --\nline 1\nline 2\nline 3\n"
    files = parse_txtar(content)
    assert files == {"file.txt": "line 1\nline 2\nline 3\n"}


def test_format_txtar_single_file():
    files = {"file.txt": "content\n"}
    output = format_txtar(files)
    assert output == "-- file.txt --\ncontent\n"


def test_format_txtar_multiple_files():
    files = {"file1.txt": "content 1\n", "file2.txt": "content 2\n"}
    output = format_txtar(files)
    assert "-- file1.txt --\ncontent 1\n" in output
    assert "-- file2.txt --\ncontent 2\n" in output


def test_format_txtar_roundtrip():
    original = "-- file1.txt --\ncontent 1\n-- file2.txt --\ncontent 2\n"
    files = parse_txtar(original)
    formatted = format_txtar(files)
    assert formatted == original


@pytest.mark.asyncio
async def test_write_txtar_create_new():
    with tempfile.TemporaryDirectory() as tmpdir:
        layout = os.path.join(tmpdir, "test.txtar")
        await write_txtar(layout, "file.txt", "content\n")

        with open(layout, "r") as f:
            content = f.read()
        
        assert "-- file.txt --" in content
        assert "content\n" in content


@pytest.mark.asyncio
async def test_write_txtar_append_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        layout = os.path.join(tmpdir, "test.txtar")
        await write_txtar(layout, "file1.txt", "content 1\n")
        await write_txtar(layout, "file2.txt", "content 2\n")

        with open(layout, "r") as f:
            content = f.read()
        
        assert "-- file1.txt --" in content
        assert "-- file2.txt --" in content


@pytest.mark.asyncio
async def test_write_txtar_update_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        layout = os.path.join(tmpdir, "test.txtar")
        await write_txtar(layout, "file.txt", "old content\n")
        await write_txtar(layout, "file.txt", "new content\n")

        with open(layout, "r") as f:
            content = f.read()
        
        assert "new content\n" in content
        assert "old content" not in content


@pytest.mark.asyncio
async def test_delete_txtar_existing_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        layout = os.path.join(tmpdir, "test.txtar")
        await write_txtar(layout, "file1.txt", "content 1\n")
        await write_txtar(layout, "file2.txt", "content 2\n")
        await delete_txtar(layout, "file1.txt")

        with open(layout, "r") as f:
            content = f.read()
        
        assert "-- file1.txt --" not in content
        assert "-- file2.txt --" in content


@pytest.mark.asyncio
async def test_delete_txtar_nonexistent_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        layout = os.path.join(tmpdir, "test.txtar")
        await write_txtar(layout, "file.txt", "content\n")

        with pytest.raises(RuntimeError) as context:
            await delete_txtar(layout, "nonexistent.txt")
        
        assert "File nonexistent.txt not found" in str(context.value)
