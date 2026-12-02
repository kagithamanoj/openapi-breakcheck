"""Core diff logic: compare two OpenAPI 3.x specs and report breaking changes.

A breaking change is anything that can break an existing API client:
removed paths or operations, removed or newly-required parameters,
narrowed enums, changed types, removed or newly-required request bodies,
removed or narrowed responses, removed response headers, response header
schema changes, or an operation that newly requires authentication.
"""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass
class BreakingChange:
    kind: str
    location: str
    detail: str

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"[{self.kind}] {self.location}: {self.detail}"

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "location": self.location,
            "detail": self.detail,
        }


def load_spec(path: str) -> dict:
    """Load an OpenAPI spec from a JSON or YAML file."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    if path.endswith(".json"):
        return json.loads(text)
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required to read YAML specs (pip install pyyaml)"
        ) from exc
    return yaml.safe_load(text)


_METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")


def _params_by_key(container: dict) -> dict:
    params = {}
    for p in container.get("parameters") or []:
        params[(p.get("name"), p.get("in"))] = p
    return params


def _effective_params(item: dict, operation: dict) -> dict:
    """Merge path-item parameters with operation parameters.

    Parameters defined on the path item apply to every operation on that
    path; an operation parameter with the same name and location overrides
    the path-item one, per the OpenAPI spec.
    """
    params = _params_by_key(item)
    params.update(_params_by_key(operation))
    return params


def _schema_type(schema: dict) -> str:
    return (schema or {}).get("type", "any")


def _effective_security(operation: dict, global_security) -> list | None:
    """Security requirements applying to an operation.

    An operation's own `security` list overrides the spec-level one, and
    an explicit empty list means the operation is open even when the spec
    requires auth. Absent on both levels means no auth is required.
    """
    if "security" in (operation or {}):
        return operation.get("security")
    return global_security


def _requires_auth(security) -> bool:
    """True when the effective security list forces authentication.

    A non-empty list of non-empty requirements means a client must
    authenticate. An empty requirement ({}) is the spec's way to make auth
    optional, so a list containing one does not force it; a missing or
    empty list means the operation is open.
    """
    if not isinstance(security, list) or not security:
        return False
    return all(isinstance(req, dict) and req for req in security)


def _diff_security(
    label: str, old_security, new_security
) -> list[BreakingChange]:
    """Flag an operation that newly requires authentication.

    Clients calling the operation without credentials break once auth is
    required. Removing auth, or leaving it unchanged, is not breaking.
    """
    if _requires_auth(old_security) or not _requires_auth(new_security):
        return []
    schemes = sorted({name for req in new_security for name in (req or {})})
    detail = "operation now requires authentication"
    if schemes:
        detail += f" ({', '.join(schemes)})"
    return [
        BreakingChange("added-security-requirement", label, detail),
    ]


def diff_specs(old: dict, new: dict) -> list[BreakingChange]:
    """Return the list of breaking changes going from old spec to new spec."""
    changes: list[BreakingChange] = []
    old_paths = old.get("paths") or {}
    new_paths = new.get("paths") or {}
    old_security = old.get("security")
    new_security = new.get("security")
    for path, old_item in old_paths.items():
        new_item = new_paths.get(path)
        if new_item is None:
            changes.append(
                BreakingChange("removed-path", path, "entire path was removed")
            )
            continue
        for method in _METHODS:
            old_op = (old_item or {}).get(method)
            if old_op is None:
                continue
            new_op = (new_item or {}).get(method)
            label = f"{method.upper()} {path}"
            if new_op is None:
                changes.append(
                    BreakingChange("removed-operation", label, "operation was removed")
                )
                continue
            changes.extend(
                _diff_security(
                    label,
                    _effective_security(old_op, old_security),
                    _effective_security(new_op, new_security),
                )
            )
            changes.extend(
                _diff_parameters(
                    label,
                    _effective_params(old_item, old_op),
                    _effective_params(new_item, new_op),
                )
            )
            changes.extend(_diff_request_body(label, old_op, new_op))
            changes.extend(_diff_responses(label, old_op, new_op))
    return changes


def _diff_parameters(
    label: str, old_params: dict, new_params: dict
) -> list[BreakingChange]:
    changes: list[BreakingChange] = []
    for key, old_p in old_params.items():
        name, where = key
        loc = f"{label} param '{name}' in {where}"
        new_p = new_params.get(key)
        if new_p is None:
            if old_p.get("required"):
                changes.append(
                    BreakingChange(
                        "removed-required-param", loc, "required parameter was removed"
                    )
                )
            continue
        if new_p.get("required") and not old_p.get("required"):
            changes.append(
                BreakingChange(
                    "param-became-required",
                    loc,
                    "optional parameter became required",
                )
            )
        old_type = _schema_type(old_p.get("schema"))
        new_type = _schema_type(new_p.get("schema"))
        if old_type != new_type:
            changes.append(
                BreakingChange(
                    "param-type-changed",
                    loc,
                    f"type changed from {old_type} to {new_type}",
                )
            )
        old_enum = set((old_p.get("schema") or {}).get("enum") or [])
        new_enum = set((new_p.get("schema") or {}).get("enum") or [])
        removed_values = sorted(old_enum - new_enum)
        if old_enum and removed_values:
            changes.append(
                BreakingChange(
                    "enum-values-removed",
                    loc,
                    f"enum values removed: {', '.join(map(str, removed_values))}",
                )
            )
        changes.extend(
            _diff_param_items(loc, old_p.get("schema"), new_p.get("schema"))
        )
    for key, new_p in new_params.items():
        if key in old_params:
            continue
        if new_p.get("required"):
            name, where = key
            changes.append(
                BreakingChange(
                    "added-required-param",
                    f"{label} param '{name}' in {where}",
                    "new required parameter was added",
                )
            )
    return changes


def _diff_param_items(loc: str, old_schema: dict, new_schema: dict) -> list:
    """Flag type changes and enum narrowing inside array `items` schemas.

    A parameter declared as an array of strings becoming an array of
    integers breaks clients the same way a plain type change does, so
    items are diffed recursively, including nested arrays. When either
    side has no items schema there is nothing to compare.
    """
    changes: list[BreakingChange] = []
    old_items = (old_schema or {}).get("items") or {}
    new_items = (new_schema or {}).get("items") or {}
    if not old_items or not new_items:
        return changes
    items_loc = f"{loc} items"
    old_type = _schema_type(old_items)
    new_type = _schema_type(new_items)
    if old_type != new_type:
        changes.append(
            BreakingChange(
                "param-type-changed",
                items_loc,
                f"type changed from {old_type} to {new_type}",
            )
        )
    old_enum = set(old_items.get("enum") or [])
    new_enum = set(new_items.get("enum") or [])
    removed_values = sorted(old_enum - new_enum)
    if old_enum and removed_values:
        changes.append(
            BreakingChange(
                "enum-values-removed",
                items_loc,
                f"enum values removed: {', '.join(map(str, removed_values))}",
            )
        )
    if old_type == new_type:
        changes.extend(_diff_param_items(items_loc, old_items, new_items))
    return changes


def _required_props(schema: dict) -> set[str]:
    return set((schema or {}).get("required") or [])


# Kind names and detail wording for the schema diff, per side. The
# request-body and response checks share the same recursion, but keep their
# own kind names so existing output is unchanged.
_SCHEMA_KINDS = {
    "request-body": {
        "type_changed": "request-body-type-changed",
        "type_detail": "request body type changed from {} to {}",
        "prop_type_changed": "request-body-prop-type-changed",
        "enum_removed": "request-body-enum-values-removed",
        "required_removed": "required-body-props-removed",
        "required_removed_detail": "required body properties removed: {}",
        "became_required": "request-body-prop-became-required",
        "became_required_detail": "request body properties became required: {}",
        "prop_word": "body property",
    },
    "response": {
        "type_changed": "response-type-changed",
        "type_detail": "response type changed from {} to {}",
        "prop_type_changed": "response-prop-type-changed",
        "enum_removed": "response-enum-values-removed",
        "required_removed": "required-response-props-removed",
        "required_removed_detail": "required response properties removed: {}",
        "became_required": None,
        "became_required_detail": None,
        "prop_word": "property",
    },
}


def _check_enum_narrowing(
    changes: list, loc: str, old_schema: dict, new_schema: dict, kinds: dict
) -> None:
    """Flag enum values present in the old schema but missing in the new."""
    old_enum = set((old_schema or {}).get("enum") or [])
    new_enum = set((new_schema or {}).get("enum") or [])
    removed_values = sorted(old_enum - new_enum)
    if old_enum and removed_values:
        changes.append(
            BreakingChange(
                kinds["enum_removed"],
                loc,
                f"enum values removed: {', '.join(map(str, removed_values))}",
            )
        )


def _diff_schema(
    loc: str, old_schema: dict, new_schema: dict, kinds: dict, nested: bool = False
) -> list[BreakingChange]:
    """Diff two object schemas, recursing into nested object properties.

    At the top level this is the schema itself (a request body or a
    response); deeper levels are properties of that schema. Type changes,
    narrowed enums, and required-property changes are flagged at every
    level. Removed optional properties are fine at every level, and a
    property whose type changed is not recursed into.
    """
    changes: list[BreakingChange] = []
    old_type = _schema_type(old_schema)
    new_type = _schema_type(new_schema)
    if old_type != new_type:
        kind = kinds["prop_type_changed"] if nested else kinds["type_changed"]
        detail = (
            "type changed from {} to {}".format(old_type, new_type)
            if nested
            else kinds["type_detail"].format(old_type, new_type)
        )
        changes.append(BreakingChange(kind, loc, detail))
        if not nested:
            return changes
        # A property whose type changed is not recursed into, but its enum
        # is still checked, matching the old top-level behaviour.
        _check_enum_narrowing(changes, loc, old_schema, new_schema, kinds)
        return changes
    # Enum narrowing is checked at every level, including the root schema
    # itself: a request body or response that is itself an enum (for
    # example {"type": "string", "enum": ["a", "b"]}) breaks clients when
    # a value is dropped, just like a narrowed property enum does.
    _check_enum_narrowing(changes, loc, old_schema, new_schema, kinds)
    removed = sorted(_required_props(old_schema) - _required_props(new_schema))
    if removed:
        changes.append(
            BreakingChange(
                kinds["required_removed"],
                loc,
                kinds["required_removed_detail"].format(", ".join(removed)),
            )
        )
    if kinds["became_required"] is not None:
        newly_required = sorted(
            _required_props(new_schema) - _required_props(old_schema)
        )
        if newly_required:
            changes.append(
                BreakingChange(
                    kinds["became_required"],
                    loc,
                    kinds["became_required_detail"].format(
                        ", ".join(newly_required)
                    ),
                )
            )
    old_items = (old_schema or {}).get("items") or {}
    new_items = (new_schema or {}).get("items") or {}
    if old_items and new_items:
        changes.extend(
            _diff_schema(f"{loc} items", old_items, new_items, kinds, nested=True)
        )
    old_props = (old_schema or {}).get("properties") or {}
    new_props = (new_schema or {}).get("properties") or {}
    prop_word = kinds["prop_word"] if not nested else "property"
    for name, old_prop in old_props.items():
        new_prop = new_props.get(name)
        if new_prop is None:
            continue
        prop_loc = f"{loc} {prop_word} '{name}'"
        changes.extend(
            _diff_schema(prop_loc, old_prop, new_prop, kinds, nested=True)
        )
        # The recursive call above already reports the property's own type
        # change and enum narrowing; nothing else to check here.
    return changes


def _diff_request_body(
    label: str, old_op: dict, new_op: dict
) -> list[BreakingChange]:
    changes: list[BreakingChange] = []
    old_body = old_op.get("requestBody") or {}
    new_body = new_op.get("requestBody") or {}
    if old_body and not new_body:
        changes.append(
            BreakingChange(
                "removed-request-body",
                label,
                "request body was removed",
            )
        )
        return changes
    if not old_body.get("required") and new_body.get("required"):
        changes.append(
            BreakingChange(
                "request-body-became-required",
                label,
                "request body became required",
            )
        )
    old_content = old_body.get("content") or {}
    new_content = new_body.get("content") or {}
    for media in old_content:
        if media not in new_content:
            changes.append(
                BreakingChange(
                    "removed-request-body-media-type",
                    f"{label} request body content '{media}'",
                    f"request body content type '{media}' was removed",
                )
            )
    if old_body and new_body:
        # Diff the schema of every media type the two specs share, not
        # just the first one: an endpoint that accepts both JSON and XML
        # can break XML clients while the JSON schema stays identical.
        # With a single shared media type the location stays the plain
        # operation label, as before; with several, the media type is
        # named so findings from different schemas stay distinct.
        shared_media = [m for m in old_content if m in new_content]
        multi = len(shared_media) > 1
        for media in shared_media:
            old_schema = (old_content[media] or {}).get("schema") or {}
            new_schema = (new_content[media] or {}).get("schema") or {}
            loc = label
            if multi:
                loc = f"{label} request body content '{media}'"
            changes.extend(
                _diff_request_body_schema(loc, old_schema, new_schema)
            )
    return changes


def _diff_request_body_schema(
    loc: str, old_schema: dict, new_schema: dict
) -> list[BreakingChange]:
    return _diff_schema(loc, old_schema, new_schema, _SCHEMA_KINDS["request-body"])


def _diff_responses(
    label: str, old_op: dict, new_op: dict
) -> list[BreakingChange]:
    changes: list[BreakingChange] = []
    old_responses = old_op.get("responses") or {}
    new_responses = new_op.get("responses") or {}
    for status, old_resp in old_responses.items():
        loc = f"{label} response '{status}'"
        new_resp = new_responses.get(status)
        if new_resp is None:
            changes.append(
                BreakingChange("removed-response", loc, "response was removed")
            )
            continue
        old_content = (old_resp or {}).get("content") or {}
        new_content = (new_resp or {}).get("content") or {}
        for media, old_media in old_content.items():
            media_loc = f"{loc} content '{media}'"
            new_media = new_content.get(media)
            if new_media is None:
                changes.append(
                    BreakingChange(
                        "removed-response-media-type",
                        media_loc,
                        f"response content type '{media}' was removed",
                    )
                )
                continue
            changes.extend(
                _diff_response_schema(
                    media_loc,
                    (old_media or {}).get("schema") or {},
                    (new_media or {}).get("schema") or {},
                )
            )
        # Header names are case-insensitive, so "X-Total-Count" and
        # "x-total-count" are the same header; only a name missing in any
        # casing counts as removed, and a surviving header's schema is
        # diffed under its old name.
        old_headers = (old_resp or {}).get("headers") or {}
        new_headers_by_name = {
            str(name).lower(): header
            for name, header in ((new_resp or {}).get("headers") or {}).items()
        }
        for name in old_headers:
            new_header = new_headers_by_name.get(str(name).lower())
            if new_header is None:
                changes.append(
                    BreakingChange(
                        "removed-response-header",
                        f"{loc} header '{name}'",
                        f"response header '{name}' was removed",
                    )
                )
                continue
            changes.extend(
                _diff_response_header_schema(
                    f"{loc} header '{name}'",
                    (old_headers[name] or {}).get("schema") or {},
                    (new_header or {}).get("schema") or {},
                )
            )
    return changes


def _diff_response_header_schema(
    loc: str, old_schema: dict, new_schema: dict
) -> list[BreakingChange]:
    """Flag type changes and enum narrowing in a response header's schema.

    Clients parse documented headers, so a header that changes from an
    integer to a string (or drops an enum value) breaks them the same way
    a body schema change does. A header with no schema on either side has
    nothing to compare.
    """
    changes: list[BreakingChange] = []
    if not old_schema or not new_schema:
        return changes
    old_type = _schema_type(old_schema)
    new_type = _schema_type(new_schema)
    if old_type != new_type:
        changes.append(
            BreakingChange(
                "response-header-type-changed",
                loc,
                f"type changed from {old_type} to {new_type}",
            )
        )
    old_enum = set(old_schema.get("enum") or [])
    new_enum = set(new_schema.get("enum") or [])
    removed_values = sorted(old_enum - new_enum)
    if old_enum and removed_values:
        changes.append(
            BreakingChange(
                "response-header-enum-values-removed",
                loc,
                f"enum values removed: {', '.join(map(str, removed_values))}",
            )
        )
    return changes


def _diff_response_schema(
    loc: str, old_schema: dict, new_schema: dict
) -> list[BreakingChange]:
    return _diff_schema(loc, old_schema, new_schema, _SCHEMA_KINDS["response"])
