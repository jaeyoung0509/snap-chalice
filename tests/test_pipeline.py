import json
from pathlib import Path

import yaml

from chalice_snap import pipeline


def _write_config(project_dir: Path, app_name: str = "demo"):
    cfg_dir = project_dir / ".chalice"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "config.json").write_text(json.dumps({"app_name": app_name}), encoding="utf-8")


def _sample_template_yaml():
    return """AWSTemplateFormatVersion: '2010-09-09'
Resources:
  APIHandler:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.app
      Runtime: python3.12
  RestAPI:
    Type: AWS::Serverless::Api
    Properties:
      DefinitionBody:
        paths:
          /:
            get:
              x-amazon-apigateway-integration:
                uri: arn:aws:apigateway:us-east-1:lambda:path/2015-03-31/functions/${APIHandler.Arn}/invocations
  InvokePermission:
    Type: AWS::Lambda::Permission
    Properties: {}
"""


def test_pipeline_deploy_patches_and_calls_commands(tmp_path, monkeypatch):
    project_dir = tmp_path / "proj"
    project_dir.mkdir()
    _write_config(project_dir, app_name="myapp")

    created_templates = {}

    def fake_chalice_package(project_dir: Path, stage: str, output_dir: Path, template_format: str = "yaml"):
        output_dir.mkdir(parents=True, exist_ok=True)
        tpl_path = output_dir / f"sam.{template_format}"
        tpl_path.write_text(_sample_template_yaml(), encoding="utf-8")
        created_templates["path"] = tpl_path

    sam_calls = []

    def fake_sam_deploy(template_path: Path, stack_name: str, extra_args):
        sam_calls.append((template_path, stack_name, list(extra_args)))

    monkeypatch.setattr(pipeline, "chalice_package", fake_chalice_package)
    monkeypatch.setattr(pipeline, "sam_deploy", fake_sam_deploy)

    output_dir = tmp_path / "out"
    result = pipeline.deploy(
        project_dir=project_dir,
        stage="dev",
        alias="live",
        output_dir=output_dir,
        run_sam_deploy=True,
        extra_sam_args=["--region", "us-east-1"],
        keep_artifacts=True,
    )

    assert result.stack_name == "myapp-dev-snap"
    assert sam_calls, "sam deploy should be invoked"
    tpl = yaml.safe_load(created_templates["path"].read_text())
    fn_props = tpl["Resources"]["APIHandler"]["Properties"]
    assert fn_props["AutoPublishAlias"] == "live"
    assert fn_props["SnapStart"] == {"ApplyOn": "PublishedVersions"}

    uri = tpl["Resources"]["RestAPI"]["Properties"]["DefinitionBody"]["paths"]["/"]["get"][
        "x-amazon-apigateway-integration"
    ]["uri"]
    assert uri.endswith(":live/invocations")

    perm = tpl["Resources"]["InvokePermission"]["Properties"]
    assert perm["Qualifier"] == "live"
