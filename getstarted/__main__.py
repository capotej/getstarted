#!/usr/bin/env python3

import argparse
import asyncio
import os
import sys
from importlib import resources
from pathlib import Path
from typing import Dict, List, Optional, Set

import aiofiles
from rich.console import Console
from rich.progress import Progress, TaskID
from rich import print as rprint
import inquirer
from txtar import parse_txtar

console = Console()


def get_module_root() -> Path:
    try:
        with resources.path("getstarted", "__init__.py") as p:
            return p.parent.parent
    except (ImportError, FileNotFoundError):
        return Path(__file__).parent.parent


def get_project_name() -> str:
    return os.path.basename(os.getcwd())


def get_available_layouts() -> List[str]:
    projects_dir = get_module_root() / "layouts" / "projects"
    if not projects_dir.exists():
        return []
    return sorted([f.stem for f in projects_dir.glob("*.txtar")])


def get_available_skills() -> Dict[str, str]:
    skills_dir = get_module_root() / "layouts" / "skills"
    if not skills_dir.exists():
        return {}
    
    skills: Dict[str, str] = {}
    for skill_file in sorted(skills_dir.glob("*.txtar")):
        skill_name = skill_file.stem
        skill_content = read_txtar(skill_file)
        
        if "SKILL.md" in skill_content:
            skill_md = skill_content["SKILL.md"]
            for line in skill_md.splitlines():
                if line.startswith("description:"):
                    description = line.split(":", 1)[1].strip().strip('"\'')
                    skills[skill_name] = description
                    break
            if skill_name not in skills:
                skills[skill_name] = skill_name
        else:
            skills[skill_name] = skill_name
    
    return skills


def get_installed_skills() -> Set[str]:
    skills_dir = Path.cwd() / ".agents" / "skills"
    if not skills_dir.exists():
        return set()
    return {d.name for d in skills_dir.iterdir() if d.is_dir()}


def read_txtar(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    with open(path, "r") as f:
        return parse_txtar(f.read())


async def run_hook(layout: str, hook_type: str) -> None:
    hook_path = get_module_root() / "layouts" / "projects" / f"{layout}.{hook_type}"
    if not hook_path.exists():
        return

    with open(hook_path, "r") as f:
        hook_content = f.read()
    lines = [line for line in hook_content.split("\n") if not line.startswith("#!")]
    hook_preview = " ".join(lines)[:100]

    process = await asyncio.create_subprocess_exec(
        str(hook_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    with Progress(console=console, expand=False) as progress:
        task = progress.add_task(f"[cyan]{hook_type} hook: {hook_preview}[/cyan]", total=100)
        stdout, stderr = await process.communicate()
        progress.update(task, completed=100)

    if stdout:
        rprint(f"[dim]Output:[/dim]\n{stdout.decode()}")
    if process.returncode != 0 and stderr:
        rprint(f"[red]Errors:[/red]\n{stderr.decode()}")

    if process.returncode != 0:
        raise RuntimeError(
            f"Hook {hook_path} failed with return code {process.returncode}"
        )


async def write_files(files: Dict[str, str]) -> None:
    existing_files = [f for f in files.keys() if Path(f).exists()]

    if existing_files:
        rprint()
        rprint("The following files already exist:")
        for f in existing_files:
            rprint(f"  - {f}")
        rprint()
        questions = [
            inquirer.List(
                "action",
                message="How would you like to proceed?",
                choices=[
                    ("Skip existing files", "skip"),
                    ("Overwrite all", "overwrite"),
                    ("Cancel", "cancel"),
                ],
                default="skip",
            )
        ]
        answers = inquirer.prompt(questions)
        if not answers or answers["action"] == "cancel":
            rprint("[yellow]Cancelled[/yellow]")
            return
        if answers["action"] == "skip":
            files = {k: v for k, v in files.items() if k not in existing_files}

    if not files:
        rprint("[dim]No files to write[/dim]")
        return

    sorted_files = sorted(files.items())

    async def write_file(filename: str, content: str, task_id: TaskID) -> None:
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(filename, "w") as f:
            await f.write(content)
        progress.update(task_id, completed=100)

    with Progress(console=console, expand=False) as progress:
        task_ids = {}
        tasks = []
        for filename, content in sorted_files:
            task_id = progress.add_task(f"[cyan]{filename}[/cyan]", total=100)
            task_ids[task_id] = filename
            tasks.append(write_file(filename, content, task_id))
        
        await asyncio.gather(*tasks)


def interactive_menu() -> tuple[Optional[str], Set[str]]:
    layouts = get_available_layouts()
    skills = get_available_skills()
    installed_skills = get_installed_skills()

    layout_options = ["none"] + layouts

    project_name = get_project_name()
    rprint(f"[bold cyan]Project:[/bold cyan] {project_name}")
    rprint()

    layout_questions = [
        inquirer.List(
            "layout",
            message="Choose a layout",
            choices=[(opt, opt) for opt in layout_options],
            default="none",
        )
    ]
    layout_answers = inquirer.prompt(layout_questions)
    if not layout_answers:
        return None, set()

    selected_layout: Optional[str] = None
    selected_skills: Set[str] = set()

    if layout_answers["layout"] != "none":
        selected_layout = layout_answers["layout"]

    if skills:
        if installed_skills >= set(skills.keys()):
            rprint("[dim]All available skills are already installed:[/dim]")
            for skill in sorted(installed_skills):
                description = skills.get(skill, skill)
                rprint(f"  - {skill} - {description}")
            sys.exit(0)
        
        rprint()
        skill_choices = [(f"{skill} - {description}", skill) for skill, description in skills.items()]
        skill_questions = [
            inquirer.Checkbox(
                "skills",
                message="Choose skills (optional)",
                choices=skill_choices,
                default=list(installed_skills & set(skills.keys())),
            )
        ]
        skill_answers = inquirer.prompt(skill_questions)
        if skill_answers and skill_answers["skills"]:
            selected_skills.update(skill_answers["skills"])

    return selected_layout, selected_skills


async def main_async(
    layout: Optional[str] = None, skills: Optional[List[str]] = None
) -> None:
    if skills is None:
        skills = []

    available_layouts = get_available_layouts()
    if not available_layouts:
        rprint("[dim]No layouts available in layouts/projects/[/dim]")
        return

    if layout:
        project_name = get_project_name()
        rprint(f"[bold cyan]Project:[/bold cyan] {project_name}")
        rprint()
        selected_layout = layout
        selected_skills = set(skills)
    else:
        selected_layout, selected_skills = interactive_menu()

    rprint()
    if selected_layout:
        rprint(f"[bold green]Applying layout:[/bold green] {selected_layout}")
    rprint(f"[bold green]Applying skills:[/bold green] {', '.join(sorted(selected_skills)) or 'none'}")

    files: Dict[str, str] = {}
    if selected_layout:
        await run_hook(selected_layout, "before")
        layout_path = (
            get_module_root() / "layouts" / "projects" / f"{selected_layout}.txtar"
        )
        files = read_txtar(layout_path)

    for skill in selected_skills:
        skill_path = get_module_root() / "layouts" / "skills" / f"{skill}.txtar"
        skill_files = read_txtar(skill_path)
        skill_name = skill
        for filename, content in skill_files.items():
            files[f".agents/skills/{skill_name}/{filename}"] = content

    await write_files(files)

    if selected_layout:
        await run_hook(selected_layout, "after")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate project layouts from templates"
    )
    parser.add_argument("--layout", "-l", help="Layout to apply")
    parser.add_argument("--skill", "-s", action="append", help="Skills to apply")
    args = parser.parse_args()

    layout = args.layout
    skills = args.skill or []

    try:
        asyncio.run(main_async(layout, skills))
    except KeyboardInterrupt:
        rprint("\n[yellow]Cancelled[/yellow]")
        sys.exit(1)


if __name__ == "__main__":
    main()
