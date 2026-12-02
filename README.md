# openapi-breakcheck

Catch breaking API changes before they ship. Compare two OpenAPI 3.x specs
and get a plain list of everything that can break an existing client.

## What it detects

- Removed paths and operations
- Operations that newly require authentication (an open endpoint that
  gains a security requirement, including one inherited from spec-level
  security; removing auth or leaving it unchanged passes)
- Removed required parameters
- Newly added required parameters
- Parameters that changed from optional to required
- Parameter type changes
- Removed enum values
- Path-item parameters (defined once on a path, shared by all its operations)
- Request bodies that became required
- Request bodies that were removed entirely
- Removed request-body content types
- Request-body properties that became required
- Removed required request-body properties
- Request-body schema type changes
- Request-body property type changes and narrowed enums
- Request-body schema changes in every shared content type (an endpoint
  that accepts both JSON and XML is checked in both, not just the first)
- Removed responses and response content types
- Removed response headers
- Response header schema changes (a header's type changing, or enum
  values being removed; clients parse documented headers)
- Response schema type changes
- Removed required response properties
- Response property type changes and narrowed enums
- Root-level enum narrowing in request bodies and responses (when the
  schema itself is an enum, not just one of its properties)
- Nested object property changes in request bodies and responses
  (type changes, narrowed enums, and required-property changes at any depth)
- Array item type changes and narrowed enums in parameters, request bodies,
  and responses (including nested arrays and arrays of objects)

Added endpoints and new optional parameters are not breaking, so they pass.

## Install

```bash
pip install openapi-breakcheck
```

## Use

```bash
openapi-breakcheck old-spec.yaml new-spec.yaml
```

Exit code 0 means no breaking changes. Exit code 1 means at least one was
found. The output lists each change with its kind and location:

```
[removed-operation] DELETE /users: operation was removed
[param-became-required] GET /users param 'filter' in query: optional parameter became required
[removed-response] GET /users response '404': response was removed
```

Use `--fail-on` in CI to fail only on specific kinds:

```bash
openapi-breakcheck old.yaml new.yaml --fail-on removed-path,removed-operation
```

Use `--output json` for a machine-readable result: one JSON document with
the list of changes and a summary. Exit codes are the same as text mode.

```bash
openapi-breakcheck old.yaml new.yaml --output json
```

```json
{
  "changes": [
    {
      "kind": "removed-operation",
      "location": "DELETE /users",
      "detail": "operation was removed"
    }
  ],
  "summary": {
    "total": 1
  }
}
```

With `--fail-on`, the summary also reports how many changes matched:

```json
"summary": {
  "total": 1,
  "failing": 1
}
```

## CI example

```yaml
- run: openapi-breakcheck specs/v1.yaml specs/v2.yaml
```

## License

MIT
