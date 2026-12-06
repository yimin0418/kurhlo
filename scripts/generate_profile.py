#!/usr/bin/env python3
"""Generate Apple HIG-aligned academic serif research profile header and static contribution chart using Python's stdlib.

The public GitHub contributions HTML is the only external data source. No token,
API credentials, third-party service, or Python dependency is needed. A parse or
network failure exits without replacing the existing SVGs.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from itertools import groupby
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


ACAD_SERIF = '"New York", "Iowan Old Style", "Palatino Linotype", Palatino, Baskerville, Georgia, "Times New Roman", serif'


class CalendarParser(HTMLParser):
    """Read GitHub's dated calendar cells and their contribution tooltips."""

    def __init__(self) -> None:
        super().__init__()
        self.days: dict[str, dict] = {}
        self.tooltip: str | None = None
        self.tooltip_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple]) -> None:
        attributes = dict(attrs)
        if tag == "td" and attributes.get("data-date"):
            cell_id = attributes.get("id")
            if not cell_id or "data-level" not in attributes:
                raise ValueError("A contribution cell is missing its ID or level")
            self.days[cell_id] = {
                "date": attributes["data-date"],
                "level": int(attributes["data-level"]),
            }
        if tag == "tool-tip" and attributes.get("for", "").startswith(
            "contribution-day-component-"
        ):
            self.tooltip = attributes["for"]
            self.tooltip_parts = []

    def handle_data(self, text: str) -> None:
        if self.tooltip:
            self.tooltip_parts.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag == "tool-tip" and self.tooltip:
            if self.tooltip in self.days:
                text = " ".join(self.tooltip_parts)
                count = re.search(r"\b([\d,]+)\s+contributions?\b", text, re.I)
                if count:
                    self.days[self.tooltip]["count"] = int(
                        count.group(1).replace(",", "")
                    )
                elif re.search(r"\bNo contributions\b", text, re.I):
                    self.days[self.tooltip]["count"] = 0
            self.tooltip = None
            self.tooltip_parts = []


def parse_calendar(html: str) -> list[dict]:
    parser = CalendarParser()
    parser.feed(html)
    days = sorted(parser.days.values(), key=lambda day: day["date"])
    if not 350 <= len(days) <= 378:
        raise ValueError(f"Expected a full yearly calendar, received {len(days)} days")
    for index, day in enumerate(days):
        current = date.fromisoformat(day["date"])
        if day.get("count") is None or day["count"] < 0:
            raise ValueError(f"Contribution count missing for {current}")
        if day["level"] not in range(5):
            raise ValueError(f"Invalid contribution level for {current}")
        if index and current != date.fromisoformat(days[index - 1]["date"]) + timedelta(days=1):
            raise ValueError("The contribution calendar contains missing or duplicate dates")
    return days


def fetch_calendar(username: str) -> str:
    url = f"https://github.com/users/{username}/contributions"
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; GitHubProfileVisuals/1.0)",
            "Accept": "text/html",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except (HTTPError, URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Could not fetch the contribution calendar")


def metadata(username: str, days: list[dict]) -> str:
    return escape(json.dumps({
        "username": username,
        "source": f"https://github.com/users/{username}/contributions",
        "first_date": days[0]["date"],
        "last_date": days[-1]["date"],
        "total": sum(day["count"] for day in days),
        "days": len(days),
    }, separators=(",", ":")))


def apple_tokens(dark: bool) -> dict[str, str]:
    """WCAG AA/AAA verified semantic color tokens for GitHub Dark (#0d1117) and Light (#ffffff)."""
    if dark:
        return {
            "canvas": "#0d1117",
            "surface": "#161b22",
            "ink": "#f5f5f7",        # 17.38:1 on #0d1117
            "secondary": "#d1d5db",  # 12.90:1 on #0d1117 (crisp regular serif body)
            "tertiary": "#8e8e93",   # 5.80:1 on #0d1117
            "accent": "#4fd1b5",     # 10.02:1 on #0d1117
            "orbit2": "#7dd3fc",
            "orbit3": "#c4b5fd",
            "halo_op": "0.18",
            "separator": "#2a2f37",
            "area_op": "0.14",
        }
    return {
        "canvas": "#ffffff",
        "surface": "#f5f5f7",
        "ink": "#1d1d1f",            # 16.83:1 on #ffffff
        "secondary": "#2c2c2e",      # 13.86:1 on #ffffff (crisp regular serif body)
        "tertiary": "#636366",       # 5.99:1 on #ffffff
        "accent": "#0d7a5f",         # 5.29:1 on #ffffff
        "orbit2": "#0284c7",
        "orbit3": "#7c3aed",
        "halo_op": "0.11",
        "separator": "#d2d2d7",
        "area_op": "0.10",
    }


def orbital_emblem(cx: float, cy: float, rx: float, ry: float, halo_r: float, t: dict[str, str]) -> str:
    c1, c2, c3, ink = t["accent"], t["orbit2"], t["orbit3"], t["ink"]
    return f'''  <g transform="translate({cx}, {cy})" aria-hidden="true">
    <circle r="{halo_r}" fill="url(#ga-glow)"/>
    <g class="animated">
      <g>
        <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="24s" repeatCount="indefinite"/>
        <ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{c1}" stroke-width="1.25" opacity=".82"/>
        <circle cx="{rx}" cy="0" r="2.0" fill="{c1}"/>
      </g>
      <g>
        <animateTransform attributeName="transform" type="rotate" from="60" to="420" dur="20s" repeatCount="indefinite"/>
        <ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{c2}" stroke-width="1.25" opacity=".76"/>
        <circle cx="-{rx}" cy="0" r="2.0" fill="{c2}"/>
      </g>
      <g>
        <animateTransform attributeName="transform" type="rotate" from="120" to="-240" dur="28s" repeatCount="indefinite"/>
        <ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{c3}" stroke-width="1.25" opacity=".70"/>
        <circle cx="0" cy="{ry}" r="1.85" fill="{c3}"/>
      </g>
    </g>
    <g class="still">
      <ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{c1}" stroke-width="1.25" opacity=".82"/>
      <ellipse rx="{rx}" ry="{ry}" transform="rotate(60)" fill="none" stroke="{c2}" stroke-width="1.25" opacity=".76"/>
      <ellipse rx="{rx}" ry="{ry}" transform="rotate(120)" fill="none" stroke="{c3}" stroke-width="1.25" opacity=".70"/>
    </g>
    <circle r="5.5" fill="{c1}" opacity=".2"/>
    <circle r="2.8" fill="{ink}"/>
  </g>'''


def header_banner(*, mobile: bool, dark: bool) -> str:
    t = apple_tokens(dark)
    width, height = (360, 236) if mobile else (720, 162)

    if mobile:
        emblem = orbital_emblem(322, 31, 26, 9.4, 34, t)
        body = f'''  <text x="1" y="38" class="serif" font-size="27" font-weight="700" letter-spacing="-0.2" fill="{t['ink']}">Yimin Wang</text>
{emblem}
  <g class="serif" font-size="13.5" fill="{t['secondary']}">
    <text x="1" y="74">I am a Computer Science undergraduate at</text>
    <text x="1" y="95">Shanghai University of Electric Power.</text>
    <text x="1" y="117">My research interests lie in Video Understanding</text>
    <text x="1" y="138">and Recursive Self-Improvement—studying how</text>
    <text x="1" y="159">multimodal systems perceive long-horizon</text>
    <text x="1" y="180">temporal dynamics and continually refine their</text>
    <text x="1" y="201">own reasoning. I also welcome collaborations</text>
    <text x="1" y="222">and research discussions.</text>
  </g>'''
    else:
        emblem = orbital_emblem(674, 39, 34, 12.2, 42, t)
        body = f'''  <text x="1" y="42" class="serif" font-size="32" font-weight="700" letter-spacing="-0.3" fill="{t['ink']}">Yimin Wang</text>
{emblem}
  <g class="serif" font-size="14.5" fill="{t['secondary']}">
    <text x="1" y="82">I am a Computer Science undergraduate at Shanghai University of Electric Power.</text>
    <text x="1" y="105">My research interests lie in Video Understanding and Recursive Self-Improvement—studying</text>
    <text x="1" y="128">how multimodal systems perceive long-horizon temporal dynamics and continually refine</text>
    <text x="1" y="151">their own reasoning. I also welcome collaborations and research discussions.</text>
  </g>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="hdr-title hdr-desc">
  <title id="hdr-title">Yimin Wang (@yimin0418)</title>
  <desc id="hdr-desc">I am a Computer Science undergraduate at Shanghai University of Electric Power. My research interests lie in Video Understanding and Recursive Self-Improvement—studying how multimodal systems perceive long-horizon temporal dynamics and continually refine their own reasoning. I also welcome collaborations and research discussions.</desc>
  <style>
    .serif {{ font-family: {ACAD_SERIF}; }}
    .serif-sc {{ font-family: {ACAD_SERIF}; font-variant: small-caps; }}
    .still {{ display: none; }}
    @media (prefers-reduced-motion: reduce) {{
      .animated {{ display: none; }}
      .still {{ display: inline; }}
    }}
  </style>
  <defs>
    <radialGradient id="ga-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0" stop-color="{t['accent']}" stop-opacity="{t['halo_op']}"/>
      <stop offset="1" stop-color="{t['orbit2']}" stop-opacity="0"/>
    </radialGradient>
  </defs>
{body}
</svg>
'''


def contact_bar(*, mobile: bool, dark: bool) -> str:
    t = apple_tokens(dark)
    width, height = (360, 28) if mobile else (720, 26)
    size = "13" if mobile else "13.5"
    y = "19" if mobile else "18"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="cnt-title">
  <title id="cnt-title">Email Yimin Wang at wyimin0418@gmail.com · GitHub @yimin0418</title>
  <style>
    .serif {{ font-family: {ACAD_SERIF}; }}
  </style>
  <text x="1" y="{y}" class="serif" font-size="{size}" fill="{t['tertiary']}">
    <tspan fill="{t['accent']}">wyimin0418@gmail.com</tspan>
    <tspan dx="6">·</tspan>
    <tspan dx="6" fill="{t['secondary']}">@yimin0418</tspan>
  </text>
</svg>
'''


def nice_half_step(total: int) -> int:
    for step in (5, 10, 20, 25, 50, 100, 150, 200, 250, 500, 1000, 2500):
        if 2 * step >= max(total, 1):
            return step
    return ((max(total, 1) + 999) // 1000) * 500


def activity_staircase(username: str, days: list[dict], *, mobile: bool, dark: bool) -> str:
    t = apple_tokens(dark)
    first, last = (date.fromisoformat(days[index]["date"]) for index in (0, -1))
    months = []
    for _, month_days in groupby(days, key=lambda day: day["date"][:7]):
        observed = list(month_days)
        months.append((date.fromisoformat(observed[-1]["date"]), sum(day["count"] for day in observed)))
    total = sum(count for _, count in months)
    peak_date, peak_count = max(months, key=lambda item: item[1])
    half_step = nice_half_step(total)
    ceiling = 2 * half_step

    width, height = (360, 148) if mobile else (720, 114)
    rule_right = 357 if mobile else 714
    left, right, top, bottom, axis_y = (2, 326, 74, 122, 141) if mobile else (236, 680, 24, 80, 101)
    tick_label_x = 357 if mobile else 714

    cumulative = 0
    path_commands = [f"M{left} {bottom}"]
    for end, count in months:
        cumulative += count
        x = left + (right - left) * (end - first).days / max((last - first).days, 1)
        y = bottom - (bottom - top) * cumulative / ceiling
        path_commands.append(f"H{x:.2f} V{y:.2f}")
    path = " ".join(path_commands)
    area_path = f"{path} V{bottom} H{left} Z"
    end_y = bottom - (bottom - top) * total / ceiling
    mid_y = (top + bottom) / 2
    midpoint = (first + (last - first) / 2).replace(day=1)
    mid_x = left + (right - left) * (midpoint - first).days / max((last - first).days, 1)

    if mobile:
        summary_block = f'''  <text x="1" y="26" class="serif-sc" fill="{t['tertiary']}" font-size="12" font-weight="600" letter-spacing="0.5">Public Contributions</text>
  <text x="1" y="55" class="serif" fill="{t['ink']}" font-size="27" font-weight="700">{total:,}<tspan dx="6" font-size="12.5" font-weight="400" fill="{t['tertiary']}">past 12 months · peak {peak_count} ({peak_date:%b})</tspan></text>'''
    else:
        summary_block = f'''  <text x="1" y="30" class="serif-sc" fill="{t['tertiary']}" font-size="12.5" font-weight="600" letter-spacing="0.6">Public Contributions</text>
  <text x="1" y="65" class="serif" fill="{t['ink']}" font-size="30" font-weight="700">{total:,}<tspan dx="7" font-size="13" font-weight="400" fill="{t['tertiary']}">past 12 months</tspan></text>
  <text x="1" y="87" class="serif" fill="{t['tertiary']}" font-size="12">Peak month: {peak_date:%b %Y} ({peak_count:,})</text>'''

    counts = "; ".join(f"{end:%B %Y}: {count}" for end, count in months)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="chart-title chart-desc">
  <title id="chart-title">Public contributions step chart: {total:,} in the past 12 months</title>
  <desc id="chart-desc">Step line chart for {escape(username)} showing cumulative public contributions on the vertical axis from 0 to {ceiling:,} across time on the horizontal axis from {first:%B %d, %Y} to {last:%B %d, %Y}. Total public contributions: {total:,}. Peak month: {peak_date:%B %Y} with {peak_count:,} contributions. Monthly breakdown: {counts}.</desc>
  <metadata>{metadata(username, days)}</metadata>
  <style>
    .serif {{ font-family: {ACAD_SERIF}; font-variant-numeric: tabular-nums lining-nums; }}
    .serif-sc {{ font-family: {ACAD_SERIF}; font-variant: small-caps; }}
    .line {{ fill: none; stroke-linecap: round; stroke-linejoin: round; }}
  </style>
  <defs>
    <linearGradient id="chart-area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{t['accent']}" stop-opacity="{t['area_op']}"/>
      <stop offset="1" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <line x1="1" x2="{rule_right}" y1="4" y2="4" stroke="{t['separator']}"/>
{summary_block}
  <g aria-hidden="true">
    <line x1="{left}" x2="{right}" y1="{top}" y2="{top}" stroke="{t['separator']}" stroke-dasharray="2 3" opacity=".75"/>
    <line x1="{left}" x2="{right}" y1="{mid_y:.1f}" y2="{mid_y:.1f}" stroke="{t['separator']}" stroke-dasharray="2 3" opacity=".75"/>
    <line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="{t['separator']}"/>
    <path d="{area_path}" fill="url(#chart-area)"/>
    <path class="line" d="{path}" stroke="{t['accent']}" stroke-width="1.85"/>
    <circle cx="{right}" cy="{end_y:.2f}" r="4.6" fill="{t['canvas']}"/>
    <circle cx="{right}" cy="{end_y:.2f}" r="3.1" fill="{t['accent']}"/>
    <line x1="{left}" x2="{left}" y1="{bottom}" y2="{bottom + 4}" stroke="{t['separator']}"/>
    <line x1="{mid_x:.2f}" x2="{mid_x:.2f}" y1="{bottom}" y2="{bottom + 4}" stroke="{t['separator']}"/>
    <line x1="{right}" x2="{right}" y1="{bottom}" y2="{bottom + 4}" stroke="{t['separator']}"/>
    <g class="serif" fill="{t['tertiary']}" font-size="11.5">
      <text x="{tick_label_x}" y="{top + 3.5}" text-anchor="end">{ceiling:,}</text>
      <text x="{tick_label_x}" y="{mid_y + 3.5:.1f}" text-anchor="end">{half_step:,}</text>
      <text x="{tick_label_x}" y="{bottom + 3.5}" text-anchor="end">0</text>
      <text x="{left}" y="{axis_y}">{first:%b %Y}</text>
      <text x="{mid_x:.2f}" y="{axis_y}" text-anchor="middle">{midpoint:%b %Y}</text>
      <text x="{right}" y="{axis_y}" text-anchor="end">{last:%b %Y}</text>
    </g>
  </g>
</svg>
'''


def main() -> None:
    argument_parser = argparse.ArgumentParser(description=__doc__)
    argument_parser.add_argument("--username", default="yimin0418")
    argument_parser.add_argument("--calendar-html", type=Path,
                                 help="Read a saved public calendar response instead of fetching it")
    argument_parser.add_argument("--output-dir", type=Path,
                                 default=Path(__file__).resolve().parents[1] / "assets")
    arguments = argument_parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", arguments.username):
        argument_parser.error("Invalid GitHub username")
    html = (arguments.calendar_html.read_text(encoding="utf-8")
            if arguments.calendar_html else fetch_calendar(arguments.username))
    days = parse_calendar(html)
    images = {
        "apple-header.svg": header_banner(mobile=False, dark=False),
        "apple-header-dark.svg": header_banner(mobile=False, dark=True),
        "apple-header-mobile.svg": header_banner(mobile=True, dark=False),
        "apple-header-mobile-dark.svg": header_banner(mobile=True, dark=True),
        "apple-contact.svg": contact_bar(mobile=False, dark=False),
        "apple-contact-dark.svg": contact_bar(mobile=False, dark=True),
        "apple-contact-mobile.svg": contact_bar(mobile=True, dark=False),
        "apple-contact-mobile-dark.svg": contact_bar(mobile=True, dark=True),
        "apple-chart.svg": activity_staircase(arguments.username, days, mobile=False, dark=False),
        "apple-chart-dark.svg": activity_staircase(arguments.username, days, mobile=False, dark=True),
        "apple-chart-mobile.svg": activity_staircase(arguments.username, days, mobile=True, dark=False),
        "apple-chart-mobile-dark.svg": activity_staircase(arguments.username, days, mobile=True, dark=True),
    }
    for svg in images.values():
        ET.fromstring(svg)
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    for name, svg in images.items():
        target = arguments.output_dir / name
        temporary = target.with_suffix(".svg.tmp")
        temporary.write_text(svg, encoding="utf-8")
        temporary.replace(target)
    print(json.dumps({
        "username": arguments.username,
        "total": sum(day["count"] for day in days),
        "days": len(days),
        "first_date": days[0]["date"],
        "last_date": days[-1]["date"],
        "files": [str(arguments.output_dir / name) for name in images],
    }))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, HTTPError, URLError, TimeoutError) as error:
        print(f"Profile visuals were not updated: {error}", file=sys.stderr)
        raise SystemExit(1)
