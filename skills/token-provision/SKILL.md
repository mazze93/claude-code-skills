---
name: token-provision
description: >-
  Verify, provision, rotate and retire API tokens and other credentials kept in
  Proton Pass, without ever printing a secret. Use whenever a token, API key,
  access token, PAT, service token, secret, or credential comes up at all —
  including "rotate the token", "the token expired", "provision the secret",
  "set the CI secret", "update the key", "is this token still valid", "where is
  the token for X", or "retire the old key". Also use when a deploy, CI job or
  API call fails with an authentication error: "Invalid access token", "Invalid
  API Token", Cloudflare codes 9109 / 1000 / 10000, HTTP 401 or 403, "Bad
  credentials", "token expired", or "authentication required". It locates the
  vault item, measures whether the stored token is live, compares it with what
  CI holds, re-provisions through stdin, proves the fix by re-running the failed
  job, moves dead items to a retirement vault, and checks for a second deploy
  path that skips the test gate.
---

# token-provision

A credential failure looks like "rotate the token", and rotating is usually the
wrong first move. In the session that produced this skill, a production deploy
had failed for two days on `Invalid access token`. The vault already held a
valid token with a year left. The CI secret had been overwritten from a
*second* vault item whose token was later revoked. The fix was to provision
the right item, not to mint a new token. One verify call showed that.

The workflow is: find the item, measure the stored token, compare it with what
CI holds, provision, prove it, retire the dead one, check the deploy paths.

## The rule

**A secret value never reaches output, argv, an environment variable, or a file.**
Printing a token and asking the user to "not look" is not hygiene. The script
reads the value into memory, sends it only to the provider's verify endpoint
over HTTPS or to `gh secret set` on stdin, and scrubs every line it prints of
every value it read. That's why it exists: hand-rolled one-liners leak through
`curl -H` argv, `echo`, `set -x`, and error messages that quote the request.

If you must improvise, use `pass-cli run` (it injects `pass://vault/item/field`
references into a child's environment and masks them on stdout/stderr), feed
headers to curl with `curl -K -` on stdin, and print only status fields.

## Private bindings, public skill

This skill ships in a public store, so it names no vaults, items, repos or
secrets. Real names go in a private bindings file that lives outside every repo:

```json
// ~/.config/token-provision/bindings.json   (chmod 600; override: TOKEN_PROVISION_BINDINGS)
{
  "svc-deploy": {
    "vault": "<vault>", "item": "<item title>", "field": "password",
    "account_field": "username", "provider": "cloudflare",
    "repo": "<owner/repo>", "secret": "<CI_SECRET_NAME>"
  }
}
```

Every command takes `--binding NAME` or explicit `--vault/--item/--field`
flags (explicit flags override the binding). After provisioning something new,
add its binding. That's how the next session finds it in one step.

## Workflow

`T=<skill-dir>/scripts/token_provision.py`

### 1. Find where the token lives

```sh
python3 $T find <service> <repo-name> [--vault <vault>]   # titles + modify dates only
python3 $T inspect --vault <vault> --item "<title>"          # field names, values as lengths
```

Also read the project's README/CLAUDE.md for the item it names, then check that
the item exists. Several items with similar titles is normal, and it's how the
wrong one gets provisioned.

### 2. Measure the stored token

```sh
python3 $T verify --binding <name>
python3 $T verify --vault V --item I --field F --account-field A --provider cloudflare
```

Providers: `cloudflare` (account-scoped tokens need the account, so give
`--account-field` or `--account`; it falls back to the user endpoint) and
`github` (`/rate_limit`, which reports expiry and classic scopes), and `anthropic`
(`GET /v1/models` with the key in `x-api-key`). The anthropic provider takes only
standard `sk-ant-api…` keys. It refuses an admin key, or any other kind, before sending a
request, so that key can't be provisioned into CI or retired as "dead". A 429, a 5xx or a
network failure is reported as inconclusive, never as dead. For any other provider,
verify with the same shape in-process; never paste the token into a command line.

### 3. Compare with what CI holds

```sh
python3 $T secrets --repo <owner/repo> --checkout <local clone>
```

CI secrets are write-only; you cannot read them back. Their **last-set time**
is the evidence: line it up with the vault items' modify times. A secret set
minutes after a different item was saved was filled from that item. Then decide:

| Stored token | CI failing with auth error | Action |
|---|---|---|
| live | yes | CI holds a different value → **provision** from this item (no rotation) |
| dead | yes | **mint** a new token at the provider (dashboard or API, least privilege, expiry set), save it to the vault, then provision |
| live | no | nothing to do; say so |

Minting is the only step this skill can't do for you. Name the exact
permissions the old token had (the item, the README, or `verify` output) so the
new one matches.

### 4. Provision

```sh
python3 $T provision --binding <name> [--account-secret <ACCOUNT_SECRET_NAME>]
```

It refuses a token that doesn't verify as live, sets the secret through stdin,
and fails unless the secret's last-set time actually changes. Provision the
account ID alongside the token from the **same item**, so the pair can't drift.

### 5. Prove it

Re-run the job that failed. Don't push a new commit to find out.

```sh
gh run rerun <run-id> --repo <owner/repo> --failed
gh run watch <run-id> --repo <owner/repo> --exit-status
```

Report the steps that passed, especially post-deploy smoke checks. Those were
skipped for as long as the token was dead.

### 6. Retire the dead token

```sh
python3 $T retire --vault <vault> --item "<dead item>" --field F --provider P [--to Deprecated]
```

It refuses to move a token that still verifies as live (`--force` overrides it), and
confirms the item left the source vault and arrived in the target. Moving, not
deleting: the item stays recoverable, and its history explains the incident.

### 7. Check the deploy paths

```sh
python3 $T deploy-paths --repo <owner/repo> [--ref <sha>]
```

A dead CI token doesn't always mean nothing deployed. A provider's own git
integration (Cloudflare Workers Builds, Vercel, Netlify) can be deploying every
merge in parallel *without the test gate*, which hides the outage and skips the
tests at once. If two apps deploy one ref, compare the integration's deploy
time with the test job's finish time and tell the user. Switching an
integration off is their call, usually in the provider dashboard.

### 8. Fix the notes

Correct any README, CLAUDE.md or memory note that names the wrong item or
claims a deploy path that isn't the real one. Add the binding. Say plainly which
earlier claim, in the conversation or in a note, was stale.

## Gotchas

- **"Rotate" is a hypothesis, not a diagnosis.** Verify the stored token first;
  most CI auth failures are a stale secret, not a dead credential.
- **Cloudflare error codes:** `9109` = invalid access token at the API layer
  (wrangler's usual report); `1000` = invalid API token on verify; `10000` =
  authentication error, often a valid token lacking permission for that route.
- **Account-scoped Cloudflare tokens** fail `/user/tokens/verify` but pass
  `/accounts/{id}/tokens/verify`. A "dead" verdict from the user endpoint alone
  is not proof.
- **Agent (PAT) sessions require `PROTON_PASS_AGENT_REASON`** for item reads and
  writes. The script sets a default reason when it's unset; set your own to be specific.
- **`pass-cli item view --field` prints the raw value to stdout.** Only ever
  run it with stdout captured by a program, never into a terminal.
  `--show-secrets` is refused in agent sessions; don't try to get around that.
- **Tool output can carry identifiers you didn't ask for.** For example,
  `wrangler deployments list` prints an account email. Don't repeat them.
- **A green verify is not a green deploy.** Prove it with the job that failed.
- **Never delete the dead item in the same pass.** Retire it to a vault; deletion
  is irreversible and needs explicit confirmation.

## Anti-patterns

- Printing a token "just to compare the first characters". Compare outcomes
  (verify status, secret timestamps), never values.
- Minting a new token because the error said "invalid" before checking the one
  you have.
- Setting a CI secret with `--body "$TOKEN"`, which puts the token in argv and
  in shell history.
- Writing real vault names or item titles into a skill, issue, PR body or
  public doc. They go in the private bindings file.
