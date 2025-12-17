import sys
from pathlib import Path

import click

from .pipeline import ConfigError, deploy as run_deploy


@click.group()
def cli():
    """Chalice SnapStart IaC wrapper."""


@cli.command(context_settings=dict(ignore_unknown_options=True, allow_extra_args=True))
@click.option("--stage", default="dev", show_default=True, help="Chalice stage to package/deploy.")
@click.option("--alias", default="live", show_default=True, help="Lambda alias to target.")
@click.option("--template-format", type=click.Choice(["yaml", "json"]), default="yaml", show_default=True)
@click.option("--output-dir", type=click.Path(file_okay=False, dir_okay=True), help="Where to place chalice package output.")
@click.option("--project-dir", type=click.Path(file_okay=False, dir_okay=True), default=".", show_default=True)
@click.option("--stack-name", help="Override CloudFormation/SAM stack name.")
@click.option("--no-sam-deploy", is_flag=True, help="Skip running 'sam deploy'.")
@click.option("--keep-artifacts", is_flag=True, help="Keep packaged artifacts when using a temp output dir.")
@click.pass_context
def deploy(
    ctx: click.Context,
    stage: str,
    alias: str,
    template_format: str,
    output_dir: str | None,
    project_dir: str,
    stack_name: str | None,
    no_sam_deploy: bool,
    keep_artifacts: bool,
):
    """Package -> patch template -> sam deploy."""
    try:
        result = run_deploy(
            project_dir=Path(project_dir),
            stage=stage,
            alias=alias,
            output_dir=Path(output_dir) if output_dir else None,
            template_format=template_format,
            stack_name=stack_name,
            run_sam_deploy=not no_sam_deploy,
            extra_sam_args=ctx.args,
            keep_artifacts=keep_artifacts,
        )
    except ConfigError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)
    except Exception as exc:  # pragma: no cover - catch-all for CLI
        click.echo(f"Deployment failed: {exc}", err=True)
        sys.exit(1)

    click.echo(f"Patched template ({result.alias}) at {result.template_path}")
    if not no_sam_deploy:
        click.echo(f"Deployed stack: {result.stack_name}")


if __name__ == "__main__":
    cli()
