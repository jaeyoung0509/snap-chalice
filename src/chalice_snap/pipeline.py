from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .template_patch import PatchResult, load_template, patch_template, save_template


class ConfigError(RuntimeError):
    pass


@dataclass
class DeployResult:
    template_path: Path
    output_dir: Path
    stack_name: str
    alias: str
    stage: str
    patch_result: PatchResult


def load_app_name(project_dir: Path) -> str:
    cfg_path = project_dir / ".chalice" / "config.json"
    try:
        with cfg_path.open("r", encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError as exc:
        raise ConfigError(f"Missing Chalice config at {cfg_path}") from exc
    try:
        return config["app_name"]
    except KeyError as exc:
        raise ConfigError("Chalice config is missing 'app_name'") from exc


def chalice_package(project_dir: Path, stage: str, output_dir: Path, template_format: str = "yaml") -> None:
    cmd = [
        "chalice",
        "package",
        str(output_dir),
        "--stage",
        stage,
        "--template-format",
        template_format,
    ]
    subprocess.run(cmd, check=True, cwd=project_dir)


def find_template_file(output_dir: Path, template_format: str) -> Path:
    candidates = [
        output_dir / f"sam.{template_format}",
        output_dir / f"template.{template_format}",
        output_dir / "template.json",
        output_dir / "template.yaml",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not find template file in {output_dir}")


def sam_deploy(template_path: Path, stack_name: str, extra_args: Iterable[str]) -> None:
    cmd = [
        "sam",
        "deploy",
        "--template-file",
        str(template_path),
        "--stack-name",
        stack_name,
        "--capabilities",
        "CAPABILITY_IAM",
        "--no-confirm-changeset",
        "--no-fail-on-empty-changeset",
    ]
    cmd.extend(extra_args)
    subprocess.run(cmd, check=True)


def deploy(
    project_dir: Path,
    stage: str,
    alias: str = "live",
    output_dir: Path | None = None,
    template_format: str = "yaml",
    stack_name: str | None = None,
    run_sam_deploy: bool = True,
    extra_sam_args: Iterable[str] | None = None,
    keep_artifacts: bool = False,
) -> DeployResult:
    project_dir = project_dir.resolve()
    work_dir = output_dir or Path(tempfile.mkdtemp(prefix="chalice-snap-"))
    extra_sam_args = list(extra_sam_args or [])

    app_name = load_app_name(project_dir)
    computed_stack_name = stack_name or f"{app_name}-{stage}-snap"

    chalice_package(project_dir, stage, work_dir, template_format)
    template_path = find_template_file(work_dir, template_format)

    template = load_template(str(template_path))
    patch_result = patch_template(template, alias=alias)
    save_template(patch_result.template, str(template_path))

    if run_sam_deploy:
        sam_deploy(template_path, computed_stack_name, extra_sam_args)

    if not keep_artifacts and output_dir is None:
        shutil.rmtree(work_dir, ignore_errors=True)

    return DeployResult(
        template_path=template_path,
        output_dir=work_dir,
        stack_name=computed_stack_name,
        alias=alias,
        stage=stage,
        patch_result=patch_result,
    )
