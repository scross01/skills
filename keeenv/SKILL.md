---
name: keeenv
description: Load credentials from an existing KeePass database into a command's environment. Use to set up .keeenv mappings, replace plaintext dotenv secrets, or manage KeePass entries through keeenv.
---

# Keeenv

Use the existing project config and unlock method. If needed, install
`keeenv` with `uv tool install 'keeenv==0.7.1'` (Python 3.11 or later).

## Run a command with credentials

```bash
keeenv --config ./config/.keeenv list
keeenv --config ./config/.keeenv run my-command --arg1
```

Omit `--config` to use `.keeenv` in the current directory. `list` prints
variable names without opening the database. `run` resolves mappings
strictly, injects them into the child environment, and forwards the child's
exit status. Put keeenv options before `run`. Everything after `run` belongs
to the child, whose arguments have already been expanded by the calling shell.
Prefer a child that reads credentials directly from its environment.

For a user who needs variables in an interactive shell, capture
`keeenv --strict eval` and evaluate the shell exports only after it succeeds.
The output contains credential values. Keep it out of tool output and logs.

## Configure mappings

A `.keeenv` file stores paths and references. Keep secret values in KeePass.

```ini
[keepass]
database = secrets.kdbx
keyfile = mykey.key

[env]
SERVICE_TOKEN = ${"Services/Example/Account".Password}
SERVICE_API_KEY = ${"Services/Example/Account"."API Key"}
```

`keyfile` is optional. Relative paths in the file resolve from its directory.
Match the exact group and entry names, preserve environment variable case,
and quote custom attributes with spaces. Use
`keeenv init --kdbx PATH --keyfile PATH` when the task calls for generating
a config. Pass only the paths that apply to the user's database.

Use `keeenv add SERVICE_TOKEN -t "Services/Example/Account"` for an authorized
credential change. Supply the value through the interactive prompt or pipe
it from an approved secret source. `add` updates both the database and the
config, and `--force` can overwrite both.

For unattended runs, use the configured keyfile-only database or inject
`KEEENV_PASSWORD` from the runner's secret store for that process. Keep
credential values out of arguments, shell traces, chat, and config files.
Use `init --no-password --keyfile PATH` only when creating a database
intended for keyfile-only authentication.

See the [release documentation](https://github.com/scross01/keeenv/tree/0.7.1)
for initialization and entry options.
