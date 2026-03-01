import os
import shutil
import tempfile
from unittest.mock import patch
from pathlib import Path

import pytest

from getstarted.__main__ import (
    get_module_root,
    get_available_layouts,
    get_available_skills,
    get_installed_skills,
    read_txtar,
    write_files,
    main_async,
    interactive_menu,
)


@pytest.fixture
def test_dir():
    tmpdir = tempfile.mkdtemp()
    original_cwd = os.getcwd()
    os.chdir(tmpdir)
    yield tmpdir
    os.chdir(original_cwd)
    shutil.rmtree(tmpdir, ignore_errors=True)


def test_get_module_root():
    root = get_module_root()
    assert isinstance(root, Path)
    assert root.exists()


def test_get_available_layouts():
    layouts = get_available_layouts()
    assert isinstance(layouts, list)
    assert "python" in layouts


def test_get_available_skills():
    skills = get_available_skills()
    assert isinstance(skills, dict)
    assert "uv" in skills
    assert "changelog" in skills
    assert "Use `uv`" in skills["uv"]
    assert "changelogs" in skills["changelog"]


def test_get_installed_skills_none(test_dir):
    installed = get_installed_skills()
    assert isinstance(installed, set)
    assert len(installed) == 0


def test_get_installed_skills_some(test_dir):
    Path(".agents").mkdir()
    Path(".agents/skills").mkdir()
    Path(".agents/skills/uv").mkdir()
    Path(".agents/skills/changelog").mkdir()
    Path(".agents/skills/commit").mkdir()

    installed = get_installed_skills()
    assert isinstance(installed, set)
    assert len(installed) == 3
    assert "uv" in installed
    assert "changelog" in installed
    assert "commit" in installed


def test_get_installed_skills_partial(test_dir):
    Path(".agents").mkdir()
    Path(".agents/skills").mkdir()
    Path(".agents/skills/uv").mkdir()
    Path(".agents/skills/empty_dir.txt").write_text("not a directory")

    installed = get_installed_skills()
    assert isinstance(installed, set)
    assert len(installed) == 1
    assert "uv" in installed
    assert "empty_dir.txt" not in installed


def test_interactive_menu_all_skills_installed(test_dir):
    Path(".agents").mkdir()
    Path(".agents/skills").mkdir()
    Path(".agents/skills/uv").mkdir()
    Path(".agents/skills/changelog").mkdir()
    Path(".agents/skills/commit").mkdir()

    with patch("getstarted.__main__.inquirer.prompt") as mock_prompt:
        mock_prompt.return_value = {"layout": "none"}

        with patch("getstarted.__main__.rprint") as mock_print:
            with pytest.raises(SystemExit) as exc_info:
                interactive_menu()

    assert exc_info.value.code == 0
    assert mock_prompt.call_count == 1
    assert mock_print.call_count >= 4


def test_read_txtar_existing():
    root = get_module_root()
    layout_path = root / "layouts" / "projects" / "python.txtar"
    files = read_txtar(layout_path)
    assert isinstance(files, dict)
    assert "AGENTS.md" in files


def test_read_txtar_nonexistent():
    files = read_txtar(Path("/nonexistent/file.txtar"))
    assert files == {}


@pytest.mark.asyncio
async def test_write_files_new(test_dir):
    files = {
        "test.txt": "hello world",
        "nested/deep/file.txt": "content",
    }

    await write_files(files)

    assert Path("test.txt").exists()
    assert Path("test.txt").read_text() == "hello world"
    assert Path("nested/deep/file.txt").exists()
    assert Path("nested/deep/file.txt").read_text() == "content"


@pytest.mark.asyncio
@patch("getstarted.__main__.inquirer.prompt")
async def test_write_files_existing_skip(mock_prompt, test_dir):
    Path("existing.txt").write_text("old content")
    files = {
        "existing.txt": "new content",
        "new.txt": "new file",
    }

    mock_prompt.return_value = {"action": "skip"}

    await write_files(files)

    assert Path("existing.txt").read_text() == "old content"
    assert Path("new.txt").read_text() == "new file"


@pytest.mark.asyncio
@patch("getstarted.__main__.inquirer.prompt")
async def test_write_files_existing_overwrite(mock_prompt, test_dir):
    Path("existing.txt").write_text("old content")
    files = {
        "existing.txt": "new content",
        "new.txt": "new file",
    }

    mock_prompt.return_value = {"action": "overwrite"}

    await write_files(files)

    assert Path("existing.txt").read_text() == "new content"
    assert Path("new.txt").read_text() == "new file"


@pytest.mark.asyncio
@patch("getstarted.__main__.inquirer.prompt")
async def test_write_files_existing_cancel(mock_prompt, test_dir):
    Path("existing.txt").write_text("old content")
    files = {
        "existing.txt": "new content",
    }

    mock_prompt.return_value = {"action": "cancel"}

    await write_files(files)

    assert Path("existing.txt").read_text() == "old content"


@pytest.mark.asyncio
async def test_write_files_empty_dict(test_dir):
    await write_files({})
    pass


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
async def test_main_async_python_layout(mock_run_hook, test_dir):
    mock_run_hook.return_value = None

    await main_async(layout="python", skills=[])

    assert Path("AGENTS.md").exists()
    assert "use `ty` for type checking" in Path("AGENTS.md").read_text()
    assert mock_run_hook.call_count == 2
    mock_run_hook.assert_any_call("python", "before")
    mock_run_hook.assert_any_call("python", "after")


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.interactive_menu")
async def test_main_async_with_skill(mock_menu, mock_run_hook, test_dir):
    mock_run_hook.return_value = None
    mock_menu.return_value = (None, {"changelog"})

    await main_async(layout=None, skills=["changelog"])

    assert Path(".agents/skills/changelog/SKILL.md").exists()


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.interactive_menu")
async def test_main_async_layout_and_skill(mock_menu, mock_run_hook, test_dir):
    mock_run_hook.return_value = None
    mock_menu.return_value = (None, {"uv"})

    await main_async(layout="python", skills=["uv"])

    assert Path("AGENTS.md").exists()
    assert Path(".agents/skills/uv/SKILL.md").exists()
    assert mock_run_hook.call_count == 2


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.interactive_menu")
async def test_main_async_multiple_skills(mock_menu, mock_run_hook, test_dir):
    mock_run_hook.return_value = None
    mock_menu.return_value = (None, {"uv", "changelog"})

    await main_async(layout=None, skills=["uv", "changelog"])

    assert Path(".agents/skills/uv/SKILL.md").exists()
    assert Path(".agents/skills/changelog/SKILL.md").exists()


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.interactive_menu")
async def test_main_async_no_layout_no_skills(mock_menu, mock_run_hook, test_dir):
    mock_run_hook.return_value = None
    mock_menu.return_value = (None, set())

    await main_async(layout=None, skills=[])

    assert not Path("AGENTS.md").exists()


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.inquirer.prompt")
async def test_main_async_interactive_cancelled(mock_prompt, mock_run_hook, test_dir):
    mock_prompt.return_value = None
    mock_run_hook.return_value = None

    await main_async(layout=None, skills=None)

    assert not Path("AGENTS.md").exists()
    mock_run_hook.assert_not_called()


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
async def test_hook_execution_python_before(mock_run_hook, test_dir):
    await main_async(layout="python", skills=[])

    assert mock_run_hook.call_count == 2
    calls = mock_run_hook.call_args_list
    assert calls[0][0] == ("python", "before")
    assert calls[1][0] == ("python", "after")


@pytest.mark.asyncio
async def test_layout_creates_correct_files(test_dir):
    await main_async(layout="python", skills=[])

    root = get_module_root()
    layout_path = root / "layouts" / "projects" / "python.txtar"
    expected_files = read_txtar(layout_path)

    for filename in expected_files.keys():
        assert Path(filename).exists(), f"File {filename} was not created"
        assert Path(filename).read_text() == expected_files[filename], f"Content mismatch for {filename}"


@pytest.mark.asyncio
@patch("getstarted.__main__.run_hook")
@patch("getstarted.__main__.interactive_menu")
async def test_skill_creates_correct_structure(mock_menu, mock_run_hook, test_dir):
    mock_run_hook.return_value = None
    mock_menu.return_value = (None, {"changelog"})

    await main_async(layout=None, skills=["changelog"])

    root = get_module_root()
    skill_path = root / "layouts" / "skills" / "changelog.txtar"
    skill_files = read_txtar(skill_path)

    for filename in skill_files.keys():
        full_path = Path(f".agents/skills/changelog/{filename}")
        assert full_path.exists(), f"Skill file {full_path} was not created"
        assert full_path.read_text() == skill_files[filename], f"Content mismatch for {full_path}"
