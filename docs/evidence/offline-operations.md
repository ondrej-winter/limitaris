# Fixture-backed operation evidence

These checks run with Python ports and synthetic records, independently of
the operator's UTM VM. The CLI and MCP use the same registration factories
in the test process. Production registration stays empty. This evidence
does not satisfy native acceptance, select an Apple identity scheme or
publish release limits.

## T07: Mail search

- Core spy tests exercise literal sender, subject and body matching,
  inclusive/exclusive receipt bounds, denied and mixed scopes, missing
  bodies, staleness during recheck, malformed provenance, ambiguous
  references, bounded work, partial permission, and deadline failure.
- CLI subprocess and MCP SDK subprocess return the identical four-field
  match for a synthetic body-only phrase. The fixture trace proves the
  denied mailbox was not called, and no content or excerpt is returned.
  The same test compares scope and timestamp validation failures.
- Fixture defaults: at most 128 examined records and 32 matches, with a
  two-second async deadline, 256-character filter and 4,096-character
  metadata field bounds. Independent fixture limits exercise smaller caps.
  Newest observed matches come first; ties use ascending reference IDs.
  This is not a measurement of native work or cancellation.

Reproduce with:

```sh
uv run --locked --extra mcp pytest tests/core/test_mail_search.py \
  tests/transport/test_mail_operations.py
```
