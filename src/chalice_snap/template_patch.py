from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class PatchResult:
    """Result of templating patch."""

    template: dict[str, Any]
    snapstart_functions: list[str] = field(default_factory=list)
    autopublish_aliases: list[str] = field(default_factory=list)
    permissions_qualified: list[str] = field(default_factory=list)
    api_uri_updates: int = 0


def load_template(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_template(template: dict[str, Any], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(template, f, sort_keys=False)


def patch_template(template: dict[str, Any], alias: str = "live") -> PatchResult:
    """
    Apply SnapStart + alias patches to a Chalice-generated SAM/CFN template.
    - Ensure SnapStart ApplyOn: PublishedVersions
    - Ensure AutoPublishAlias for Serverless functions (if not already set)
    - Ensure Lambda Permission uses alias qualifier (best-effort)
    - Ensure API Gateway integration URIs point to :alias
    """
    data = copy.deepcopy(template)
    resources: dict[str, Any] = data.setdefault("Resources", {})
    result = PatchResult(template=data)

    # 1) Functions: SnapStart + AutoPublishAlias
    for logical_id, res in resources.items():
        if res.get("Type") in ("AWS::Serverless::Function", "AWS::Lambda::Function"):
            props: dict[str, Any] = res.setdefault("Properties", {})
            if "SnapStart" not in props:
                props["SnapStart"] = {"ApplyOn": "PublishedVersions"}
            result.snapstart_functions.append(logical_id)
            if res.get("Type") == "AWS::Serverless::Function":
                if not props.get("AutoPublishAlias"):
                    props["AutoPublishAlias"] = alias
                    result.autopublish_aliases.append(logical_id)

    # 2) Permissions: best-effort alias qualifier
    for logical_id, res in resources.items():
        if res.get("Type") == "AWS::Lambda::Permission":
            props: dict[str, Any] = res.setdefault("Properties", {})
            if "Qualifier" not in props:
                props["Qualifier"] = alias
                result.permissions_qualified.append(logical_id)

    # 3) API Gateway integration URIs → :alias
    def _patch_uri(value: Any) -> Any:
        if isinstance(value, str) and value.endswith("/invocations"):
            if f":{alias}/invocations" in value:
                return value
            base = value.rsplit("/invocations", 1)[0]
            if base.endswith(f":{alias}"):
                return value
            result.api_uri_updates += 1
            return f"{base}:{alias}/invocations"
        return value

    def _walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [_walk(item) for item in node]
        return _patch_uri(node)

    for res in resources.values():
        if res.get("Type") in ("AWS::Serverless::Api", "AWS::ApiGateway::RestApi"):
            props: Dict[str, Any] = res.get("Properties", {})
            if "DefinitionBody" in props:
                props["DefinitionBody"] = _walk(props["DefinitionBody"])

    return result
