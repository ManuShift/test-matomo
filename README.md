# Matomo + TYPO3 Testumgebung mit Bot-Traffic-Generator

## Ordnerstruktur

```
matomo-typo3-stack/
├── docker-compose.yml
├── README.md
│
├── mariadb/
│   └── init/
│       └── 01_create_matomo_db.sql     ← wird beim ersten DB-Start auto ausgeführt
│
├── matomo/
│   └── config/                         ← config.ini.php wird hier lokal persistiert
│
├── traffic-generator/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── generate_traffic.py             ← lokal editierbar, kein Rebuild nötig
│
└── data/                               ← ALLES lokal gespeichert, kein Datenverlust
    ├── mariadb/                        ← MariaDB-Datenbankdateien
    ├── matomo/                         ← Matomo-Installation + Plugins
    ├── typo3/
    │   ├── fileadmin/
    │   ├── uploads/
    │   └── typo3conf/
    └── traffic-logs/                   ← CSV-Logs jedes Generator-Laufs
```

---

## Schnellstart

### 1. Stack starten

```bash
docker compose up -d db matomo typo3
```

### 2. Matomo einrichten

Öffne **http://localhost:8081** und folge dem Setup-Wizard.

| Feld        | Wert        |
|-------------|-------------|
| DB-Host     | `db`        |
| DB-Name     | `matomo`    |
| DB-User     | `matomo`    |
| DB-Passwort | `matomopass`|

Nach dem Setup:
- **BotTracker-Plugin** installieren:
  `Administration → Marketplace → "BotTracker" suchen → Installieren`
- Website anlegen und **Site-ID** merken (normalerweise `1`)

### 3. BotTracker konfigurieren

`Administration → Bot Tracker → Configuration`

Empfohlene Keyword-Einträge für KI-Bots:

| Keyword           | Bot                  |
|-------------------|----------------------|
| `ChatGPT-User`    | OpenAI               |
| `PerplexityBot`   | Perplexity AI        |
| `ClaudeBot`       | Anthropic            |
| `Claude-User`     | Anthropic            |
| `Gemini-User`     | Google               |
| `CopilotScraping` | Microsoft Copilot    |
| `meta-externalagent` | Meta AI           |
| `Applebot-Extended`  | Apple AI          |

„Extra Stats" für jeden Eintrag aktivieren = detailliertere Auswertung.

### 4. API-Token holen

`Administration → Personal → Sicherheit → Auth-Token generieren`

Token in `docker-compose.yml` eintragen:
```yaml
MATOMO_TOKEN_AUTH: "dein_32_zeichen_token_hier"
```

### 5. TYPO3 einrichten

Öffne **http://localhost:8080** → TYPO3-Installer durchlaufen.

---

## Traffic-Generator

### Einfacher Start

```bash
docker compose run --rm traffic-generator
```

### Mit eigenen Parametern

```bash
docker compose run --rm traffic-generator python generate_traffic.py \
  --requests 500 \
  --bot-ratio 0.5 \
  --delay-min 0.1 \
  --delay-max 1.0
```

### Dry-Run (kein echter Request)

```bash
docker compose run --rm traffic-generator python generate_traffic.py --dry-run
```

### Alle Parameter

| Parameter      | Default | Beschreibung                              |
|----------------|---------|-------------------------------------------|
| `--requests`   | 200     | Gesamtzahl der Requests                   |
| `--bot-ratio`  | 0.4     | Anteil Bot-Traffic (0.0 = nur Menschen)   |
| `--delay-min`  | 0.3 s   | Mindestpause zwischen Requests            |
| `--delay-max`  | 2.0 s   | Maximalpause zwischen Requests            |
| `--site-id`    | 1       | Matomo Site-ID                            |
| `--token`      | ""      | Matomo token_auth (für IP-Override nötig) |
| `--dry-run`    | false   | Nur simulieren, nichts senden             |

---

## Bot-Kategorien

### KI-Bots (60 % der Bot-Requests)
Gesendet mit `recMode=2` → Matomo 5.7+ erkennt sie als AI Assistants.

`ChatGPT-User` · `PerplexityBot` · `ClaudeBot` · `Claude-User` ·
`Gemini-User` · `CopilotScraping` · `MetaAI-Crawler` · `Applebot-Extended`

### Klassische Crawler (40 % der Bot-Requests)
Gesendet mit `bots=1` → BotTracker-Plugin greift per Keyword.

`Googlebot` · `Bingbot` · `Facebook Crawler` · `Twitterbot` ·
`YandexBot` · `AhrefsBot` · `DuckDuckBot`

### Menschliche Besucher
- Chrome, Firefox, Safari, Edge, Mobile-Browser
- 30 % neue Besucher / 70 % Wiederkehrer (Sitzungs-Simulation)
- Referrer: Google, Bing, DuckDuckGo, LinkedIn, Direct

---

## Logs

Jeder Lauf erzeugt eine CSV-Datei unter `./data/traffic-logs/`:

```
traffic_20250316_143022.csv
```

**Spalten:** `timestamp, type, bot_name, user_agent, ip, page_url, referrer, status_code, duration_ms`

---

## Ports

| Service | URL                   |
|---------|-----------------------|
| TYPO3   | http://localhost:8080 |
| Matomo  | http://localhost:8081 |
| MariaDB | localhost:3306        |
