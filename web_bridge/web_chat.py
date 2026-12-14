import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime

LLAMA_URL = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080")
MAX_RESULTS = 4
MAX_CHARS_PER_SNIPPET = 700


def web_search(query: str) -> list[dict]:
    q = urllib.parse.quote_plus(query)
    url = f"https://html.duckduckgo.com/html/?q={q}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        raw = resp.read().decode("utf-8", errors="replace")

    results = []
    matches = re.findall(
        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        raw,
        flags=re.S,
    )
    snippets = re.findall(
        r'<(?:a|div)[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div)>',
        raw,
        flags=re.S,
    )
    for idx, (href, title_html) in enumerate(matches[:MAX_RESULTS]):
        title = re.sub(r"<[^>]+>", "", title_html)
        title = html.unescape(re.sub(r"\s+", " ", title)).strip()
        snip = ""
        if idx < len(snippets):
            snip = re.sub(r"<[^>]+>", "", snippets[idx])
            snip = html.unescape(re.sub(r"\s+", " ", snip)).strip()
        clean_href = html.unescape(href)
        if "uddg=" in clean_href:
            parsed = urllib.parse.urlparse(clean_href)
            qs = urllib.parse.parse_qs(parsed.query)
            if "uddg" in qs:
                clean_href = qs["uddg"][0]
        results.append(
            {"title": title, "url": clean_href, "snippet": snip[:MAX_CHARS_PER_SNIPPET]}
        )
    return results


def ask_llama(messages: list[dict]) -> str:
    payload = {
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1200,
        "stream": False,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{LLAMA_URL}/v1/chat/completions",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="replace"))
    return body["choices"][0]["message"]["content"].strip()


def main():
    print("=== Portable Offline AI Bridge (On-Demand Web) ===")
    print(f"Target server: {LLAMA_URL}")
    print("Commands: /web <query> | /now | /clear | /exit")
    print("--------------------------------------------------")
    history = [
        {
            "role": "system",
            "content": (
                "You are a helpful local assistant. When web search results are provided, "
                "ground claims in them clearly, note dates/uncertainty, and do not invent facts."
            ),
        }
    ]

    while True:
        try:
            user_in = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting bridge.")
            break

        if not user_in:
            continue
        low = user_in.lower()
        if low == "/exit":
            break
        if low == "/clear":
            history = history[:1]
            print("[Context cleared]")
            continue
        if low == "/now":
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            history.append({"role": "system", "content": f"Local system time: {now_str}"})
            print(f"[Injected local time: {now_str}]")
            continue

        if low.startswith(("/web ", "/search ")):
            query = user_in.split(" ", 1)[1].strip()
            if not query:
                print("[Usage: /web <your search query>]")
                continue
            print(f"[Searching web for: {query}]")
            try:
                res = web_search(query)
            except Exception as exc:
                print(f"[Web search error: {exc}]")
                continue
            if not res:
                print("[No results returned]")
                continue
            context_lines = [f"Web search results for query: {query}"]
            for i, item in enumerate(res, 1):
                print(f"  [{i}] {item['title']} -> {item['url']}")
                context_lines.append(
                    f"[{i}] {item['title']} ({item['url']}): {item['snippet']}"
                )
            prompt_with_ctx = (
                "\n".join(context_lines)
                + "\n\nAnswer the user's query using these results where relevant."
            )
            history.append({"role": "user", "content": prompt_with_ctx})
            try:
                reply = ask_llama(history)
            except Exception as exc:
                print(f"[Model error: {exc}]")
                history.pop()
                continue
            history.append({"role": "assistant", "content": reply})
            print(f"\nAI> {reply}")
        else:
            history.append({"role": "user", "content": user_in})
            try:
                reply = ask_llama(history)
            except Exception as exc:
                print(f"[Model error: {exc}]")
                history.pop()
                continue
            history.append({"role": "assistant", "content": reply})
            print(f"\nAI> {reply}")


if __name__ == "__main__":
    main()