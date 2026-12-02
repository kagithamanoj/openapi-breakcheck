"""Tests for openapi-breakcheck diff detection."""

from breakcheck import diff_specs
from breakcheck.cli import main


def make_op(params=None, request_body=None, responses=None, security=None):
    op = {}
    if params is not None:
        op["parameters"] = params
    if request_body is not None:
        op["requestBody"] = request_body
    if responses is not None:
        op["responses"] = responses
    if security is not None:
        op["security"] = security
    return op


def response(status="200", schema=None, media="application/json", headers=None):
    content = {}
    if schema is not None:
        content = {media: {"schema": schema}}
    resp = {status: {"description": "ok", "content": content}}
    if headers is not None:
        resp[status]["headers"] = headers
    return resp


def param(name, where="query", required=False, ptype="string", enum=None):
    schema = {"type": ptype}
    if enum is not None:
        schema["enum"] = enum
    return {"name": name, "in": where, "required": required, "schema": schema}


def test_no_changes():
    old = {"paths": {"/users": {"get": make_op([param("limit")])}}}
    new = {"paths": {"/users": {"get": make_op([param("limit")])}}}
    assert diff_specs(old, new) == []


def test_removed_path():
    old = {"paths": {"/users": {"get": {}}, "/gone": {"get": {}}}}
    new = {"paths": {"/users": {"get": {}}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-path"]
    assert changes[0].location == "/gone"


def test_removed_operation():
    old = {"paths": {"/users": {"get": {}, "delete": {}}}}
    new = {"paths": {"/users": {"get": {}}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-operation"]


def test_added_path_is_not_breaking():
    old = {"paths": {"/users": {"get": {}}}}
    new = {"paths": {"/users": {"get": {}}, "/new": {"get": {}}}}
    assert diff_specs(old, new) == []


def test_removed_required_param():
    old = {"paths": {"/u": {"get": make_op([param("id", required=True)])}}}
    new = {"paths": {"/u": {"get": make_op([])}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-required-param"]


def test_removed_optional_param_is_fine():
    old = {"paths": {"/u": {"get": make_op([param("verbose")])}}}
    new = {"paths": {"/u": {"get": make_op([])}}}
    assert diff_specs(old, new) == []


def test_param_became_required():
    old = {"paths": {"/u": {"get": make_op([param("filter")])}}}
    new = {"paths": {"/u": {"get": make_op([param("filter", required=True)])}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-became-required"]


def test_added_required_param_is_breaking():
    old = {"paths": {"/u": {"get": make_op([param("limit")])}}}
    new = {
        "paths": {
            "/u": {"get": make_op([param("limit"), param("tenant", required=True)])}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-required-param"]
    assert "'tenant'" in changes[0].location
    assert "in query" in changes[0].location


def test_added_optional_param_is_fine():
    old = {"paths": {"/u": {"get": make_op([param("limit")])}}}
    new = {
        "paths": {
            "/u": {"get": make_op([param("limit"), param("verbose")])}
        }
    }
    assert diff_specs(old, new) == []


def test_added_required_param_in_other_location():
    old = {"paths": {"/u": {"get": make_op([param("id")])}}}
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    [param("id"), param("id", where="header", required=True)]
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-required-param"]
    assert "in header" in changes[0].location


def test_param_type_changed():
    old = {"paths": {"/u": {"get": make_op([param("id", ptype="string")])}}}
    new = {"paths": {"/u": {"get": make_op([param("id", ptype="integer")])}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-type-changed"]


def test_enum_values_removed():
    old = {"paths": {"/u": {"get": make_op([param("sort", enum=["a", "b"])])}}}
    new = {"paths": {"/u": {"get": make_op([param("sort", enum=["a"])])}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["enum-values-removed"]
    assert "b" in changes[0].detail


def test_unchanged_path_item_param_is_fine():
    old = {"paths": {"/u": {"parameters": [param("limit")], "get": make_op([])}}}
    new = {"paths": {"/u": {"parameters": [param("limit")], "get": make_op([])}}}
    assert diff_specs(old, new) == []


def test_removed_required_path_item_param():
    old = {
        "paths": {
            "/u": {
                "parameters": [param("tenant", required=True)],
                "get": make_op([]),
            }
        }
    }
    new = {"paths": {"/u": {"parameters": [], "get": make_op([])}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-required-param"]
    assert "'tenant'" in changes[0].location


def test_removed_optional_path_item_param_is_fine():
    old = {"paths": {"/u": {"parameters": [param("verbose")], "get": make_op([])}}}
    new = {"paths": {"/u": {"parameters": [], "get": make_op([])}}}
    assert diff_specs(old, new) == []


def test_path_item_param_became_required():
    old = {"paths": {"/u": {"parameters": [param("filter")], "get": make_op([])}}}
    new = {
        "paths": {
            "/u": {
                "parameters": [param("filter", required=True)],
                "get": make_op([]),
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-became-required"]


def test_path_item_param_type_changed():
    old = {
        "paths": {
            "/u": {"parameters": [param("id", ptype="string")], "get": make_op([])}
        }
    }
    new = {
        "paths": {
            "/u": {"parameters": [param("id", ptype="integer")], "get": make_op([])}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-type-changed"]


def test_path_item_enum_values_removed():
    old = {
        "paths": {
            "/u": {
                "parameters": [param("sort", enum=["a", "b"])],
                "get": make_op([]),
            }
        }
    }
    new = {
        "paths": {
            "/u": {"parameters": [param("sort", enum=["a"])], "get": make_op([])}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["enum-values-removed"]
    assert "b" in changes[0].detail


def test_added_required_path_item_param():
    old = {"paths": {"/u": {"parameters": [param("limit")], "get": make_op([])}}}
    new = {
        "paths": {
            "/u": {
                "parameters": [param("limit"), param("tenant", required=True)],
                "get": make_op([]),
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-required-param"]
    assert "'tenant'" in changes[0].location


def test_path_item_param_applies_to_all_operations():
    old = {
        "paths": {
            "/u": {
                "parameters": [param("tenant", required=True)],
                "get": make_op([]),
                "post": make_op([]),
            }
        }
    }
    new = {
        "paths": {
            "/u": {"parameters": [], "get": make_op([]), "post": make_op([])}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == [
        "removed-required-param",
        "removed-required-param",
    ]
    assert {c.location.split(" ")[0] for c in changes} == {"GET", "POST"}


def test_operation_param_overrides_path_item_param():
    old = {
        "paths": {
            "/u": {
                "parameters": [param("filter", required=True)],
                "get": make_op([param("filter")]),
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "parameters": [param("filter", required=True)],
                "get": make_op([]),
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-became-required"]


def test_param_moved_from_path_item_to_operation_is_fine():
    old = {"paths": {"/u": {"parameters": [param("limit")], "get": make_op([])}}}
    new = {"paths": {"/u": {"parameters": [], "get": make_op([param("limit")])}}}
    assert diff_specs(old, new) == []


def test_request_body_became_required():
    body = lambda required: {
        "required": required,
        "content": {"application/json": {"schema": {"type": "object"}}},
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body(False))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(True))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-became-required"]


def test_removed_request_body():
    body = {
        "required": True,
        "content": {"application/json": {"schema": {"type": "object"}}},
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    new = {"paths": {"/u": {"post": make_op()}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-request-body"]
    assert changes[0].location == "POST /u"


def test_removed_request_body_is_one_finding_not_one_per_media_type():
    body = {
        "content": {
            "application/json": {"schema": {"type": "object"}},
            "application/xml": {"schema": {"type": "object"}},
        },
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    new = {"paths": {"/u": {"post": make_op()}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-request-body"]


def test_removed_request_body_without_content():
    body = {"required": True}
    old = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    new = {"paths": {"/u": {"post": make_op()}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-request-body"]


def test_added_request_body_is_fine():
    body = {
        "content": {"application/json": {"schema": {"type": "object"}}},
    }
    old = {"paths": {"/u": {"post": make_op()}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    assert diff_specs(old, new) == []


def test_required_body_prop_removed():
    schema = lambda required: {
        "type": "object",
        "required": required,
        "properties": {"name": {"type": "string"}},
    }
    body = lambda required: {
        "content": {"application/json": {"schema": schema(required)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body(["name"]))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body([]))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["required-body-props-removed"]


def test_request_body_prop_became_required():
    schema = lambda required: {
        "type": "object",
        "required": required,
        "properties": {"email": {"type": "string"}},
    }
    body = lambda required: {
        "content": {"application/json": {"schema": schema(required)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body([]))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(["email"]))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-became-required"]
    assert "email" in changes[0].detail


def test_new_required_body_prop_is_breaking():
    old_schema = {
        "type": "object",
        "required": [],
        "properties": {"name": {"type": "string"}},
    }
    new_schema = {
        "type": "object",
        "required": ["email"],
        "properties": {
            "name": {"type": "string"},
            "email": {"type": "string"},
        },
    }
    body = lambda schema: {"content": {"application/json": {"schema": schema}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(old_schema))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(new_schema))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-became-required"]
    assert "email" in changes[0].detail


def test_new_optional_body_prop_is_fine():
    old_schema = {
        "type": "object",
        "required": [],
        "properties": {"name": {"type": "string"}},
    }
    new_schema = {
        "type": "object",
        "required": [],
        "properties": {
            "name": {"type": "string"},
            "nick": {"type": "string"},
        },
    }
    body = lambda schema: {"content": {"application/json": {"schema": schema}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(old_schema))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(new_schema))}}}
    assert diff_specs(old, new) == []


def test_request_body_type_changed():
    schema = lambda stype: {
        "type": stype,
        "properties": {"name": {"type": "string"}},
    }
    body = lambda stype: {
        "content": {"application/json": {"schema": schema(stype)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body("object"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("array"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-type-changed"]
    assert "object" in changes[0].detail and "array" in changes[0].detail


def test_request_body_prop_type_changed():
    schema = lambda ptype: {
        "type": "object",
        "properties": {"count": {"type": ptype}},
    }
    body = lambda ptype: {
        "content": {"application/json": {"schema": schema(ptype)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "'count'" in changes[0].location


def test_request_body_enum_values_removed():
    schema = lambda values: {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": values}},
    }
    body = lambda values: {
        "content": {"application/json": {"schema": schema(values)}}
    }
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=body(["active", "archived"]))}
        }
    }
    new = {"paths": {"/u": {"post": make_op(request_body=body(["active"]))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-enum-values-removed"]
    assert "archived" in changes[0].detail


def test_request_body_enum_widened_is_fine():
    schema = lambda values: {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": values}},
    }
    body = lambda values: {
        "content": {"application/json": {"schema": schema(values)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body(["active"]))}}}
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=body(["active", "archived"]))}
        }
    }
    assert diff_specs(old, new) == []


def test_root_request_body_enum_values_removed():
    schema = lambda values: {"type": "string", "enum": values}
    body = lambda values: {
        "content": {"application/json": {"schema": schema(values)}}
    }
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=body(["active", "archived"]))}
        }
    }
    new = {"paths": {"/u": {"post": make_op(request_body=body(["active"]))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-enum-values-removed"]
    assert "archived" in changes[0].detail
    assert changes[0].location == "POST /u"


def test_root_request_body_enum_widened_is_fine():
    schema = lambda values: {"type": "string", "enum": values}
    body = lambda values: {
        "content": {"application/json": {"schema": schema(values)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body(["active"]))}}}
    new = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=body(["active", "archived"])
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_removed_request_body_media_type():
    body = lambda media: {
        "content": {
            m: {"schema": {"type": "object"}}
            for m in media
        }
    }
    old = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=body(
                        ["application/json", "application/xml"]
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=body(["application/json"]))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-request-body-media-type"]
    assert "application/xml" in changes[0].detail


def test_added_request_body_media_type_is_fine():
    body = lambda media: {
        "content": {m: {"schema": {"type": "object"}} for m in media}
    }
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=body(["application/json"]))}
        }
    }
    new = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=body(
                        ["application/json", "application/xml"]
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_removed_request_body_media_type_and_schema_change():
    old = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body={
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "count": {"type": "integer"}
                                    },
                                }
                            },
                            "application/xml": {
                                "schema": {"type": "object"}
                            },
                        }
                    }
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body={
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "count": {"type": "string"}
                                    },
                                }
                            },
                        }
                    }
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == [
        "removed-request-body-media-type",
        "request-body-prop-type-changed",
    ]


def test_request_body_schema_change_in_second_media_type():
    # The schema of every shared media type is diffed, not just the
    # first: only the XML schema changes here, the JSON schema is
    # identical, and the change must still be reported.
    def body(count_type):
        return {
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {"count": {"type": "integer"}},
                    }
                },
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "properties": {"count": {"type": count_type}},
                    }
                },
            }
        }

    old = {"paths": {"/u": {"post": make_op(request_body=body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "application/xml" in changes[0].location
    assert "'count'" in changes[0].location


def test_request_body_schema_change_in_first_of_two_media_types():
    def body(count_type):
        return {
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {"count": {"type": count_type}},
                    }
                },
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "properties": {"count": {"type": "integer"}},
                    }
                },
            }
        }

    old = {"paths": {"/u": {"post": make_op(request_body=body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "application/json" in changes[0].location


def test_request_body_schema_change_in_both_media_types():
    def body(count_type):
        return {
            "content": {
                m: {
                    "schema": {
                        "type": "object",
                        "properties": {"count": {"type": count_type}},
                    }
                }
                for m in ["application/json", "application/xml"]
            }
        }

    old = {"paths": {"/u": {"post": make_op(request_body=body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == [
        "request-body-prop-type-changed",
        "request-body-prop-type-changed",
    ]
    assert {c.location for c in changes} == {
        "POST /u request body content 'application/json' body property 'count'",
        "POST /u request body content 'application/xml' body property 'count'",
    }


def test_request_body_schema_change_keeps_plain_location_with_one_media_type():
    schema = lambda ptype: {
        "type": "object",
        "properties": {"count": {"type": ptype}},
    }
    body = lambda ptype: {
        "content": {"application/json": {"schema": schema(ptype)}}
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert changes[0].location == "POST /u body property 'count'"


def test_unchanged_second_media_type_is_fine():
    body = {
        "content": {
            "application/json": {
                "schema": {
                    "type": "object",
                    "properties": {"count": {"type": "integer"}},
                }
            },
            "application/xml": {
                "schema": {
                    "type": "object",
                    "properties": {"count": {"type": "integer"}},
                }
            },
        }
    }
    old = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body)}}}
    assert diff_specs(old, new) == []


def test_removed_optional_body_prop_is_fine():
    schema = lambda props: {"type": "object", "properties": props}
    body = lambda props: {
        "content": {"application/json": {"schema": schema(props)}}
    }
    old = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=body(
                        {
                            "name": {"type": "string"},
                            "nick": {"type": "string"},
                        }
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=body({"name": {"type": "string"}}))}
        }
    }
    assert diff_specs(old, new) == []


def test_identical_responses_no_changes():
    schema = {
        "type": "object",
        "required": ["id"],
        "properties": {"id": {"type": "integer"}},
    }
    old = {"paths": {"/u": {"get": make_op(responses=response(schema=schema))}}}
    new = {"paths": {"/u": {"get": make_op(responses=response(schema=schema))}}}
    assert diff_specs(old, new) == []


def test_removed_response():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={**response("200"), **response("404")}
                )
            }
        }
    }
    new = {"paths": {"/u": {"get": make_op(responses=response("200"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-response"]
    assert "'404'" in changes[0].location


def test_added_response_is_fine():
    old = {"paths": {"/u": {"get": make_op(responses=response("200"))}}}
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={**response("200"), **response("201")}
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_response_type_changed():
    old = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema={"type": "object"}))}
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema={"type": "array"}))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-type-changed"]
    assert "object" in changes[0].detail and "array" in changes[0].detail


def test_required_response_prop_removed():
    schema = lambda required: {
        "type": "object",
        "required": required,
        "properties": {"name": {"type": "string"}},
    }
    old = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema(["name"])))}
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema([])))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["required-response-props-removed"]
    assert "name" in changes[0].detail


def test_removed_optional_response_prop_is_fine():
    schema = lambda required: {
        "type": "object",
        "required": required,
        "properties": {
            "name": {"type": "string"},
            "nick": {"type": "string"},
        },
    }
    old = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema(["name"])))}
        }
    }
    new_schema = {
        "type": "object",
        "required": ["name"],
        "properties": {"name": {"type": "string"}},
    }
    new = {
        "paths": {"/u": {"get": make_op(responses=response(schema=new_schema))}}
    }
    assert diff_specs(old, new) == []


def test_response_prop_type_changed():
    schema = lambda ptype: {
        "type": "object",
        "properties": {"count": {"type": ptype}},
    }
    old = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema("integer")))}
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema("string")))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-prop-type-changed"]
    assert "'count'" in changes[0].location


def test_response_enum_values_removed():
    schema = lambda values: {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": values}},
    }
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=schema(["active", "archived"]))
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema(["active"])))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-enum-values-removed"]
    assert "archived" in changes[0].detail


def test_root_response_enum_values_removed():
    schema = lambda values: {"type": "string", "enum": values}
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=schema(["active", "archived"]))
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema(["active"])))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-enum-values-removed"]
    assert "archived" in changes[0].detail
    assert "response '200'" in changes[0].location


def test_root_response_enum_widened_is_fine():
    schema = lambda values: {"type": "string", "enum": values}
    old = {
        "paths": {
            "/u": {"get": make_op(responses=response(schema=schema(["active"])))}
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=schema(["active", "archived"]))
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_removed_response_media_type():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {"schema": {"type": "object"}},
                                "text/plain": {"schema": {"type": "string"}},
                            },
                        }
                    }
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {"schema": {"type": "object"}},
                            },
                        }
                    }
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-response-media-type"]
    assert "text/plain" in changes[0].detail


def test_removed_response_header():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Total-Count": {"schema": {"type": "integer"}},
                            "X-Rate-Limit": {"schema": {"type": "integer"}},
                        }
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Rate-Limit": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-response-header"]
    assert "X-Total-Count" in changes[0].location
    assert "X-Total-Count" in changes[0].detail
    assert "response '200'" in changes[0].location


def test_removed_response_header_multiple():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Total-Count": {"schema": {"type": "integer"}},
                            "X-Page": {"schema": {"type": "integer"}},
                        }
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(responses=response(headers={}))
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == [
        "removed-response-header",
        "removed-response-header",
    ]
    assert {c.location.split("header ")[1] for c in changes} == {
        "'X-Total-Count'",
        "'X-Page'",
    }


def test_added_response_header_is_fine():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Rate-Limit": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Rate-Limit": {"schema": {"type": "integer"}},
                            "X-Total-Count": {"schema": {"type": "integer"}},
                        }
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_response_header_case_change_is_fine():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"x-total-count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_removed_response_header_only_on_that_status():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={
                        **response(
                            "200",
                            headers={
                                "X-Total-Count": {"schema": {"type": "integer"}}
                            },
                        ),
                        **response(
                            "404",
                            headers={
                                "X-Error-Code": {"schema": {"type": "string"}}
                            },
                        ),
                    }
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={
                        **response("200"),
                        **response(
                            "404",
                            headers={
                                "X-Error-Code": {"schema": {"type": "string"}}
                            },
                        ),
                    }
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-response-header"]
    assert "response '200'" in changes[0].location


def test_removed_response_does_not_double_report_headers():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses={
                        **response(
                            "200",
                            headers={
                                "X-Total-Count": {"schema": {"type": "integer"}}
                            },
                        ),
                        **response("404"),
                    }
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(responses=response("404"))
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["removed-response"]


def test_response_header_type_changed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "string"}}}
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-header-type-changed"]
    assert "X-Total-Count" in changes[0].location
    assert "response '200'" in changes[0].location
    assert "integer" in changes[0].detail and "string" in changes[0].detail


def test_response_header_enum_values_removed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Rate-Limit-Policy": {
                                "schema": {
                                    "type": "string",
                                    "enum": ["standard", "premium"],
                                }
                            }
                        }
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Rate-Limit-Policy": {
                                "schema": {"type": "string", "enum": ["standard"]}
                            }
                        }
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-header-enum-values-removed"]
    assert "X-Rate-Limit-Policy" in changes[0].location
    assert "premium" in changes[0].detail


def test_response_header_enum_widened_is_fine():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Rate-Limit-Policy": {
                                "schema": {"type": "string", "enum": ["standard"]}
                            }
                        }
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={
                            "X-Rate-Limit-Policy": {
                                "schema": {
                                    "type": "string",
                                    "enum": ["standard", "premium"],
                                }
                            }
                        }
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_response_header_schema_change_case_insensitive_match():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"x-total-count": {"schema": {"type": "string"}}}
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-header-type-changed"]


def test_response_header_without_schema_is_fine():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(headers={"X-Total-Count": {"description": "total"}})
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_response_header_unchanged_is_fine():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        headers={"X-Total-Count": {"schema": {"type": "integer"}}}
                    )
                )
            }
        }
    }
    assert diff_specs(old, new) == []


def test_cli_exit_codes(tmp_path):
    import json

    old = {"openapi": "3.0.0", "paths": {"/u": {"get": {}}}}
    same = {"openapi": "3.0.0", "paths": {"/u": {"get": {}}}}
    broken = {"openapi": "3.0.0", "paths": {}}
    old_p = tmp_path / "old.json"
    same_p = tmp_path / "same.json"
    broken_p = tmp_path / "broken.json"
    old_p.write_text(json.dumps(old))
    same_p.write_text(json.dumps(same))
    broken_p.write_text(json.dumps(broken))
    assert main([str(old_p), str(same_p)]) == 0
    assert main([str(old_p), str(broken_p)]) == 1


def test_breaking_change_to_dict():
    from breakcheck import BreakingChange

    change = BreakingChange("removed-path", "/gone", "entire path was removed")
    assert change.to_dict() == {
        "kind": "removed-path",
        "location": "/gone",
        "detail": "entire path was removed",
    }


def _write_specs(tmp_path, old, new):
    import json

    old_p = tmp_path / "old.json"
    new_p = tmp_path / "new.json"
    old_p.write_text(json.dumps(old))
    new_p.write_text(json.dumps(new))
    return str(old_p), str(new_p)


def test_cli_json_output_with_changes(tmp_path, capsys):
    import json

    old_p, new_p = _write_specs(
        tmp_path,
        {"paths": {"/u": {"get": {}, "delete": {}}}},
        {"paths": {"/u": {"get": {}}}},
    )
    assert main([old_p, new_p, "--output", "json"]) == 1
    doc = json.loads(capsys.readouterr().out)
    assert doc["changes"] == [
        {
            "kind": "removed-operation",
            "location": "DELETE /u",
            "detail": "operation was removed",
        }
    ]
    assert doc["summary"] == {"total": 1}
    assert "failing" not in doc["summary"]


def test_cli_json_output_no_changes(tmp_path, capsys):
    import json

    old_p, new_p = _write_specs(
        tmp_path,
        {"paths": {"/u": {"get": {}}}},
        {"paths": {"/u": {"get": {}}}},
    )
    assert main([old_p, new_p, "--output", "json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc == {"changes": [], "summary": {"total": 0}}


def test_cli_json_output_with_fail_on(tmp_path, capsys):
    import json

    old_p, new_p = _write_specs(
        tmp_path,
        {"paths": {"/u": {"get": {}, "delete": {}}}},
        {"paths": {"/u": {"get": {}}}},
    )
    assert main([old_p, new_p, "--output", "json", "--fail-on", "removed-operation"]) == 1
    doc = json.loads(capsys.readouterr().out)
    assert doc["summary"] == {"total": 1, "failing": 1}
    assert main([old_p, new_p, "--output", "json", "--fail-on", "removed-path"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["summary"] == {"total": 1, "failing": 0}


def test_cli_json_output_invalid_choice(tmp_path):
    import pytest

    old_p, new_p = _write_specs(
        tmp_path,
        {"paths": {"/u": {"get": {}}}},
        {"paths": {"/u": {"get": {}}}},
    )
    with pytest.raises(SystemExit):
        main([old_p, new_p, "--output", "yaml"])


def nested_body_schema(zip_type="integer", state_values=("CA", "NY"), required=("zip",)):
    return {
        "type": "object",
        "properties": {
            "address": {
                "type": "object",
                "required": list(required),
                "properties": {
                    "zip": {"type": zip_type},
                    "state": {"type": "string", "enum": list(state_values)},
                    "city": {"type": "string"},
                },
            }
        },
    }


def nested_body(zip_type="integer", state_values=("CA", "NY"), required=("zip",)):
    return {
        "content": {
            "application/json": {
                "schema": nested_body_schema(zip_type, state_values, required)
            }
        }
    }


def test_nested_request_body_prop_type_changed():
    old = {"paths": {"/u": {"post": make_op(request_body=nested_body("integer"))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=nested_body("string"))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "'address'" in changes[0].location
    assert "'zip'" in changes[0].location
    assert "integer" in changes[0].detail and "string" in changes[0].detail


def test_nested_request_body_enum_values_removed():
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(state_values=("CA", "NY")))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(state_values=("CA",)))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-enum-values-removed"]
    assert "'address'" in changes[0].location
    assert "'state'" in changes[0].location
    assert "NY" in changes[0].detail


def test_nested_required_body_prop_removed():
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(required=("zip",)))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(required=()))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["required-body-props-removed"]
    assert "'address'" in changes[0].location
    assert "zip" in changes[0].detail


def test_nested_request_body_prop_became_required():
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(required=()))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=nested_body(required=("zip",)))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-became-required"]
    assert "'address'" in changes[0].location
    assert "zip" in changes[0].detail


def test_three_levels_deep_request_body_prop_type_changed():
    def schema(lat_type):
        return {
            "type": "object",
            "properties": {
                "address": {
                    "type": "object",
                    "properties": {
                        "geo": {
                            "type": "object",
                            "properties": {"lat": {"type": lat_type}},
                        }
                    },
                }
            },
        }

    body = lambda s: {"content": {"application/json": {"schema": s}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(schema("number")))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(schema("string")))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "'address'" in changes[0].location
    assert "'geo'" in changes[0].location
    assert "'lat'" in changes[0].location


def test_nested_object_type_change_reports_once():
    old_schema = nested_body_schema()
    new_schema = {
        "type": "object",
        "properties": {"address": {"type": "string"}},
    }
    body = lambda s: {"content": {"application/json": {"schema": s}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(old_schema))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(new_schema))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "'address'" in changes[0].location


def test_nested_optional_body_prop_removed_is_fine():
    old_schema = nested_body_schema()
    new_schema = {
        "type": "object",
        "properties": {
            "address": {
                "type": "object",
                "required": ["zip"],
                "properties": {
                    "zip": {"type": "integer"},
                    "state": {"type": "string", "enum": ["CA", "NY"]},
                },
            }
        },
    }
    body = lambda s: {"content": {"application/json": {"schema": s}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(old_schema))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(new_schema))}}}
    assert diff_specs(old, new) == []


def test_unchanged_nested_schema_is_fine():
    old = {"paths": {"/u": {"post": make_op(request_body=nested_body())}}}
    new = {"paths": {"/u": {"post": make_op(request_body=nested_body())}}}
    assert diff_specs(old, new) == []


def nested_response_schema(zip_type="integer", state_values=("CA", "NY"), required=("zip",)):
    return nested_body_schema(zip_type, state_values, required)


def test_nested_response_prop_type_changed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=nested_response_schema("integer"))
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=nested_response_schema("string"))
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-prop-type-changed"]
    assert "'address'" in changes[0].location
    assert "'zip'" in changes[0].location


def test_nested_response_enum_values_removed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        schema=nested_response_schema(state_values=("CA", "NY"))
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        schema=nested_response_schema(state_values=("CA",))
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-enum-values-removed"]
    assert "'address'" in changes[0].location
    assert "'state'" in changes[0].location
    assert "NY" in changes[0].detail


def test_nested_required_response_prop_removed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        schema=nested_response_schema(required=("zip",))
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(schema=nested_response_schema(required=()))
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["required-response-props-removed"]
    assert "'address'" in changes[0].location
    assert "zip" in changes[0].detail


def test_nested_optional_response_prop_removed_is_fine():
    old_schema = nested_response_schema()
    new_schema = {
        "type": "object",
        "properties": {
            "address": {
                "type": "object",
                "required": ["zip"],
                "properties": {
                    "zip": {"type": "integer"},
                    "state": {"type": "string", "enum": ["CA", "NY"]},
                },
            }
        },
    }
    old = {
        "paths": {"/u": {"get": make_op(responses=response(schema=old_schema))}}
    }
    new = {
        "paths": {"/u": {"get": make_op(responses=response(schema=new_schema))}}
    }
    assert diff_specs(old, new) == []


def array_body(items):
    return {
        "content": {
            "application/json": {"schema": {"type": "array", "items": items}}
        }
    }


def test_request_body_array_item_type_changed():
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body({"type": "string"}))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body({"type": "integer"}))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "items" in changes[0].location
    assert "string" in changes[0].detail and "integer" in changes[0].detail


def test_response_array_item_type_changed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        schema={"type": "array", "items": {"type": "string"}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    responses=response(
                        schema={"type": "array", "items": {"type": "integer"}}
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["response-prop-type-changed"]
    assert "items" in changes[0].location
    assert "string" in changes[0].detail and "integer" in changes[0].detail


def test_request_body_array_item_enum_values_removed():
    old = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=array_body(
                        {"type": "string", "enum": ["a", "b"]}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=array_body({"type": "string", "enum": ["a"]})
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-enum-values-removed"]
    assert "items" in changes[0].location
    assert "b" in changes[0].detail


def test_unchanged_array_items_is_fine():
    old = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body({"type": "string"}))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body({"type": "string"}))}
        }
    }
    assert diff_specs(old, new) == []


def test_array_of_objects_nested_prop_type_changed():
    def items(count_type):
        return {
            "type": "object",
            "properties": {"count": {"type": count_type}},
        }

    old = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body(items("integer")))}
        }
    }
    new = {
        "paths": {
            "/u": {"post": make_op(request_body=array_body(items("string")))}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "items" in changes[0].location
    assert "'count'" in changes[0].location


def test_array_prop_item_type_changed():
    def schema(item_type):
        return {
            "type": "object",
            "properties": {
                "tags": {"type": "array", "items": {"type": item_type}}
            },
        }

    body = lambda s: {"content": {"application/json": {"schema": s}}}
    old = {"paths": {"/u": {"post": make_op(request_body=body(schema("string")))}}}
    new = {"paths": {"/u": {"post": make_op(request_body=body(schema("integer")))}}}
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert "'tags'" in changes[0].location
    assert "items" in changes[0].location


def test_nested_array_item_type_changed():
    old = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=array_body(
                        {"type": "array", "items": {"type": "string"}}
                    )
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "post": make_op(
                    request_body=array_body(
                        {"type": "array", "items": {"type": "integer"}}
                    )
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["request-body-prop-type-changed"]
    assert changes[0].location.count("items") == 2
    assert "string" in changes[0].detail and "integer" in changes[0].detail


def array_param(name, items, where="query", required=False):
    return {
        "name": name,
        "in": where,
        "required": required,
        "schema": {"type": "array", "items": items},
    }


def test_param_array_item_type_changed():
    old = {
        "paths": {
            "/u": {"get": make_op([array_param("ids", {"type": "string"})])}
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op([array_param("ids", {"type": "integer"})])}
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["param-type-changed"]
    assert "'ids'" in changes[0].location
    assert "items" in changes[0].location
    assert "string" in changes[0].detail and "integer" in changes[0].detail


def test_param_array_item_enum_values_removed():
    old = {
        "paths": {
            "/u": {
                "get": make_op(
                    [array_param("sort", {"type": "string", "enum": ["a", "b"]})]
                )
            }
        }
    }
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    [array_param("sort", {"type": "string", "enum": ["a"]})]
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["enum-values-removed"]
    assert "items" in changes[0].location
    assert "b" in changes[0].detail


def test_unchanged_param_array_items_is_fine():
    old = {
        "paths": {
            "/u": {"get": make_op([array_param("ids", {"type": "string"})])}
        }
    }
    new = {
        "paths": {
            "/u": {"get": make_op([array_param("ids", {"type": "string"})])}
        }
    }
    assert diff_specs(old, new) == []


def test_operation_newly_requiring_auth_is_flagged():
    old = {"paths": {"/u": {"get": make_op()}}}
    new = {
        "paths": {"/u": {"get": make_op(security=[{"ApiKeyAuth": []}])}}
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-security-requirement"]
    assert changes[0].location == "GET /u"
    assert "ApiKeyAuth" in changes[0].detail


def test_operation_auth_unchanged_is_fine():
    sec = [{"ApiKeyAuth": []}]
    old = {"paths": {"/u": {"get": make_op(security=sec)}}}
    new = {"paths": {"/u": {"get": make_op(security=sec)}}}
    assert diff_specs(old, new) == []


def test_operation_auth_removed_is_not_breaking():
    old = {
        "paths": {"/u": {"get": make_op(security=[{"ApiKeyAuth": []}])}}
    }
    new = {"paths": {"/u": {"get": make_op()}}}
    assert diff_specs(old, new) == []


def test_global_security_newly_added_flags_open_operations():
    old = {"paths": {"/u": {"get": make_op()}}}
    new = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op()}},
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-security-requirement"]
    assert changes[0].location == "GET /u"


def test_global_security_unchanged_is_fine():
    old = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op()}},
    }
    new = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op()}},
    }
    assert diff_specs(old, new) == []


def test_operation_opting_out_of_global_security_stays_open():
    old = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op(security=[])}},
    }
    new = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op(security=[])}},
    }
    assert diff_specs(old, new) == []


def test_operation_dropping_its_opt_out_is_flagged():
    old = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op(security=[])}},
    }
    new = {
        "security": [{"ApiKeyAuth": []}],
        "paths": {"/u": {"get": make_op()}},
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-security-requirement"]
    assert changes[0].location == "GET /u"


def test_empty_security_requirement_means_auth_optional():
    old = {"paths": {"/u": {"get": make_op()}}}
    new = {"paths": {"/u": {"get": make_op(security=[{}])}}}
    assert diff_specs(old, new) == []


def test_optional_alternative_keeps_operation_open():
    old = {"paths": {"/u": {"get": make_op()}}}
    new = {
        "paths": {
            "/u": {"get": make_op(security=[{}, {"ApiKeyAuth": []}])}
        }
    }
    assert diff_specs(old, new) == []


def test_new_security_names_all_schemes_in_detail():
    old = {"paths": {"/u": {"get": make_op()}}}
    new = {
        "paths": {
            "/u": {
                "get": make_op(
                    security=[{"ApiKeyAuth": [], "OAuth2": ["read"]}]
                )
            }
        }
    }
    changes = diff_specs(old, new)
    assert [c.kind for c in changes] == ["added-security-requirement"]
    assert "ApiKeyAuth" in changes[0].detail
    assert "OAuth2" in changes[0].detail


def test_cli_reports_added_security_requirement(tmp_path, capsys):
    old = {"openapi": "3.0.0", "paths": {"/u": {"get": {}}}}
    new = {
        "openapi": "3.0.0",
        "paths": {"/u": {"get": {"security": [{"ApiKeyAuth": []}]}}},
    }
    old_p, new_p = _write_specs(tmp_path, old, new)
    assert main([str(old_p), str(new_p)]) == 1
    assert "[added-security-requirement] GET /u" in capsys.readouterr().out
