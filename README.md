# Har Kitaab

Har Kitaab is being built to take a scanned Hindi maths book
and turn it into a book a blind student can read,
with every equation spoken in natural Hindi.

**Who it's for:** blind students who study maths in Hindi.

**Status: just started**

## Setup (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e . --group dev
copy .env.example .env
```

Put your Sarvam API key in `.env`. That file is never committed.

While working, run only the tests related to your change, for example
`pytest tests/test_package.py`. GitHub runs ruff and all the tests on every push.

Built for the Sarvam year-end hackathon.

Built with Claude Code
