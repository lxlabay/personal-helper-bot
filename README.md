# Personal Helper Bot

A Telegram bot for product research. Give it a product URL or a market niche, and it searches for one significant development within the selected time window. When it finds a relevant signal, it explains what changed, why it matters, and what product teams can do with that information.

## Commands

| Command | What it does |
| --- | --- |
| `/product <url> \| <period>` | Reads the website title, main heading, and opening paragraphs to identify the product context, then searches for a relevant signal. |
| `/domain <topic> \| <period>` | Searches for a signal in the specified niche. |
| `/help` or `/start` | Shows the available commands. |

Supported periods are `week`, `2w`, `month`, `3m`, and `6m`. The default is `week`.

## Example conversation

Send this command in Telegram:

```text
/domain prioritization tools for product teams | week
```

If the bot finds no significant developments, it may reply as shown below. The bot's messages are in Russian.

```text
Ищу сигнал по домену (week)...
Нет значимых продуктовых сигналов за период
```

Translation: “Searching for a signal in this domain (week)… No significant product signals for this period.”

## Model

The bot uses **OpenAI GPT-5** (`gpt-5`) through the Responses API. In `/product` mode, a separate model call infers the product context from website text. Both modes use the `web_search` tool to look for signals. The selection criteria and response format are defined in [prompt.txt](prompt.txt).

## Run locally

```bash
python3 -m pip install -r requirements.txt
cp .env.example .env
```

Set `TELEGRAM_BOT_TOKEN` to your Telegram bot token and `OPENAI_API_KEY` to your OpenAI API key in the local `.env` file. Then run:

```bash
python3 bot.py
```
