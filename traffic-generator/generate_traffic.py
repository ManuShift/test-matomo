#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║           Matomo / TYPO3  Traffic-Generator                      ║
║                                                                  ║
║  Generiert realistische gemischte Zugriffe:                      ║
║   • Menschliche Besucher  (Browser-UAs, Sitzungen, Referrer)     ║
║   • Klassische Crawler    (Googlebot, Bingbot, …)                ║
║   • KI-Bots               (ChatGPT-User, Perplexity, Claude, …)  ║
║                                                                  ║
║  Alle Requests werden per Matomo Tracking API gesendet und       ║
║  lokal in ./logs/ als CSV protokolliert.                         ║
║                                                                  ║
║  Verwendung:                                                     ║
║    python generate_traffic.py [OPTIONEN]                         ║
║                                                                  ║
║  Optionen:                                                       ║
║    --requests   INT    Gesamtzahl Requests       (default: 200)  ║
║    --bot-ratio  FLOAT  Anteil Bot-Traffic 0-1    (default: 0.4)  ║
║    --delay-min  FLOAT  Min. Pause in Sek.        (default: 0.3)  ║
║    --delay-max  FLOAT  Max. Pause in Sek.        (default: 2.0)  ║
║    --site-id    INT    Matomo Site-ID             (default: 1)   ║
║    --dry-run           Nur ausgeben, nicht senden                ║
╚══════════════════════════════════════════════════════════════════╝
"""

import argparse
import csv
import os
import random
import string
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from faker import Faker
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

# ──────────────────────────────────────────────────────────────────
# Konfiguration aus Umgebungsvariablen (überschreibbar per CLI)
# ──────────────────────────────────────────────────────────────────

MATOMO_URL     = os.getenv("MATOMO_URL",       "http://matomo/matomo.php")
MATOMO_SITE_ID = os.getenv("MATOMO_SITE_ID",   "1")
MATOMO_TOKEN   = os.getenv("MATOMO_TOKEN_AUTH", "")
TYPO3_BASE     = os.getenv("TYPO3_URL",        "http://typo3")
TOTAL_REQUESTS = int(os.getenv("TOTAL_REQUESTS", "200"))
BOT_RATIO      = float(os.getenv("BOT_RATIO",    "0.4"))
DELAY_MIN      = float(os.getenv("DELAY_MIN",    "0.3"))
DELAY_MAX      = float(os.getenv("DELAY_MAX",    "2.0"))

LOG_DIR = Path("/app/logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)

console = Console()
fake = Faker(["de_DE", "en_US", "en_GB"])

# ──────────────────────────────────────────────────────────────────
# User-Agent-Bibliothek
# ──────────────────────────────────────────────────────────────────

HUMAN_USER_AGENTS = [
    # Chrome Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    # Firefox
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    # Safari macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    # Edge
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    # Mobile Chrome Android
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.6261.90 Mobile Safari/537.36",
    # Mobile Safari iPhone
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
]

# Klassische Crawler – BotTracker erkennt sie per Keyword
CLASSIC_BOT_USER_AGENTS = [
    {
        "ua":      "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
        "keyword": "Googlebot",
        "name":    "Googlebot",
    },
    {
        "ua":      "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
        "keyword": "bingbot",
        "name":    "Bingbot",
    },
    {
        "ua":      "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "keyword": "facebookexternalhit",
        "name":    "Facebook Crawler",
    },
    {
        "ua":      "Twitterbot/1.0",
        "keyword": "Twitterbot",
        "name":    "Twitterbot",
    },
    {
        "ua":      "Mozilla/5.0 (compatible; YandexBot/3.0; +http://yandex.com/bots)",
        "keyword": "YandexBot",
        "name":    "YandexBot",
    },
    {
        "ua":      "Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)",
        "keyword": "AhrefsBot",
        "name":    "AhrefsBot",
    },
    {
        "ua":      "DuckDuckBot/1.0; (+http://duckduckgo.com/duckduckbot.html)",
        "keyword": "DuckDuckBot",
        "name":    "DuckDuckBot",
    },
]

# KI-Bots – Matomo 5.7+ erkennt diese mit recMode=2 automatisch
AI_BOT_USER_AGENTS = [
    {
        "ua":   "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot",
        "name": "ChatGPT-User",
    },
    {
        "ua":   "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot",
        "name": "PerplexityBot",
    },
    {
        "ua":   "Claude-User/1.0 (+https://anthropic.com/claude-user)",
        "name": "Claude-User",
    },
    {
        "ua":   "Mozilla/5.0 (compatible; ClaudeBot/1.0; +https://anthropic.com/claudebot)",
        "name": "ClaudeBot",
    },
    {
        "ua":   "Mozilla/5.0 (compatible; Gemini-User/1.0; +https://cloud.google.com/vertex-ai)",
        "name": "Gemini-User",
    },
    {
        "ua":   "Mozilla/5.0 AppleWebKit/537.36; compatible; CopilotScraping/1.0 (+https://aka.ms/CopilotScraping)",
        "name": "CopilotScraping",
    },
    {
        "ua":   "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)",
        "name": "MetaAI-Crawler",
    },
    {
        "ua":   "Applebot-Extended/1.0 (+http://www.apple.com/go/applebot)",
        "name": "Applebot-Extended",
    },
]

# Simulierte TYPO3-Seiten
TYPO3_PAGES = [
    "/",
    "/ueber-uns/",
    "/leistungen/",
    "/blog/",
    "/blog/artikel-1/",
    "/blog/artikel-2/",
    "/kontakt/",
    "/produkte/",
    "/produkte/kategorie-a/",
    "/datenschutz/",
    "/impressum/",
]

# Referrer-Pool für menschliche Besucher
REFERRERS = [
    "https://www.google.de/",
    "https://www.google.com/",
    "https://www.bing.com/",
    "https://duckduckgo.com/",
    "https://www.linkedin.com/",
    "https://t.co/",
    "",  # Direct
    "",  # Direct
    "",  # Direct
]


# ──────────────────────────────────────────────────────────────────
# Hilfsfunktionen
# ──────────────────────────────────────────────────────────────────

def random_visitor_id() -> str:
    """16 hex chars – Matomo Visitor-ID Format."""
    return "".join(random.choices("0123456789abcdef", k=16))


def random_ip(human: bool = True) -> str:
    """Zufällige IP-Adresse."""
    if human:
        return f"{random.randint(1, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    else:
        # Bots kommen oft aus Rechenzentren
        dc_prefix = random.choice(["34", "35", "52", "54", "18", "3"])
        return f"{dc_prefix}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"


def build_tracking_params(
    visitor_id: str,
    user_agent: str,
    page_url: str,
    page_title: str,
    referrer: str,
    ip: str,
    bot_mode: str,   # "human" | "classic" | "ai"
    site_id: str,
    token: str,
) -> dict:
    """Baut die Matomo Tracking API Parameter zusammen."""

    params: dict = {
        "idsite":      site_id,
        "rec":         "1",
        "apiv":        "1",
        "_id":         visitor_id,
        "url":         page_url,
        "action_name": page_title,
        "ua":          user_agent,
        "lang":        random.choice(["de-DE,de;q=0.9", "en-US,en;q=0.9", "en-GB,en;q=0.8"]),
        "rand":        str(random.randint(100000, 999999)),
        "send_image":  "0",
        # Besuchszeitstempel
        "_idts":       str(int(time.time()) - random.randint(0, 3600 * 24 * 30)),
        "_viewts":     str(int(time.time()) - random.randint(0, 3600 * 2)),
        "_idn":        "0",
        "_refts":      "0",
    }

    if referrer:
        params["urlref"] = referrer

    # cip überschreibt die Client-IP – benötigt token_auth
    if token:
        params["token_auth"] = token
        params["cip"] = ip

    # Bot-spezifische Parameter
    if bot_mode == "ai":
        # recMode=2: Matomo 5.7+ AI-Bot-Erkennungsmodus
        params["recMode"] = "2"
    elif bot_mode == "classic":
        # bots=1: Klassische Bots trotz UA-Erkennung tracken
        params["bots"] = "1"

    return params


def send_request(
    matomo_url: str,
    params: dict,
    user_agent: str,
    dry_run: bool = False,
) -> tuple[int, float]:
    """Sendet einen Tracking-Request. Gibt (status_code, dauer_ms) zurück."""
    if dry_run:
        return (204, 0.0)
    try:
        start = time.perf_counter()
        resp = requests.get(
            matomo_url,
            params=params,
            headers={"User-Agent": user_agent},
            timeout=10,
        )
        duration_ms = (time.perf_counter() - start) * 1000
        return (resp.status_code, round(duration_ms, 1))
    except requests.RequestException:
        return (0, 0.0)


# ──────────────────────────────────────────────────────────────────
# CSV-Logging
# ──────────────────────────────────────────────────────────────────

CSV_FIELDS = [
    "timestamp", "type", "bot_name", "user_agent",
    "ip", "page_url", "referrer", "status_code", "duration_ms",
]


def init_csv(path: Path) -> tuple:
    fh = open(path, "w", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
    writer.writeheader()
    return fh, writer


# ──────────────────────────────────────────────────────────────────
# Statistik-Ausgabe
# ──────────────────────────────────────────────────────────────────

def print_summary(stats: dict) -> None:
    table = Table(
        title="Traffic-Generator Ergebnis",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Kategorie",   style="bold")
    table.add_column("Gesendet",    justify="right")
    table.add_column("Erfolgreich", justify="right", style="green")
    table.add_column("Fehler",      justify="right", style="red")
    table.add_column("Ø ms",        justify="right")

    for category, data in stats.items():
        total   = data["sent"]
        success = data["success"]
        errors  = total - success
        avg_ms  = round(
            sum(data["durations"]) / max(len(data["durations"]), 1), 1
        )
        table.add_row(category, str(total), str(success), str(errors), str(avg_ms))

    console.print(table)


# ──────────────────────────────────────────────────────────────────
# Haupt-Generierungsschleife
# ──────────────────────────────────────────────────────────────────

def run(
    total: int,
    bot_ratio: float,
    delay_min: float,
    delay_max: float,
    matomo_url: str,
    site_id: str,
    token: str,
    typo3_base: str,
    dry_run: bool,
) -> None:

    # Zahlen berechnen
    n_bots    = int(total * bot_ratio)
    n_humans  = total - n_bots
    n_ai      = int(n_bots * 0.6)   # 60 % der Bots = KI-Bots
    n_classic = n_bots - n_ai        # 40 % der Bots = klassische Crawler

    # CSV-Log initialisieren
    ts_str   = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = LOG_DIR / f"traffic_{ts_str}.csv"
    csv_fh, csv_writer = init_csv(csv_path)

    console.rule("[bold cyan]Matomo / TYPO3 Traffic-Generator[/bold cyan]")
    console.print(
        f"[bold]Requests gesamt:[/bold] {total}   "
        f"[green]Menschen: {n_humans}[/green]   "
        f"[yellow]Klassische Bots: {n_classic}[/yellow]   "
        f"[red]KI-Bots: {n_ai}[/red]"
    )
    if dry_run:
        console.print("[bold magenta]⚠  DRY-RUN – keine echten Requests werden gesendet[/bold magenta]")
    console.print()

    # Request-Pool mischen
    request_pool: list[str] = (
        ["human"]   * n_humans +
        ["classic"] * n_classic +
        ["ai"]      * n_ai
    )
    random.shuffle(request_pool)

    # Statistik-Tracking
    stats: dict[str, dict] = {
        "Mensch":          {"sent": 0, "success": 0, "durations": []},
        "Klassischer Bot": {"sent": 0, "success": 0, "durations": []},
        "KI-Bot":          {"sent": 0, "success": 0, "durations": []},
    }

    # Persistente Sitzungen für Wiederkehrer
    human_sessions: dict[str, dict] = {}

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
    )

    with progress:
        task = progress.add_task("[cyan]Generiere Traffic …", total=total)

        for req_type in request_pool:

            # Zufällige TYPO3-Seite
            page_path  = random.choice(TYPO3_PAGES)
            page_url   = f"{typo3_base}{page_path}"
            page_title = (
                page_path.strip("/").replace("-", " ").replace("/", " › ").title()
                or "Startseite"
            )

            # ── Mensch ─────────────────────────────────────────────
            if req_type == "human":
                referrer = random.choice(REFERRERS)

                # 30 % neue Besucher, 70 % Wiederkehrer
                if not human_sessions or random.random() < 0.3:
                    vid = random_visitor_id()
                    human_sessions[vid] = {
                        "ua": random.choice(HUMAN_USER_AGENTS),
                        "ip": random_ip(human=True),
                    }
                else:
                    vid = random.choice(list(human_sessions.keys()))

                sess = human_sessions[vid]
                params = build_tracking_params(
                    visitor_id=vid,
                    user_agent=sess["ua"],
                    page_url=page_url,
                    page_title=page_title,
                    referrer=referrer,
                    ip=sess["ip"],
                    bot_mode="human",
                    site_id=site_id,
                    token=token,
                )
                status, dur = send_request(matomo_url, params, sess["ua"], dry_run)
                cat      = "Mensch"
                bot_name = "—"
                ua_log   = sess["ua"]

            # ── Klassischer Bot ────────────────────────────────────
            elif req_type == "classic":
                bot      = random.choice(CLASSIC_BOT_USER_AGENTS)
                vid      = random_visitor_id()
                ip       = random_ip(human=False)
                params = build_tracking_params(
                    visitor_id=vid,
                    user_agent=bot["ua"],
                    page_url=page_url,
                    page_title=page_title,
                    referrer="",
                    ip=ip,
                    bot_mode="classic",
                    site_id=site_id,
                    token=token,
                )
                status, dur = send_request(matomo_url, params, bot["ua"], dry_run)
                cat      = "Klassischer Bot"
                bot_name = bot["name"]
                ua_log   = bot["ua"]

            # ── KI-Bot ─────────────────────────────────────────────
            else:
                bot      = random.choice(AI_BOT_USER_AGENTS)
                vid      = random_visitor_id()
                ip       = random_ip(human=False)
                params = build_tracking_params(
                    visitor_id=vid,
                    user_agent=bot["ua"],
                    page_url=page_url,
                    page_title=page_title,
                    referrer="",
                    ip=ip,
                    bot_mode="ai",
                    site_id=site_id,
                    token=token,
                )
                status, dur = send_request(matomo_url, params, bot["ua"], dry_run)
                cat      = "KI-Bot"
                bot_name = bot["name"]
                ua_log   = bot["ua"]

            # Statistik aktualisieren
            stats[cat]["sent"] += 1
            if status in (200, 204):
                stats[cat]["success"] += 1
            stats[cat]["durations"].append(dur)

            # CSV-Zeile schreiben
            csv_writer.writerow({
                "timestamp":   datetime.now(timezone.utc).isoformat(),
                "type":        cat,
                "bot_name":    bot_name,
                "user_agent":  ua_log[:120],
                "ip":          params.get("cip", "n/a"),
                "page_url":    page_url,
                "referrer":    params.get("urlref", ""),
                "status_code": status,
                "duration_ms": dur,
            })

            progress.advance(task)
            time.sleep(random.uniform(delay_min, delay_max))

    csv_fh.close()

    console.print()
    print_summary(stats)
    console.print(f"\n[dim]Log gespeichert unter: {csv_path}[/dim]")


# ──────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generiert gemischten Bot/Human-Traffic für Matomo + TYPO3",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--requests",   type=int,   default=TOTAL_REQUESTS, help="Gesamtzahl Requests")
    parser.add_argument("--bot-ratio",  type=float, default=BOT_RATIO,      help="Bot-Anteil 0.0–1.0")
    parser.add_argument("--delay-min",  type=float, default=DELAY_MIN,      help="Min. Pause in Sek.")
    parser.add_argument("--delay-max",  type=float, default=DELAY_MAX,      help="Max. Pause in Sek.")
    parser.add_argument("--site-id",    type=str,   default=MATOMO_SITE_ID, help="Matomo Site-ID")
    parser.add_argument("--matomo-url", type=str,   default=MATOMO_URL,     help="Matomo Tracking Endpoint")
    parser.add_argument("--typo3-url",  type=str,   default=TYPO3_BASE,     help="TYPO3 Basis-URL")
    parser.add_argument("--token",      type=str,   default=MATOMO_TOKEN,   help="Matomo token_auth")
    parser.add_argument("--dry-run",    action="store_true",                 help="Keine echten Requests senden")
    args = parser.parse_args()

    run(
        total=args.requests,
        bot_ratio=args.bot_ratio,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
        matomo_url=args.matomo_url,
        site_id=args.site_id,
        token=args.token,
        typo3_base=args.typo3_url,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
