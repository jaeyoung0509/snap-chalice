import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from chalice_snap import pipeline


@pytest.mark.integration
def test_chalice_package_and_patch_end_to_end(tmp_path: Path):
    # Copy sample Chalice app to temp dir
    src = Path(__file__).parent / "fixtures" / "demoapp"
    project_dir: Path = tmp_path / "demoapp"
    shutil.copytree(src, project_dir)

    out_dir: Path = tmp_path / "out"

    result = pipeline.deploy(
        project_dir=project_dir,
        stage="dev",
        alias="live",
        output_dir=out_dir,
        run_sam_deploy=False,  # avoid actual deploy; just package+patch
        keep_artifacts=True,
    )

    template_path = result.template_path
    assert template_path.exists()

    tpl = yaml.safe_load(template_path.read_text(encoding="utf-8"))
    fn_props = tpl["Resources"]["APIHandler"]["Properties"]
    assert fn_props["AutoPublishAlias"] == "live"
    assert fn_props["SnapStart"] == {"ApplyOn": "PublishedVersions"}

    uri_field: str | dict[str, Any] = tpl["Resources"]["RestAPI"]["Properties"]["DefinitionBody"]["paths"]["/"]["get"][
        "x-amazon-apigateway-integration"
    ]["uri"]
    if isinstance(uri_field, str):
        patched_uri: str = uri_field
    elif isinstance(uri_field, dict) and "Fn::Sub" in uri_field:
        patched_uri = str(uri_field["Fn::Sub"])
    else:
        pytest.fail(f"Unexpected URI structure: {uri_field}")
    assert patched_uri.endswith(":live/invocations")

    # Run 'sam validate' to ensure template is structurally valid
    # Run 'sam validate' (require SAM CLI to be present to avoid hidden skips in CI)
    sam_path = shutil.which("sam")
    if sam_path is None:
        pytest.fail("SAM CLI not found on PATH; install SAM CLI to run integration tests.")

    subprocess.run(
        [
            sam_path,
            "validate",
            "--template",
            str(template_path),
        ],
        check=True,
    )

    perm = tpl["Resources"]["APIHandlerInvokePermission"]["Properties"]
    assert perm["Qualifier"] == "live"
