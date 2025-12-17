import copy
from typing import Any

from chalice_snap.template_patch import patch_template


def _sample_template() -> dict[str, Any]:
    return {
        "Resources": {
            "APIHandler": {
                "Type": "AWS::Serverless::Function",
                "Properties": {
                    "Handler": "app.app",
                    "Runtime": "python3.12",
                },
            },
            "RestAPI": {
                "Type": "AWS::Serverless::Api",
                "Properties": {
                    "DefinitionBody": {
                        "paths": {
                            "/": {
                                "get": {
                                    "x-amazon-apigateway-integration": {
                                        "uri": "arn:aws:apigateway:us-east-1:lambda:path/2015-03-31/functions/${APIHandler.Arn}/invocations"
                                    }
                                }
                            }
                        }
                    }
                },
            },
            "InvokePermission": {"Type": "AWS::Lambda::Permission", "Properties": {}},
        }
    }


def test_patch_sets_snapstart_alias_and_api_uri():
    tpl: dict[str, Any] = _sample_template()
    result = patch_template(tpl, alias="live")
    fn_props = result.template["Resources"]["APIHandler"]["Properties"]
    assert fn_props["SnapStart"] == {"ApplyOn": "PublishedVersions"}
    assert fn_props["AutoPublishAlias"] == "live"

    uri = (
        result.template["Resources"]["RestAPI"]["Properties"]["DefinitionBody"]["paths"]["/"]["get"][
            "x-amazon-apigateway-integration"
        ]["uri"]
    )
    assert uri.endswith(":live/invocations")

    perm_props = result.template["Resources"]["InvokePermission"]["Properties"]
    assert perm_props["Qualifier"] == "live"
    assert result.api_uri_updates == 1


def test_patch_is_idempotent():
    original: dict[str, Any] = _sample_template()
    once = patch_template(original, alias="blue")
    twice = patch_template(copy.deepcopy(once.template), alias="blue")

    uri = (
        twice.template["Resources"]["RestAPI"]["Properties"]["DefinitionBody"]["paths"]["/"]["get"][
            "x-amazon-apigateway-integration"
        ]["uri"]
    )
    assert uri.endswith(":blue/invocations")
    assert ":blue:blue" not in uri
    # Qualifier should stay the same and not double-apply
    perm_props = twice.template["Resources"]["InvokePermission"]["Properties"]
    assert perm_props["Qualifier"] == "blue"
