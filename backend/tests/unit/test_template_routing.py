"""Template regression tests for HTTP API routing ($default catch-all) and security basics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_PATH = REPO_ROOT / "template.yaml"


class _CfnLoader(yaml.SafeLoader):
    """YAML loader that tolerates CloudFormation intrinsic tags like !Ref and !Sub."""


def _cfn_tag_constructor(loader: yaml.SafeLoader, tag_suffix: str, node: yaml.Node) -> Any:
    if isinstance(node, yaml.ScalarNode):
        return {tag_suffix: loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return {tag_suffix: loader.construct_sequence(node)}
    return {tag_suffix: loader.construct_mapping(node)}


_CfnLoader.add_multi_constructor("!", _cfn_tag_constructor)


def test_http_api_default_route_omits_path_and_method() -> None:
    """SAM emits isDefaultRoute=true only when Path and Method are omitted on HttpApi events."""
    template = yaml.load(TEMPLATE_PATH.read_text(encoding="utf-8"), Loader=_CfnLoader)
    events = template["Resources"]["ApiFunction"]["Properties"]["Events"]
    assert "HealthGet" in events
    assert events["HealthGet"]["Properties"]["Path"] == "/health"
    assert events["HealthGet"]["Properties"]["Method"] == "GET"

    assert "ScenariosGet" in events
    assert events["ScenariosGet"]["Properties"]["Path"] == "/scenarios"
    assert events["ScenariosGet"]["Properties"]["Method"] == "GET"

    assert "DefaultRoute" in events
    default_props = events["DefaultRoute"]["Properties"]
    assert "Path" not in default_props, "Path: /$default drops the catch-all route in API Gateway"
    assert "Method" not in default_props, "Method: ANY must be omitted for SAM $default route"


def test_http_api_cors_uses_plain_list_not_fn_if() -> None:
    """Fn::If inside HttpApi AllowOrigins causes SAM to drop CorsConfiguration fields."""
    template = yaml.load(TEMPLATE_PATH.read_text(encoding="utf-8"), Loader=_CfnLoader)
    cors = template["Resources"]["HoarfrostHttpApi"]["Properties"]["CorsConfiguration"]
    assert isinstance(cors["AllowOrigins"], list), "AllowOrigins must be a plain YAML list"
    assert cors["AllowOrigins"], "AllowOrigins must not be empty"
