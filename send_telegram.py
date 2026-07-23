#!/usr/bin/env python3
"""
Optional helper: send the generated EPUB to a Telegram chat.

Security: the bot token is NEVER hard-coded. Read it from the environment
variable TELEGRAM_BOT_TOKEN (or a .env file). Never commit your real token.

Setup:
    1. Create a bot with @BotFather → get a token.
    2. Start a chat with your bot and send /start.
    3. Export your token and chat id:
         export TELEGRAM_BOT_TOKEN="123456:ABC..."
         export TELEGRAM_CHAT_ID="186911388"
    4. Run:
         python send_telegram.py output/book/book.epub

Usage:
    python send_telegram.py <epub_path> [--chat-id ID] [--caption "text"]
"""
import argparse
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

API_BASE = "https://api.telegram.org/bot{token}/{method}"


def _post_form(token, method, fields=None, files=None):
    """Minimal multipart/form-data POST (no third-party deps)."""
    import uuid as _u
    boundary = "----pdf2epub" + _u.uuid4().hex
    body = b""
    for name, val in (fields or {}).items():
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        body += f"{val}\r\n".encode()
    for name, (fname, data) in (files or {}).items():
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{name}"; filename="{fname}"\r\n'.encode()
        body += b"Content-Type: application/octet-stream\r\n\r\n"
        body += data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = Request(API_BASE.format(token=token, method=method),
                  data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urlopen(req, timeout=60) as resp:
        import json
        return json.loads(resp.read().decode())


def send_epub(epub_path, chat_id, caption=""):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print("Error: TELEGRAM_BOT_TOKEN not found in environment.")
        return False

    print(f"Uploading {epub_path} to Telegram...")

    epub_path = Path(epub_path)
    if not epub_path.is_file():
        print(f"❌ File not found: {epub_path}", file=sys.stderr)
        return False

    with open(epub_path, "rb") as f:
        file_data = f.read()

    files = {"document": (epub_path.name, file_data)}
    res = _post_form(token, "sendDocument", fields={"chat_id": chat_id, "caption": caption}, files=files)
    if res.get("ok"):
        doc = res["result"].get("document", {})
        print(f"✅ Sent {doc.get('file_name')} ({round(doc.get('file_size', 0)/1024, 1)} KB) to chat {chat_id}")
        return True
    else:
        print(f"❌ Telegram error: {res.get('description')}", file=sys.stderr)
        return False


def main():
    ap = argparse.ArgumentParser(description="Send an EPUB to Telegram")
    ap.add_argument("epub", help="Path to the .epub file")
    ap.add_argument("--chat-id", default=os.environ.get("TELEGRAM_CHAT_ID"),
                    help="Telegram chat id (or set TELEGRAM_CHAT_ID env var)")
    ap.add_argument("--caption", default="📚 Converted with pdf2epub pipeline", help="Document caption")
    args = ap.parse_args()
    if not args.chat_id:
        print("❌ --chat-id not given and TELEGRAM_CHAT_ID not set.", file=sys.stderr)
        sys.exit(2)

    if not send_epub(args.epub, args.chat_id, args.caption):
        sys.exit(1)


if __name__ == "__main__":
    main()
