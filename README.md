# Vinnytsia Telegram Monitor

Real-time monitor for local Vinnytsia alerts. It listens to Telegram channels you are already subscribed to, keeps messages about Vinnytsia city and the nearby places listed in `config/locations.yaml`, and posts those messages to your channel.

Messages about the rest of Vinnytsia oblast and nationwide alerts are not posted. A heading toward the city or a nearby place is posted. Precise coordinates and launch or basing details are not.

The program uses your own Telegram account through Telethon. It does not use a bot token to read channels, and it does not use a database. The authenticated session is a single secret string.

## What gets published

All of these have to be true:

1. The text names Vinnytsia or one of the configured nearby places, as a whole word or phrase. Grammatical cases and the Ukrainian, Russian, and English spellings in the location file count. "Вінницька область" and "Вінницький район" do not.
2. The text matches at least one enabled rule in `config/rules.yaml`. The shipped "Configured locality" rule matches a place name on its own, so an alert does not also need a special keyword.
3. The text does not contain drill wording such as "тест" or "навчання", and it does not match `config/safety.yaml`.

A keyword match cannot override the place filter. If a message is only possibly relevant, it is not posted.

A matching post is copied with its photos and videos. Files from one album stay in one album, and the caption is the post text plus the channel signature from `config.yaml`. A media caption is limited to 1,024 characters. A link preview, sticker, or voice note is not copied as a file. If Telegram refuses the file, the text is posted on its own. A post with no text is still skipped.

| Message | Result |
| --- | --- |
| Вінниця також перебувайте в безпечному місці | Published |
| Курсом на Писарівку/Вінницькі Хутори | Published |
| Повітряна тривога по всій Україні | Not published |
| Жмеринка, Калинівка, Хмільник | Not published |
| Вінницька область | Not published |

You can check a sentence without connecting to Telegram:

```bash
python -m vinnytsia_monitor.check "Вінниця також перебувайте в безпечному місці"
```

## Layout

```text
config/                 channels, places, rules, safety patterns, rejection labels
src/vinnytsia_monitor/  worker, session handling, and the filter pipeline
tests/                  filter and configuration tests
```

Filtering is deterministic. `NewMessage` delivers live updates. Startup does not read channel history and does not call `iter_messages`, `get_messages`, or `catch_up`. A restart does not backfill posts that arrived while the process was down. Telegram can still deliver updates that arrived during a short disconnect.

Duplicate suppression for the current process is kept in memory only.

## Local setup

Python 3.12 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
```

Create an API application at <https://my.telegram.org> and put `API_ID` and `API_HASH` in `.env`. This is a user API application, not a bot token. The same account must already be subscribed to the source channel and must be allowed to post in the destination channel.

## Create the session

The worker reads a saved Telethon session. It does not log in on every start, and the Railway process never prompts.

From the project directory, in a terminal:

```bash
python -m vinnytsia_monitor.auth
```

Press Enter. A QR image opens. On the phone where this account is already logged in, open Settings, Devices, Link Desktop Device, and scan the image. The login code often never appears in the Telegram chat. Type `phone` instead only if you want to try a code. The command writes one line to `secrets/telegram.session`. That file is a credential. It is gitignored. Do not print it, commit it, or paste it into a log.

Check the filter, then start the worker:

```bash
python -m vinnytsia_monitor.check "у Вінниці відбій тривоги"
python -m vinnytsia_monitor
```

The log should show the account, the source channel, and the destination. It should not show the session or the API hash.

## Railway

The container is a background worker. It does not listen on an HTTP port.

Set these variables in the Railway service:

| Variable | Value |
| --- | --- |
| `API_ID` | The numeric id from my.telegram.org |
| `API_HASH` | The hash from my.telegram.org |
| `TELEGRAM_SESSION_STRING` | The single line from `secrets/telegram.session` |
| `TELEGRAM_SESSION_PATH` | `/data/telegram.session` |
| `INTERACTIVE_AUTH` | `false` |
| `CONFIG_DIR` | `/app/config` |
| `LOG_FORMAT` | `json` |
| `LOG_MESSAGE_TEXT` | `false` |

On startup the worker writes `TELEGRAM_SESSION_STRING` to `TELEGRAM_SESSION_PATH` when that file is missing. If the file is already there, the file wins. An optional volume mounted at `/data` keeps the file across deploys. Treat the Railway variable as a secret.

`LOG_MESSAGE_TEXT` stays false so message bodies, including ones that are not published, are not written to the logs. Decisions are still logged: channel, message id, label, and the reason.

Leave `INTERACTIVE_AUTH` false on Railway. There is no terminal to answer a login prompt. If Telegram revokes the session, the process exits and the log says to create a new one. Generate it locally again and replace `TELEGRAM_SESSION_STRING`.

Short FloodWait delays are slept through. A wait longer than `flood_wait_max_seconds` (300 by default) skips that one publish so the listener keeps running. Connection loss reconnects with backoff. SIGINT and SIGTERM disconnect cleanly.

## Change places, rules, or channels

Add a source by appending a public `https://t.me/<username>` link under `telegram.source_channels` in `config/config.yaml`. Join that channel from the same account before restarting. Do not list the destination as a source.

Add a missed grammatical case or spelling under that place in `config/locations.yaml`. Do not add the rest of the oblast. A new place also needs `location:<id>` on the "Configured locality" rule, or its own rule.

`mode: ANY` matches if one keyword or pattern hits. `mode: ALL` requires every keyword and every pattern. A keyword that is one of a place's forms matches all forms of that place, so "Вінниця" also matches "у Вінниці". Other keywords match a whole word only. A per-rule exclusion suppresses that rule. Global exclusions in `rules.yaml` suppress the message even when another rule matches, which is why drill wording is global.

`config/safety.yaml` cannot be empty. A heading such as "курсом на Писарівку" is a local alert and is posted. Patterns there still classify coordinates and launch or basing details as `SENSITIVE_OPERATIONAL_DETAILS`, and the worker does not post those. `config/context.yaml` only explains rejections such as `OTHER_REGION` and `UKRAINE_GENERAL`. Those phrases never make a message local.

## Tests

```bash
pytest
```

The tests cover the examples above, case endings, word boundaries, rule modes, and configuration errors. They do not connect to Telegram.
