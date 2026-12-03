# AGENTS.md: gyvar-python-sdk

Official Python SDK for the Gyvar payments API (`/v1`). Import name `gyvar`. Python 3.9+. One runtime
dependency: `cryptography`. Read this before changing anything. CLAUDE.md imports this file.

## Commands

```sh
python -m venv .venv
.venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest                 # 76 tests, no network
.venv/bin/python -m mypy src/gyvar --strict
.venv/bin/python -m build                  # sdist and wheel into dist/
```

Run all three checks before you say a change is done. CI runs the tests on Python 3.9 through 3.13.

## Layout

- `src/gyvar/_signing.py`: Ed25519 request signing. The canonical string is six lines, pinned by the server.
- `src/gyvar/_client.py`: `Gyvar` client, resource classes, `GyvarError`, response parsing.
- `src/gyvar/_webhooks.py`: webhook signature verification.
- `src/gyvar/py.typed`: type marker. Keep it in the wheel.
- `tests/test_signing.py`: the published signing vector. Do not edit its constants.
- `tests/test_routes.py`: one parametrised row per public method.
- `tests/test_errors.py`: every error code in the API contract, plus non-JSON bodies.
- `tests/conftest.py`: `FakeTransport`. Tests never touch the network or a real key.

## Rules that are not negotiable

1. **Never change the signing vector to make a test pass.** The vector is pinned by
   `gyvar-api/internal/modules/apikey/signing_vector_test.go`. If it fails, the server or the SDK
   has drifted, and every integration built on the published vector breaks. Stop and report it.
2. **Do not wrap money-moving routes.** Transfers, payout create, cancel and re-route, buy orders,
   Lightning pay, beneficiary create and delete, and account lookup stay out of this SDK. Payment
   links are console-only in v1 and stay out too.
3. **Every new public method needs a row in `tests/test_routes.py`**, asserting method, escaped
   path, query, body, idempotency header and unwrapped result.
4. **Single objects come back wrapped in `{ "data": ... }`.** Use `_one_dict` or `_one_list`. Those
   wrappers exist so the type checker sees real return types. Don't return `Any` from a public method.
5. **Branch on `err.code`, never on `str(err)`.** Every failure must surface as `GyvarError`. A
   non-JSON body must never leak a `json` or `UnicodeDecodeError`.
6. **Never add a default for a required field.** Virtual account `currency` is required and is
   never defaulted.
7. **Keep Python 3.9 compatible.** Use `Optional[X]`, not `X | None`, in runtime code. Start new
   modules with `from __future__ import annotations`.
8. **Do not edit version numbers, the changelog or the release manifest by hand.** Release tooling owns them.

## Commits and PRs

- PR titles are Conventional Commits: `feat:`, `fix:`, `perf:`, `refactor:`, `docs:`, `test:`,
  `build:`, `ci:`, `chore:`, `revert:`. Breaking changes use `feat!:` or a `BREAKING CHANGE:` footer.
  The release tooling reads them.
- PRs are squash-merged to `main`. Work on short-lived branches. There is no `dev` branch.
- Never add AI or tool attribution to commits, PR titles or PR bodies. No co-author trailers, no
  "generated with" lines.
- Never commit private keys, `.pem` or `.key` files, `whsec_` secrets, or live key ids.

## Versioning

SemVer. Version `0.x`: breaking changes bump the minor version. The release manifest is `0.0.0`
because nothing is released yet. Releases are cut by release-please from `main`. See CONTRIBUTING.md.

## Before you finish

- Tests, mypy and build pass in `.venv`.
- New behaviour has a test. A changed error path has an error test.
- Public names and the README resource table match the code.
