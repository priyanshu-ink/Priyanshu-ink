#!/usr/bin/env python3
"""
Generate a cozy, animated, self-updating pixel/vector GitHub Room SVG.
Zero external dependencies (Python 3 stdlib only).
Sources:
  - Live weather: Open-Meteo API (free, no key required)
  - Latest commits & languages: GitHub Public REST API
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from typing import Any

# ─────────────────────────── CONFIGURATION ───────────────────────────
GITHUB_USER = os.getenv("GITHUB_USER", "priyanshu-ink")
CITY_NAME = os.getenv("CITY_NAME", "Jharkhand")
LAT = float(os.getenv("LAT", "24.48"))
LON = float(os.getenv("LON", "86.69"))
TIMEZONE_OFFSET = dt.timedelta(hours=5, minutes=30)  # IST (UTC+5:30)
OUTPUT_PATH = os.getenv("OUTPUT_PATH", "assets/room.svg")

USER_AGENT = "priyanshu-ink-live-room/1.0 (+https://github.com/priyanshu-ink)"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

LANG_COLORS: dict[str, str] = {
    "HTML": "#e34c26",
    "CSS": "#6366f1",
    "JavaScript": "#f59e0b",
    "TypeScript": "#38bdf8",
    "Java": "#d97706",
    "Python": "#3b82f6",
    "Shell": "#22c55e",
    "C": "#94a3b8",
    "C++": "#ec4899",
    "Kotlin": "#a855f7",
    "Markdown": "#64748b",
    "Vue": "#10b981",
    "Dart": "#06b6d4",
    "Go": "#2dd4bf",
    "Rust": "#ea580c",
}


# ─────────────────────────── DATA FETCHING ───────────────────────────
def fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> Any:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_weather() -> dict[str, Any]:
    now_ist = dt.datetime.now(dt.timezone.utc) + TIMEZONE_OFFSET
    fallback_is_day = 6 <= now_ist.hour < 18
    fallback = {
        "temp": 24,
        "code": 0,
        "is_day": fallback_is_day,
        "label": "Clear" if fallback_is_day else "Clear night",
        "kind": "clear",
    }
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}"
        f"&current=temperature_2m,weather_code,is_day"
        f"&timezone=Asia%2FKolkata"
    )
    try:
        data = fetch_json(url)
        cur = data.get("current", {})
        temp = round(float(cur.get("temperature_2m", fallback["temp"])))
        code = int(cur.get("weather_code", 0))
        is_day = bool(cur.get("is_day", 1 if fallback_is_day else 0))

        if code == 0:
            kind, label = "clear", "Clear" if is_day else "Clear night"
        elif code in (1, 2):
            kind, label = "partly", "Partly cloudy"
        elif code in (3, 45, 48):
            kind, label = "cloudy", "Cloudy" if code == 3 else "Foggy"
        elif code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
            kind, label = "rain", "Rain"
        elif code in (95, 96, 99):
            kind, label = "storm", "Thunderstorm"
        else:
            kind, label = "cloudy", "Breezy"

        return {"temp": temp, "code": code, "is_day": is_day, "label": label, "kind": kind}
    except Exception:
        return fallback


def get_github_data() -> tuple[list[tuple[str, str]], list[tuple[str, int]]]:
    headers: dict[str, str] = {}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    commits: list[tuple[str, str]] = []
    lang_counts: dict[str, int] = {}

    # 1) Fetch latest push commits from public events
    try:
        events = fetch_json(
            f"https://api.github.com/users/{GITHUB_USER}/events/public?per_page=40",
            headers=headers,
        )
        if isinstance(events, list):
            for ev in events:
                if ev.get("type") != "PushEvent":
                    continue
                repo_full = ev.get("repo", {}).get("name", "")
                repo_short = repo_full.split("/")[-1] if repo_full else "repo"
                payload_commits = ev.get("payload", {}).get("commits", [])
                for c in reversed(payload_commits):
                    msg = (c.get("message") or "").splitlines()[0].strip()
                    if msg:
                        commits.append((repo_short, msg))
                    if len(commits) >= 4:
                        break
                if len(commits) >= 4:
                    break
    except Exception:
        pass

    # 2) Fetch repos for languages (and fallback commit lines)
    try:
        repos = fetch_json(
            f"https://api.github.com/users/{GITHUB_USER}/repos?per_page=100&sort=pushed",
            headers=headers,
        )
        if isinstance(repos, list):
            own_repos = [r for r in repos if not r.get("fork")]
            # Fetch full byte-weighted language breakdown from top 10 recently pushed repos
            for r in own_repos[:10]:
                lang_url = r.get("languages_url")
                if lang_url:
                    try:
                        ldata = fetch_json(lang_url, headers=headers, timeout=8)
                        if isinstance(ldata, dict):
                            for k, v in ldata.items():
                                lang_counts[k] = lang_counts.get(k, 0) + int(v)
                    except Exception:
                        lang = r.get("language")
                        if lang:
                            lang_counts[lang] = lang_counts.get(lang, 0) + 1
                else:
                    lang = r.get("language")
                    if lang:
                        lang_counts[lang] = lang_counts.get(lang, 0) + 1
            if not commits:
                for r in repos[:4]:
                    name = r.get("name", "project")
                    desc = (r.get("description") or "Updated repository").strip()
                    commits.append((name, desc))
    except Exception:
        pass

    if not commits:
        commits = [
            ("Sakusha-apk", "refine graph physics & read mode"),
            ("IDK-Code", "polish CodeMirror 6 OLED theme"),
            ("priyanshu-ink", "refresh live room status"),
        ]

    if not lang_counts:
        lang_counts = {
            "HTML": 6,
            "JavaScript": 5,
            "CSS": 4,
            "Java": 2,
            "Python": 1,
            "Shell": 1,
        }

    top_langs = sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    return commits[:4], top_langs


# ─────────────────────────── SVG HELPERS ───────────────────────────
def trunc(text: str, max_len: int) -> str:
    text = " ".join(text.split())
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def build_window_scene(weather: dict[str, Any]) -> str:
    kind = weather["kind"]
    is_day = weather["is_day"]

    # Window frame bounds: x=54..250, y=54..220 (w=196, h=166)
    parts: list[str] = []

    if is_day and kind == "clear":
        parts.append('<rect x="54" y="54" width="196" height="166" fill="url(#skyDay)"/>')
        # Warm glowing sun
        parts.append('<circle cx="204" cy="96" r="34" fill="#fde68a" fill-opacity="0.24"/>')
        parts.append('<circle cx="204" cy="96" r="19" fill="#fbbf24"/>')
        # Soft drifting pixel cloud
        parts.append(
            '<g class="cloud-drift" fill="#fef3c7" fill-opacity="0.72">'
            '<rect x="78" y="106" width="46" height="10" rx="5"/>'
            '<rect x="88" y="97" width="26" height="12" rx="6"/>'
            '</g>'
        )
    elif not is_day and kind == "clear":
        parts.append('<rect x="54" y="54" width="196" height="166" fill="url(#skyNight)"/>')
        # Crescent moon
        parts.append('<circle cx="202" cy="92" r="16" fill="#fef3c7"/>')
        parts.append('<circle cx="209" cy="87" r="14" fill="#0f172a"/>')
        # Twinkling stars
        stars = [
            (78, 76, 1.8, "0s"),
            (118, 68, 1.4, "0.6s"),
            (154, 88, 1.7, "1.1s"),
            (94, 114, 1.2, "1.7s"),
            (172, 122, 1.5, "0.3s"),
            (132, 134, 1.1, "2.1s"),
            (228, 128, 1.3, "1.4s"),
        ]
        for sx, sy, sr, delay in stars:
            parts.append(
                f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="#fef3c7" class="star" style="animation-delay:{delay}"/>'
            )
    elif kind in ("partly", "cloudy"):
        sky = "url(#skyCloudDay)" if is_day else "url(#skyCloudNight)"
        parts.append(f'<rect x="54" y="54" width="196" height="166" fill="{sky}"/>')
        if is_day and kind == "partly":
            parts.append('<circle cx="204" cy="92" r="18" fill="#fbbf24" fill-opacity="0.9"/>')
        cloud_col = "#e2e8f0" if is_day else "#475569"
        parts.append(
            f'<g class="cloud-drift" fill="{cloud_col}" fill-opacity="0.82">'
            '<rect x="72" y="102" width="66" height="16" rx="8"/>'
            '<rect x="86" y="88" width="38" height="18" rx="9"/>'
            '</g>'
        )
        parts.append(
            f'<g class="cloud-drift-slow" fill="{cloud_col}" fill-opacity="0.58">'
            '<rect x="144" y="128" width="76" height="14" rx="7"/>'
            '<rect x="160" y="117" width="44" height="15" rx="7"/>'
            '</g>'
        )
    else:  # rain / storm
        parts.append('<rect x="54" y="54" width="196" height="166" fill="url(#skyRain)"/>')
        if kind == "storm":
            parts.append('<rect x="54" y="54" width="196" height="166" fill="#fef3c7" class="lightning"/>')
        # Dark storm clouds
        parts.append(
            '<g fill="#334155">'
            '<rect x="64" y="72" width="84" height="20" rx="10"/>'
            '<rect x="82" y="58" width="48" height="20" rx="10"/>'
            '<rect x="134" y="80" width="90" height="20" rx="10"/>'
            '<rect x="156" y="66" width="52" height="18" rx="9"/>'
            '</g>'
        )
        # Animated falling rain streaks
        drops = [
            (72, 98, "0s"),
            (94, 112, "0.25s"),
            (116, 102, "0.55s"),
            (138, 118, "0.15s"),
            (162, 100, "0.4s"),
            (184, 114, "0.7s"),
            (208, 106, "0.3s"),
            (230, 120, "0.6s"),
        ]
        for dx, dy, delay in drops:
            parts.append(
                f'<line x1="{dx}" y1="{dy}" x2="{dx - 5}" y2="{dy + 16}" '
                f'stroke="#93c5fd" stroke-width="1.6" stroke-linecap="round" '
                f'class="rain-drop" style="animation-delay:{delay}"/>'
            )

    # Distant city/hill silhouette inside window
    parts.append(
        '<path d="M54 220 L54 188 L76 188 L76 176 L98 176 L98 192 L122 192 L122 168 '
        'L146 168 L146 186 L170 186 L170 174 L196 174 L196 190 L224 190 L224 180 '
        'L250 180 L250 220 Z" fill="#0b0f19" fill-opacity="0.72"/>'
    )
    # Tiny glowing window lights on distant silhouettes
    parts.append('<rect x="129" y="176" width="4" height="4" fill="#fbbf24" fill-opacity="0.7"/>')
    parts.append('<rect x="137" y="182" width="4" height="4" fill="#fbbf24" fill-opacity="0.55"/>')
    parts.append('<rect x="83" y="184" width="4" height="4" fill="#fbbf24" fill-opacity="0.5"/>')
    parts.append('<rect x="180" y="182" width="4" height="4" fill="#fbbf24" fill-opacity="0.6"/>')

    # Window mullions (crossbar frame)
    parts.append('<rect x="150" y="54" width="4" height="166" fill="#171412"/>')
    parts.append('<rect x="54" y="138" width="196" height="4" fill="#171412"/>')
    return "\n    ".join(parts)


def build_bookshelf(langs: list[tuple[str, int]]) -> str:
    # Shelf surface at x=646..900, y=148
    parts: list[str] = []
    cur_x = 656
    heights = [54, 62, 48, 58, 66, 52, 60, 49]
    widths = [24, 22, 26, 20, 24, 22, 26, 22]

    for idx, (lang, _count) in enumerate(langs[:8]):
        w = widths[idx % len(widths)]
        h = heights[idx % len(heights)]
        y = 148 - h
        color = LANG_COLORS.get(lang, "#f59e0b")
        short = lang[:7] if len(lang) > 7 else lang
        if lang == "JavaScript":
            short = "JS"
        elif lang == "TypeScript":
            short = "TS"
        elif lang == "Markdown":
            short = "MD"
        elif lang == "Python":
            short = "PY"

        cx = cur_x + w / 2
        cy = y + h / 2 + 1
        parts.append(
            f'<g>'
            f'<rect x="{cur_x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}" fill-opacity="0.88" stroke="#0b0c10" stroke-width="1"/>'
            f'<rect x="{cur_x + 3}" y="{y + 6}" width="{w - 6}" height="2.5" rx="1" fill="#ffffff" fill-opacity="0.28"/>'
            f'<rect x="{cur_x + 3}" y="{y + h - 8}" width="{w - 6}" height="2.5" rx="1" fill="#000000" fill-opacity="0.26"/>'
            f'<text x="{cx}" y="{cy}" transform="rotate(-90 {cx} {cy})" class="mono" font-size="8.5" font-weight="700" '
            f'fill="#0b0c10" text-anchor="middle" dominant-baseline="central">{html.escape(short)}</text>'
            f'</g>'
        )
        cur_x += w + 4

    # Small amber succulent pot on right end of shelf if space remains
    if cur_x < 862:
        px = 868
        parts.append(
            f'<rect x="{px}" y="128" width="22" height="20" rx="3" fill="#7c2d12" stroke="#0b0c10" stroke-width="1"/>'
            f'<rect x="{px - 2}" y="125" width="26" height="5" rx="2" fill="#9a3412"/>'
            f'<path d="M{px + 11} 125 Q{px + 2} 112 {px + 5} 102 Q{px + 11} 112 {px + 11} 125 Z" fill="#15803d"/>'
            f'<path d="M{px + 11} 125 Q{px + 20} 112 {px + 17} 102 Q{px + 11} 112 {px + 11} 125 Z" fill="#16a34a"/>'
            f'<path d="M{px + 11} 125 L{px + 11} 98" stroke="#22c55e" stroke-width="3" stroke-linecap="round"/>'
        )
    return "\n    ".join(parts)


def build_monitor_commits(commits: list[tuple[str, str]]) -> str:
    # Monitor inner screen: x=330..608, y=132..266
    lines: list[str] = []
    y = 168
    for repo, msg in commits[:4]:
        r_txt = html.escape(trunc(repo, 13))
        m_txt = html.escape(trunc(msg, 24))
        lines.append(
            f'<text x="344" y="{y}" class="mono" font-size="10.2" fill="#fbbf24">{r_txt}</text>'
            f'<text x="344" y="{y + 13}" class="mono" font-size="9.6" fill="#d4d4d8">› {m_txt}</text>'
        )
        y += 28
    return "\n      ".join(lines)


def render_svg(weather: dict[str, Any], commits: list[tuple[str, str]], langs: list[tuple[str, int]]) -> str:
    now_ist = dt.datetime.now(dt.timezone.utc) + TIMEZONE_OFFSET
    updated_label = now_ist.strftime("%d %b · %H:%M IST")
    temp_str = f"{weather['temp']}°C"
    w_label = html.escape(f"{temp_str} · {CITY_NAME} · {weather['label']}")
    lang_summary = html.escape(" · ".join(l for l, _ in langs[:5]))

    window_svg = build_window_scene(weather)
    books_svg = build_bookshelf(langs)
    commits_svg = build_monitor_commits(commits)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 440" width="100%" role="img" aria-label="{html.escape(GITHUB_USER)} Live Coding Room">
  <defs>
    <linearGradient id="wallGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0b0c10"/>
      <stop offset="70%" stop-color="#111216"/>
      <stop offset="100%" stop-color="#161412"/>
    </linearGradient>

    <linearGradient id="deskTop" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#2b211a"/>
      <stop offset="100%" stop-color="#1a1410"/>
    </linearGradient>

    <radialGradient id="lampPool" cx="50%" cy="0%" r="85%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#d97706" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#0b0c10" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="screenGlow" cx="50%" cy="50%" r="65%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0b0c10" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="skyDay" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#1d4ed8"/>
      <stop offset="65%" stop-color="#60a5fa"/>
      <stop offset="100%" stop-color="#fde68a"/>
    </linearGradient>
    <linearGradient id="skyNight" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#05070e"/>
      <stop offset="65%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="skyCloudDay" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#334155"/>
      <stop offset="100%" stop-color="#64748b"/>
    </linearGradient>
    <linearGradient id="skyCloudNight" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#090d16"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="skyRain" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0b1120"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>

    <pattern id="wallDots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="#ffffff" fill-opacity="0.045"/>
    </pattern>

    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="#000000" fill-opacity="0.22"/>
    </pattern>

    <clipPath id="roomClip"><rect width="960" height="440" rx="20"/></clipPath>
    <clipPath id="winClip"><rect x="54" y="54" width="196" height="166" rx="4"/></clipPath>
    <clipPath id="screenClip"><rect x="330" y="132" width="278" height="142" rx="6"/></clipPath>
  </defs>

  <style>
    .mono {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }}
    .sans {{
      font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }}
    .kanji {{
      font-family: "Hiragino Sans", "Yu Gothic", "Noto Sans CJK JP", "Meiryo", sans-serif;
    }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    @keyframes breathe {{
      0%, 100% {{ transform: translateY(0px) scaleY(1); }}
      50% {{ transform: translateY(-1.8px) scaleY(1.03); }}
    }}
    @keyframes floatZ {{
      0% {{ opacity: 0; transform: translate(0px, 2px); }}
      35% {{ opacity: 0.9; }}
      100% {{ opacity: 0; transform: translate(8px, -18px); }}
    }}
    @keyframes steamRise {{
      0% {{ opacity: 0; transform: translateY(4px); }}
      40% {{ opacity: 0.55; }}
      100% {{ opacity: 0; transform: translateY(-16px); }}
    }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.95; }}
      50% {{ opacity: 0.25; }}
    }}
    @keyframes rainFall {{
      0% {{ opacity: 0; transform: translate(0, -10px); }}
      30% {{ opacity: 0.85; }}
      100% {{ opacity: 0; transform: translate(-18px, 64px); }}
    }}
    @keyframes cloudDrift {{
      0%, 100% {{ transform: translateX(0px); }}
      50% {{ transform: translateX(14px); }}
    }}
    @keyframes flash {{
      0%, 92%, 96%, 100% {{ opacity: 0; }}
      93%, 95% {{ opacity: 0.42; }}
    }}
    @keyframes dotPulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.4; }}
    }}
    .cursor {{ animation: blink 1s steps(1, end) infinite; }}
    .cat-breathe {{ transform-origin: 760px 306px; animation: breathe 3.8s ease-in-out infinite; }}
    .z1 {{ animation: floatZ 3.2s ease-in-out infinite; }}
    .z2 {{ animation: floatZ 3.2s ease-in-out 1.1s infinite; }}
    .z3 {{ animation: floatZ 3.2s ease-in-out 2.2s infinite; }}
    .steam1 {{ animation: steamRise 2.8s ease-in-out infinite; }}
    .steam2 {{ animation: steamRise 2.8s ease-in-out 1.2s infinite; }}
    .star {{ animation: twinkle 2.8s ease-in-out infinite; }}
    .rain-drop {{ animation: rainFall 1.05s linear infinite; }}
    .cloud-drift {{ animation: cloudDrift 12s ease-in-out infinite; }}
    .cloud-drift-slow {{ animation: cloudDrift 16s ease-in-out infinite reverse; }}
    .lightning {{ opacity: 0; animation: flash 7s infinite; }}
    .live-dot {{ animation: dotPulse 2s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .cursor, .cat-breathe, .z1, .z2, .z3, .steam1, .steam2, .star, .rain-drop, .cloud-drift, .cloud-drift-slow, .lightning, .live-dot {{
        animation: none;
      }}
    }}
  </style>

  <g clip-path="url(#roomClip)">
    <!-- Room wall -->
    <rect width="960" height="440" fill="url(#wallGrad)"/>
    <rect width="960" height="440" fill="url(#wallDots)"/>

    <!-- Subtle warm monitor + lamp ambient glow on wall -->
    <ellipse cx="469" cy="205" rx="220" ry="125" fill="url(#screenGlow)"/>
    <polygon points="154,282 290,282 320,380 40,380" fill="url(#lampPool)" transform="translate(500, -108) scale(0.9, 1.1)"/>

    <!-- Minimal wall poster with 作者 kanji -->
    <g transform="translate(310, 48)">
      <rect width="62" height="66" rx="4" fill="#171614" stroke="#3f3a34" stroke-width="1.5"/>
      <text x="31" y="40" class="kanji" font-size="24" font-weight="700" fill="#f59e0b" fill-opacity="0.82" text-anchor="middle">作者</text>
      <text x="31" y="57" class="mono" font-size="6.8" fill="#a1a1aa" text-anchor="middle" letter-spacing="0.14em">STUDIO</text>
    </g>

    <!-- Minimal IST Clock badge on wall -->
    <g transform="translate(404, 52)">
      <rect width="128" height="32" rx="8" fill="#121318" stroke="#27272a" stroke-width="1.2"/>
      <circle cx="15" cy="16" r="3" fill="#f59e0b" class="live-dot"/>
      <text x="26" y="20" class="mono" font-size="10.5" fill="#e5e7eb">{now_ist.strftime("%H:%M")} IST</text>
    </g>

    <!-- ═══ WINDOW (Live Weather) ═══ -->
    <g>
      <rect x="44" y="44" width="216" height="186" rx="8" fill="#1c1917" stroke="#3a332c" stroke-width="2"/>
      <g clip-path="url(#winClip)">
        {window_svg}
      </g>
      <!-- Window sill -->
      <rect x="34" y="226" width="236" height="14" rx="4" fill="#2c221b" stroke="#0b0c10" stroke-width="1.2"/>
      <!-- Tiny weather readout pill under window -->
      <rect x="44" y="248" width="216" height="24" rx="12" fill="#121318" stroke="#27272a" stroke-width="1"/>
      <text x="152" y="264" class="mono" font-size="10" fill="#d4d4d8" text-anchor="middle">{w_label}</text>
    </g>

    <!-- ═══ BOOKSHELF (GitHub Languages) ═══ -->
    <g>
      {books_svg}
      <!-- Wooden shelf board & brackets -->
      <rect x="644" y="148" width="266" height="11" rx="3" fill="#3a2c22" stroke="#0b0c10" stroke-width="1"/>
      <rect x="664" y="159" width="10" height="16" rx="2" fill="#261d17"/>
      <rect x="880" y="159" width="10" height="16" rx="2" fill="#261d17"/>
      <!-- Small language caption -->
      <text x="646" y="182" class="mono" font-size="8.6" fill="#71717a" letter-spacing="0.06em">SHELF: {lang_summary}</text>
    </g>

    <!-- ═══ DESK ═══ -->
    <rect x="0" y="302" width="960" height="18" fill="#3a2c22"/>
    <rect x="0" y="316" width="960" height="124" fill="url(#deskTop)"/>
    <line x1="0" y1="302" x2="960" y2="302" stroke="#f59e0b" stroke-opacity="0.24" stroke-width="1.2"/>

    <!-- Desk Lamp (right side behind cat) -->
    <g transform="translate(822, 198)">
      <path d="M46 106 L46 42 L20 14" stroke="#52525b" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <ellipse cx="46" cy="108" rx="18" ry="5" fill="#27272a" stroke="#0b0c10"/>
      <path d="M6 20 L34 6 L40 20 L12 30 Z" fill="#27272a" stroke="#52525b" stroke-width="1"/>
      <ellipse cx="22" cy="25" rx="9" ry="3.5" fill="#fbbf24"/>
    </g>

    <!-- ═══ WIDE MONITOR (Live Commits) ═══ -->
    <g>
      <!-- Stand -->
      <rect x="454" y="280" width="30" height="24" rx="2" fill="#27272a"/>
      <rect x="424" y="298" width="90" height="8" rx="4" fill="#3f3f46" stroke="#0b0c10" stroke-width="1"/>
      <!-- Bezel -->
      <rect x="318" y="120" width="302" height="166" rx="12" fill="#18181b" stroke="#3f3f46" stroke-width="1.8"/>
      <!-- Screen -->
      <g clip-path="url(#screenClip)">
        <rect x="330" y="132" width="278" height="142" fill="#090a0d"/>
        <!-- Top terminal bar -->
        <rect x="330" y="132" width="278" height="22" fill="#121318"/>
        <circle cx="344" cy="143" r="3" fill="#ef4444" fill-opacity="0.8"/>
        <circle cx="355" cy="143" r="3" fill="#f59e0b" fill-opacity="0.85"/>
        <circle cx="366" cy="143" r="3" fill="#22c55e" fill-opacity="0.8"/>
        <text x="380" y="147" class="mono" font-size="9.2" fill="#a1a1aa">git log -n 4 --oneline</text>

        <!-- Commit lines -->
        {commits_svg}

        <!-- Blinking cursor -->
        <rect x="588" y="256" width="7" height="11" rx="1" fill="#f59e0b" class="cursor"/>

        <!-- Subtle CRT scanlines -->
        <rect x="330" y="132" width="278" height="142" fill="url(#scanlines)"/>
      </g>
      <!-- Tiny amber power LED -->
      <circle cx="603" cy="280" r="2" fill="#f59e0b" class="live-dot"/>
    </g>

    <!-- Mechanical Keyboard on Desk -->
    <g transform="translate(362, 326)">
      <rect width="196" height="32" rx="6" fill="#18181b" stroke="#3f3f46" stroke-width="1.2"/>
      <g fill="#27272a">
        <rect x="10" y="7" width="14" height="6" rx="1.5"/>
        <rect x="28" y="7" width="14" height="6" rx="1.5"/>
        <rect x="46" y="7" width="14" height="6" rx="1.5"/>
        <rect x="64" y="7" width="14" height="6" rx="1.5"/>
        <rect x="82" y="7" width="14" height="6" rx="1.5"/>
        <rect x="100" y="7" width="14" height="6" rx="1.5"/>
        <rect x="118" y="7" width="14" height="6" rx="1.5"/>
        <rect x="136" y="7" width="14" height="6" rx="1.5"/>
        <rect x="154" y="7" width="14" height="6" rx="1.5"/>
        <rect x="172" y="7" width="14" height="6" rx="1.5"/>
        <rect x="16" y="17" width="22" height="6" rx="1.5"/>
        <rect x="44" y="17" width="82" height="6" rx="1.5" fill="#f59e0b" fill-opacity="0.35"/>
        <rect x="132" y="17" width="22" height="6" rx="1.5"/>
        <rect x="160" y="17" width="22" height="6" rx="1.5"/>
      </g>
    </g>

    <!-- Mouse -->
    <rect x="576" y="330" width="22" height="28" rx="10" fill="#18181b" stroke="#3f3f46" stroke-width="1.2"/>
    <line x1="587" y1="333" x2="587" y2="341" stroke="#f59e0b" stroke-width="1.5" stroke-linecap="round"/>

    <!-- Coffee Mug with Animated Steam -->
    <g transform="translate(248, 286)">
      <path d="M26 8 C34 8 34 22 26 22" fill="none" stroke="#d4d4d8" stroke-width="3" stroke-linecap="round"/>
      <rect x="4" y="4" width="24" height="26" rx="5" fill="#e5e7eb" stroke="#0b0c10" stroke-width="1"/>
      <rect x="7" y="8" width="18" height="4" rx="2" fill="#78350f"/>
      <!-- Steam wisps -->
      <path d="M12 -2 Q9 -10 13 -16" fill="none" stroke="#f59e0b" stroke-opacity="0.55" stroke-width="1.6" stroke-linecap="round" class="steam1"/>
      <path d="M20 -4 Q23 -12 19 -18" fill="none" stroke="#e5e7eb" stroke-opacity="0.4" stroke-width="1.5" stroke-linecap="round" class="steam2"/>
    </g>

    <!-- Small Desk Plant (left side) -->
    <g transform="translate(106, 276)">
      <rect x="6" y="18" width="28" height="24" rx="4" fill="#9a3412" stroke="#0b0c10" stroke-width="1"/>
      <rect x="4" y="15" width="32" height="6" rx="2" fill="#c2410c"/>
      <path d="M20 15 Q4 4 8 -10 Q18 -2 20 15 Z" fill="#15803d"/>
      <path d="M20 15 Q36 2 32 -12 Q22 -2 20 15 Z" fill="#16a34a"/>
      <path d="M20 15 Q18 -4 20 -16 Q26 -4 20 15 Z" fill="#22c55e"/>
    </g>

    <!-- ═══ SLEEPING CAT (Breathing + Floating Zzz) ═══ -->
    <g>
      <!-- Cozy Cushion -->
      <ellipse cx="754" cy="316" rx="68" ry="16" fill="#27272a" stroke="#0b0c10" stroke-width="1.5"/>
      <ellipse cx="754" cy="312" rx="62" ry="11" fill="#3f3f46" fill-opacity="0.45"/>

      <!-- Breathing Cat Body -->
      <g class="cat-breathe">
        <!-- Curled tail -->
        <path d="M698 308 Q674 300 680 286 Q685 276 696 284" fill="none" stroke="#d97706" stroke-width="11" stroke-linecap="round"/>
        <!-- Body -->
        <ellipse cx="752" cy="296" rx="46" ry="22" fill="#f59e0b"/>
        <!-- Soft tabby stripes -->
        <path d="M736 277 Q740 288 734 294" stroke="#b45309" stroke-width="3.5" fill="none" stroke-linecap="round"/>
        <path d="M750 275 Q754 286 748 293" stroke="#b45309" stroke-width="3.5" fill="none" stroke-linecap="round"/>
        <path d="M764 277 Q768 287 762 293" stroke="#b45309" stroke-width="3.5" fill="none" stroke-linecap="round"/>
        <!-- Cream belly tuck -->
        <ellipse cx="754" cy="306" rx="28" ry="8" fill="#fef3c7" fill-opacity="0.72"/>
        <!-- Head -->
        <circle cx="792" cy="290" r="19" fill="#f59e0b"/>
        <!-- Ears -->
        <polygon points="778,278 776,261 790,273" fill="#f59e0b"/>
        <polygon points="780,275 779,266 787,273" fill="#fde68a"/>
        <polygon points="798,274 808,261 810,279" fill="#f59e0b"/>
        <polygon points="801,274 806,267 807,276" fill="#fde68a"/>
        <!-- Peaceful closed eyes -->
        <path d="M783 290 Q786 293 789 290" fill="none" stroke="#451a03" stroke-width="2" stroke-linecap="round"/>
        <path d="M796 290 Q799 293 802 290" fill="none" stroke="#451a03" stroke-width="2" stroke-linecap="round"/>
        <!-- Tiny nose -->
        <circle cx="793" cy="295" r="2" fill="#9a3412"/>
        <!-- Whiskers -->
        <line x1="774" y1="295" x2="783" y2="294" stroke="#78350f" stroke-width="1"/>
        <line x1="803" y1="294" x2="812" y2="295" stroke="#78350f" stroke-width="1"/>
      </g>

      <!-- Floating Zzz -->
      <text x="814" y="266" class="mono z1" font-size="11" font-weight="700" fill="#fbbf24">z</text>
      <text x="826" y="254" class="mono z2" font-size="13" font-weight="700" fill="#fbbf24">Z</text>
      <text x="840" y="242" class="mono z3" font-size="11" font-weight="700" fill="#fde68a">z</text>
    </g>

    <!-- ═══ BOTTOM STATUS BAR ═══ -->
    <rect x="0" y="392" width="960" height="48" fill="#090a0d" fill-opacity="0.92"/>
    <line x1="0" y1="392" x2="960" y2="392" stroke="#ffffff" stroke-opacity="0.08" stroke-width="1"/>
    <circle cx="32" cy="416" r="4" fill="#f59e0b" class="live-dot"/>
    <text x="46" y="421" class="sans" font-size="13" font-weight="600" fill="#f4f4f5">Priyanshu Raj</text>
    <text x="148" y="421" class="mono" font-size="11.5" fill="#71717a">@{html.escape(GITHUB_USER)}  ·  Code · Fiction · Legacy Digital</text>
    <text x="928" y="421" class="mono" font-size="10.5" fill="#71717a" text-anchor="end">Auto-updated · {html.escape(updated_label)}</text>
  </g>

  <!-- Crisp outer border -->
  <rect x="0.75" y="0.75" width="958.5" height="438.5" rx="19.25" fill="none" stroke="#ffffff" stroke-opacity="0.1" stroke-width="1.2"/>
</svg>
'''


def main() -> None:
    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)
    weather = get_weather()
    commits, langs = get_github_data()
    svg = render_svg(weather, commits, langs)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(
        f"Generated {OUTPUT_PATH} | weather={weather['temp']}C {weather['label']} "
        f"| commits={len(commits)} | langs={[l for l, _ in langs]}"
    )


if __name__ == "__main__":
    main()
