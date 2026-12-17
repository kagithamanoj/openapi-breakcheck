# Changelog

All notable changes to openapi-breakcheck are documented here.

## [0.2.0] - 2026-12-17

### Added

- Breaking response change detection: removed responses, media types, headers, schema type changes, and enum narrowing
- Request-body property type changes, enum narrowing, properties that became required, and removed content types or whole bodies
- Newly added required parameters and path-item-level parameter diffing
- Recursive diffing of nested object properties and array item schemas, plus root-level enum narrowing
- Detection of operations that newly require authentication
- Response header schema change detection (type changes and enum narrowing)
- Request-body schema diffing for every shared media type, not just the first
- `--output json` machine-readable mode with a changes list and summary

## [0.1.0] - 2026-09-30

Initial release: package code, tests, and CI.
