#!/usr/bin/env python3
"""Static, zero-ad programmatic SEO & interactive converter generator for jozapps.com.

Outputs 3,000+ lightweight (<20 KB) HTML pages across Workshop/Unit Conversions,
Baking Weight <-> Volume, Offline Travel Cheat-Sheets, and localized DE/ES/PT/FR
clusters into --out (default: ./dist), strictly preserving /v1/latest on deploy.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import shutil
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Iterable

DOMAIN = "https://jozapps.com"
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
PLAY_BASE = "https://play.google.com/store/apps/details?id=com.jozapps.MetricConverter"
NUMBERTWIST_PLAY_URL = "https://play.google.com/store/apps/details?id=com.jozapps.NumberTwist"
US_CUP_ML = 236.5882365
MM_PER_INCH = 25.4


def play_url(campaign: str) -> str:
    return (
        f"{PLAY_BASE}&referrer=utm_source%3Djozapps_seo%26utm_medium%3Dweb%26utm_campaign%3D"
        f"{html.escape(campaign, quote=True)}"
    )


# Exact wrench catalog from app/.../WrenchSizeSuggester.kt
SAE_WRENCHES: list[tuple[str, float]] = [
    ('1/8"', 0.125 * MM_PER_INCH),
    ('5/32"', (5 / 32) * MM_PER_INCH),
    ('3/16"', 0.1875 * MM_PER_INCH),
    ('7/32"', (7 / 32) * MM_PER_INCH),
    ('1/4"', 0.25 * MM_PER_INCH),
    ('9/32"', (9 / 32) * MM_PER_INCH),
    ('5/16"', 0.3125 * MM_PER_INCH),
    ('11/32"', (11 / 32) * MM_PER_INCH),
    ('3/8"', 0.375 * MM_PER_INCH),
    ('7/16"', 0.4375 * MM_PER_INCH),
    ('1/2"', 0.5 * MM_PER_INCH),
    ('9/16"', 0.5625 * MM_PER_INCH),
    ('19/32"', (19 / 32) * MM_PER_INCH),
    ('5/8"', 0.625 * MM_PER_INCH),
    ('11/16"', 0.6875 * MM_PER_INCH),
    ('3/4"', 0.75 * MM_PER_INCH),
    ('25/32"', (25 / 32) * MM_PER_INCH),
    ('13/16"', 0.8125 * MM_PER_INCH),
    ('7/8"', 0.875 * MM_PER_INCH),
    ('15/16"', 0.9375 * MM_PER_INCH),
    ('1"', 1.0 * MM_PER_INCH),
    ('1-1/16"', 1.0625 * MM_PER_INCH),
    ('1-1/8"', 1.125 * MM_PER_INCH),
    ('1-3/16"', 1.1875 * MM_PER_INCH),
    ('1-1/4"', 1.25 * MM_PER_INCH),
    ('1-3/8"', 1.375 * MM_PER_INCH),
    ('1-1/2"', 1.5 * MM_PER_INCH),
]

METRIC_WRENCH_VALUES: list[float] = (
    [4.0, 4.5, 5.0, 5.5]
    + [float(x) for x in range(6, 29)]
    + [29.0, 30.0, 32.0, 34.0, 36.0, 38.0]
)


def nearest_sae_wrench(mm: float) -> tuple[str, str, float] | None:
    if mm < 3.0 or mm > 39.0:
        return None
    best_label = None
    best_mm = 0.0
    best_abs = 999.0
    for lbl, w_mm in SAE_WRENCHES:
        d = abs(w_mm - mm)
        if d < best_abs:
            best_abs = d
            best_label = lbl
            best_mm = w_mm
    if best_label is None or best_abs > 0.65:
        return None
    diff = best_mm - mm
    if abs(diff) <= 0.08:
        fit = "Exact fit"
    elif diff > 0:
        fit = "Slightly loose"
    else:
        fit = "Tight / may not fit"
    return best_label, fit, diff


def nearest_metric_wrench(inches: float) -> tuple[str, str, float] | None:
    mm = inches * MM_PER_INCH
    if mm < 3.0 or mm > 39.0:
        return None
    best_mm = min(METRIC_WRENCH_VALUES, key=lambda w: abs(w - mm))
    diff = best_mm - mm
    if abs(diff) > 0.65:
        return None
    lbl = f"{int(best_mm)} mm" if best_mm.is_integer() else f"{best_mm} mm"
    if abs(diff) <= 0.08:
        fit = "Exact fit"
    elif diff > 0:
        fit = "Slightly loose"
    else:
        fit = "Tight / may not fit"
    return lbl, fit, diff


def format_mixed_fraction(value: float, max_den: int = 64) -> str:
    whole = math.floor(value)
    rem = value - whole
    num = round(rem * max_den)
    if num >= max_den:
        whole += 1
        num = 0
    if num == 0:
        return str(whole)
    g = math.gcd(num, max_den)
    r_num = num // g
    r_den = max_den // g
    if whole > 0:
        return f"{whole} {r_num}/{r_den}"
    return f"{r_num}/{r_den}"


def format_num(v: float, decimals: int = 4) -> str:
    if abs(v - round(v)) < 1e-9:
        return f"{round(v):,}"
    s = f"{v:,.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


# Exact baking densities from BakingIngredientCatalog.kt
INGREDIENTS: list[dict] = [
    {"slug": "ap-flour", "name": "All-Purpose Flour", "g_per_cup": 120.0},
    {"slug": "bread-flour", "name": "Bread Flour", "g_per_cup": 127.0},
    {"slug": "whole-wheat-flour", "name": "Whole Wheat Flour", "g_per_cup": 113.0},
    {"slug": "granulated-sugar", "name": "Granulated Sugar", "g_per_cup": 200.0},
    {"slug": "brown-sugar", "name": "Brown Sugar (Packed)", "g_per_cup": 213.0},
    {"slug": "powdered-sugar", "name": "Powdered Sugar", "g_per_cup": 120.0},
    {"slug": "butter", "name": "Butter", "g_per_cup": 227.0},
    {"slug": "water", "name": "Water", "g_per_cup": 236.6},
    {"slug": "milk", "name": "Whole Milk", "g_per_cup": 244.0},
    {"slug": "heavy-cream", "name": "Heavy Cream", "g_per_cup": 238.0},
    {"slug": "oil", "name": "Olive / Vegetable Oil", "g_per_cup": 218.0},
    {"slug": "honey", "name": "Honey / Maple Syrup", "g_per_cup": 340.0},
    {"slug": "oats", "name": "Rolled Oats", "g_per_cup": 90.0},
    {"slug": "cocoa", "name": "Cocoa Powder", "g_per_cup": 85.0},
    {"slug": "salt", "name": "Table Salt", "g_per_cup": 292.0},
    {"slug": "baking-powder", "name": "Baking Powder", "g_per_cup": 230.0},
]

# Offline baseline EUR rates aligned with /v1/latest so travel pages render helpful numbers before live /v1/latest hydration
EUR_RATES: dict[str, tuple[str, float]] = {
    "USD": ("US Dollar", 1.08),
    "EUR": ("Euro", 1.00),
    "JPY": ("Japanese Yen", 162.5),
    "GBP": ("British Pound", 0.85),
    "THB": ("Thai Baht", 37.2),
    "CAD": ("Canadian Dollar", 1.52),
    "AUD": ("Australian Dollar", 1.65),
    "MXN": ("Mexican Peso", 21.4),
    "CHF": ("Swiss Franc", 0.94),
    "KRW": ("South Korean Won", 1510.0),
    "TWD": ("New Taiwan Dollar", 34.8),
    "SGD": ("Singapore Dollar", 1.44),
    "INR": ("Indian Rupee", 91.5),
    "VND": ("Vietnamese Dong", 27400.0),
    "BRL": ("Brazilian Real", 6.25),
    "TRY": ("Turkish Lira", 37.8),
    "PLN": ("Polish Zloty", 4.30),
    "SEK": ("Swedish Krona", 11.45),
    "NZD": ("New Zealand Dollar", 1.82),
    "HKD": ("Hong Kong Dollar", 8.40),
}

TRAVEL_PAIRS: list[tuple[str, str]] = [
    ("USD", "JPY"), ("JPY", "USD"),
    ("USD", "EUR"), ("EUR", "USD"),
    ("USD", "THB"), ("THB", "USD"),
    ("USD", "GBP"), ("GBP", "USD"),
    ("USD", "MXN"), ("MXN", "USD"),
    ("USD", "CAD"), ("CAD", "USD"),
    ("USD", "AUD"), ("AUD", "USD"),
    ("USD", "KRW"), ("KRW", "USD"),
    ("USD", "CHF"), ("CHF", "USD"),
    ("USD", "TWD"), ("TWD", "USD"),
    ("USD", "SGD"), ("SGD", "USD"),
    ("USD", "INR"), ("INR", "USD"),
    ("USD", "VND"), ("VND", "USD"),
    ("USD", "BRL"), ("BRL", "USD"),
    ("USD", "TRY"), ("TRY", "USD"),
    ("USD", "PLN"), ("PLN", "USD"),
    ("EUR", "GBP"), ("GBP", "EUR"),
    ("EUR", "JPY"), ("JPY", "EUR"),
    ("EUR", "CHF"), ("CHF", "EUR"),
    ("EUR", "THB"), ("THB", "EUR"),
    ("EUR", "CAD"), ("CAD", "EUR"),
    ("EUR", "AUD"), ("AUD", "EUR"),
    ("EUR", "PLN"), ("PLN", "EUR"),
    ("EUR", "SEK"), ("SEK", "EUR"),
    ("EUR", "TRY"), ("TRY", "EUR"),
    ("GBP", "JPY"), ("JPY", "GBP"),
    ("GBP", "THB"), ("THB", "GBP"),
    ("AUD", "JPY"), ("JPY", "AUD"),
    ("AUD", "THB"), ("THB", "AUD"),
    ("CAD", "MXN"), ("MXN", "CAD"),
]

SHARED_CSS = """/* Zero-ad Material 3 style sheet for jozapps.com — Modern Web Guidance dark-mode & responsive-table patterns */
:root {
  --bg-light: #f6f8fc;
  --surface-light: #ffffff;
  --pill-light: #e8eef9;
  --text-light: #111827;
  --muted-light: #4b5563;
  --border-light: #dde3ee;
  --accent-light: #1d4ed8;
  --on-accent-light: #ffffff;
  --banner-light: #eef4ff;

  --bg-dark: #0f141d;
  --surface-dark: #181e2b;
  --pill-dark: #1f293d;
  --text-dark: #f3f6fc;
  --muted-dark: #a6b2c6;
  --border-dark: #2a3448;
  --accent-dark: #93c5fd;
  --on-accent-dark: #0b1629;
  --banner-dark: #17233a;

  --bg: var(--bg-light);
  --surface: var(--surface-light);
  --pill: var(--pill-light);
  --text: var(--text-light);
  --muted: var(--muted-light);
  --border: var(--border-light);
  --accent: var(--accent-light);
  --on-accent: var(--on-accent-light);
  --banner: var(--banner-light);

  color-scheme: light dark;
  accent-color: var(--accent);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: var(--bg-dark);
    --surface: var(--surface-dark);
    --pill: var(--pill-dark);
    --text: var(--text-dark);
    --muted: var(--muted-dark);
    --border: var(--border-dark);
    --accent: var(--accent-dark);
    --on-accent: var(--on-accent-dark);
    --banner: var(--banner-dark);
  }
}
@supports (color: light-dark(white, black)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
    --surface: light-dark(var(--surface-light), var(--surface-dark));
    --pill: light-dark(var(--pill-light), var(--pill-dark));
    --text: light-dark(var(--text-light), var(--text-dark));
    --muted: light-dark(var(--muted-light), var(--muted-dark));
    --border: light-dark(var(--border-light), var(--border-dark));
    --accent: light-dark(var(--accent-light), var(--accent-dark));
    --on-accent: light-dark(var(--on-accent-light), var(--on-accent-dark));
    --banner: light-dark(var(--banner-light), var(--banner-dark));
  }
}
*, *::before, *::after { box-sizing: border-box; }
html { font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.5; background: var(--bg); color: var(--text); }
body { margin: 0; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 920px; margin: 0 auto; padding: 1rem 1rem 3rem; }
header.top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; padding: .75rem 0 1.25rem; border-bottom: 1px solid var(--border); margin-bottom: 1.25rem; }
.brand { font-weight: 700; font-size: 1.05rem; color: var(--text); display: inline-flex; align-items: center; gap: .5rem; }
.brand-badge { display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 8px; background: var(--accent); color: var(--on-accent); font-size: .9rem; font-weight: 800; }
nav.nav-links { display: flex; flex-wrap: wrap; gap: .6rem; font-size: .92rem; }
nav.nav-links a { padding: .35rem .65rem; border-radius: 999px; background: var(--pill); color: var(--text); font-weight: 500; }
nav.nav-links a[aria-current="page"] { background: var(--accent); color: var(--on-accent); }
.crumb { font-size: .85rem; color: var(--muted); margin: 0 0 .5rem; }
h1 { font-size: clamp(1.45rem, 3vw, 2rem); line-height: 1.2; margin: 0 0 .5rem; }
h2 { font-size: 1.15rem; margin: 1.5rem 0 .65rem; }
.lead { color: var(--muted); margin: 0 0 1.1rem; }
.hero-card { background: var(--surface); border: 1px solid var(--border); border-radius: 20px; padding: 1.15rem; margin-bottom: 1rem; }
.calc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .85rem; align-items: end; }
.field label { display: block; font-size: .82rem; font-weight: 600; color: var(--muted); margin-bottom: .3rem; }
.field input, .field select { width: 100%; font: inherit; font-variant-numeric: tabular-nums; padding: .65rem .75rem; border-radius: 12px; border: 1px solid var(--border); background: var(--bg); color: var(--text); font-size: 1.05rem; font-weight: 600; }
.result-line { font-size: clamp(1.35rem, 3vw, 1.8rem); font-weight: 800; font-variant-numeric: tabular-nums; margin: .25rem 0; }
.chip-row { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: .75rem; }
.chip { display: inline-block; padding: .35rem .7rem; border-radius: 999px; background: var(--pill); font-size: .85rem; font-weight: 600; }
.btn { display: inline-flex; align-items: center; gap: .4rem; border: 0; border-radius: 999px; padding: .55rem 1rem; font: inherit; font-weight: 600; cursor: pointer; background: var(--accent); color: var(--on-accent); text-decoration: none; }
.btn:hover { text-decoration: none; opacity: .94; }
.btn-ghost { background: var(--pill); color: var(--text); }
.app-banner { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; background: var(--banner); border: 1px solid var(--border); border-radius: 16px; padding: .9rem 1.1rem; margin: 1.1rem 0; }
.app-banner strong { display: block; font-size: .98rem; }
.app-banner span { font-size: .88rem; color: var(--muted); }
.table-wrapper { overflow: auto; max-inline-size: 100%; max-block-size: 460px; border: 1px solid var(--border); border-radius: 14px; background: var(--surface); container-type: inline-size; }
table { width: 100%; border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: .65rem .85rem; border-bottom: 1px solid var(--border); white-space: nowrap; }
thead th { position: sticky; inset-block-start: 0; z-index: 1; background: var(--pill); font-size: .82rem; text-transform: uppercase; letter-spacing: .03em; color: var(--muted); }
tbody tr:last-child td { border-bottom: 0; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: .75rem; margin: .75rem 0; }
.card-link { display: block; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: .85rem; color: var(--text); }
.card-link strong { display: block; color: var(--accent); margin-bottom: .15rem; }
.faq-item { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: .85rem 1rem; margin-bottom: .6rem; }
.faq-item h3 { margin: 0 0 .35rem; font-size: 1rem; }
.faq-item p { margin: 0; color: var(--muted); font-size: .93rem; }
footer { margin-top: 2.25rem; padding-top: 1rem; border-top: 1px solid var(--border); font-size: .85rem; color: var(--muted); display: flex; flex-wrap: wrap; justify-content: space-between; gap: .75rem; }
"""

SHARED_JS = """(function(){
  function fmt(n){
    if(!Number.isFinite(n)) return '—';
    var a=Math.abs(n);
    var d=a>=1000?2:a>=10?3:a>=0.1?4:6;
    return Number(n.toFixed(d)).toLocaleString(undefined,{maximumFractionDigits:d});
  }
  function wireLinearCalc(){
    var root=document.querySelector('[data-calc="linear"]');
    if(!root) return;
    var src=root.querySelector('[data-role="src"]');
    var dst=root.querySelector('[data-role="dst"]');
    var factor=parseFloat(root.dataset.factor||'1');
    var mode=root.dataset.mode||'mul';
    function toDst(v){
      if(mode==='c2f') return v*9/5+32;
      if(mode==='f2c') return (v-32)*5/9;
      return v*factor;
    }
    function toSrc(v){
      if(mode==='c2f') return (v-32)*5/9;
      if(mode==='f2c') return v*9/5+32;
      return v/factor;
    }
    if(src&&dst){
      src.addEventListener('input',function(){ var v=parseFloat(src.value); dst.value=Number.isFinite(v)?fmt(toDst(v)).replace(/,/g,''):''; });
      dst.addEventListener('input',function(){ var v=parseFloat(dst.value); src.value=Number.isFinite(v)?fmt(toSrc(v)).replace(/,/g,''):''; });
    }
  }
  function wireBakingCalc(){
    var root=document.querySelector('[data-calc="baking"]');
    if(!root) return;
    var gramsEl=root.querySelector('[data-role="grams"]');
    var cupsEl=root.querySelector('[data-role="cups"]');
    var gPerCup=parseFloat(root.dataset.gpercup||'120');
    if(!gramsEl||!cupsEl) return;
    gramsEl.addEventListener('input',function(){ var g=parseFloat(gramsEl.value); cupsEl.value=Number.isFinite(g)?fmt(g/gPerCup).replace(/,/g,''):''; });
    cupsEl.addEventListener('input',function(){ var c=parseFloat(cupsEl.value); gramsEl.value=Number.isFinite(c)?fmt(c*gPerCup).replace(/,/g,''):''; });
  }
  function wireTravelFx(){
    var root=document.querySelector('[data-calc="travel"]');
    if(!root) return;
    var from=root.dataset.from, to=root.dataset.to;
    var rateEl=root.querySelector('[data-role="live-rate"]');
    var src=root.querySelector('[data-role="src"]');
    var dst=root.querySelector('[data-role="dst"]');
    var curRate=parseFloat(root.dataset.rate||'1');
    function applyRate(r,label){
      curRate=r;
      if(rateEl&&label) rateEl.textContent='1 '+from+' = '+fmt(r)+' '+to+' ('+label+')';
      root.querySelectorAll('[data-denom]').forEach(function(cell){
        var amt=parseFloat(cell.dataset.denom);
        cell.textContent=fmt(amt*r)+' '+to;
      });
      if(src&&dst){
        var v=parseFloat(src.value);
        if(Number.isFinite(v)) dst.value=fmt(v*r).replace(/,/g,'');
      }
    }
    if(src&&dst){
      src.addEventListener('input',function(){ var v=parseFloat(src.value); dst.value=Number.isFinite(v)?fmt(v*curRate).replace(/,/g,''):''; });
      dst.addEventListener('input',function(){ var v=parseFloat(dst.value); src.value=Number.isFinite(v)?fmt(v/curRate).replace(/,/g,''):''; });
    }
    fetch('/v1/latest').then(function(res){return res.ok?res.json():null;}).then(function(data){
      if(!data||!data.rates) return;
      var rf=from==='EUR'?1:data.rates[from];
      var rt=to==='EUR'?1:data.rates[to];
      if(rf&&rt){ applyRate(rt/rf,'Live Fixer '+data.date); }
    }).catch(function(){});
  }
  function wireCopy(){
    document.querySelectorAll('[data-copy]').forEach(function(btn){
      btn.addEventListener('click',function(){
        var text=btn.getAttribute('data-copy');
        if(navigator.clipboard&&text){
          navigator.clipboard.writeText(text).then(function(){
            var prev=btn.textContent;
            btn.textContent='Copied';
            setTimeout(function(){btn.textContent=prev;},1400);
          }).catch(function(){});
        }
      });
    });
  }
  wireLinearCalc(); wireBakingCalc(); wireTravelFx(); wireCopy();
})();
"""


@dataclass
class PageRecord:
    rel_path: str  # e.g. "convert/14-mm-to-inches-fraction/index.html"
    cluster: str   # "convert" | "baking" | "travel" | "locales"

    @property
    def canonical_url(self) -> str:
        if self.rel_path == "index.html":
            return f"{DOMAIN}/"
        if self.rel_path.endswith("/index.html"):
            return f"{DOMAIN}/{self.rel_path[:-10]}"
        return f"{DOMAIN}/{self.rel_path}"


class SiteBuilder:
    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir
        self.pages: list[PageRecord] = []

    def write(self, rel_path: str, content: str | bytes) -> None:
        assert not rel_path.startswith("v1/") and rel_path != "v1", f"Refusing to touch protected path {rel_path}"
        target = self.out_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")

    def render_page(
        self,
        rel_path: str,
        cluster: str,
        title: str,
        description: str,
        body_html: str,
        active_nav: str = "",
        lang: str = "en-US",
        json_ld: list[dict] | None = None,
        hreflang_links: list[tuple[str, str]] | None = None,
        campaign: str = "general",
        cta_title: str = "Need this offline on Android?",
        cta_sub: str = "Get Unit & Currency Converter (~5 MB, 4.8★, works anywhere — no internet needed)",
        cta_btn: str = "Get Free App",
        cta_url: str | None = None,
        show_cta: bool = True,
    ) -> None:
        rec = PageRecord(rel_path=rel_path, cluster=cluster)
        self.pages.append(rec)

        ld_tags = ""
        if json_ld:
            ld_tags = "\n".join(
                f'<script type="application/ld+json">{json.dumps(item, ensure_ascii=False)}</script>'
                for item in json_ld
            )
        href_tags = ""
        if hreflang_links:
            href_tags = "\n".join(
                f'<link rel="alternate" hreflang="{html.escape(l)}" href="{html.escape(u)}">'
                for l, u in hreflang_links
            )

        def nav_attr(key: str) -> str:
            return ' aria-current="page"' if active_nav == key else ""

        cta_block = ""
        if show_cta:
            cta_href = html.escape(cta_url, quote=True) if cta_url else play_url(campaign)
            cta_block = f"""
<aside class="app-banner" aria-label="Android app">
  <div>
    <strong>{html.escape(cta_title)}</strong>
    <span>{html.escape(cta_sub)}</span>
  </div>
  <a class="btn" href="{cta_href}" rel="noopener">{html.escape(cta_btn)}</a>
</aside>"""

        doc = f"""<!DOCTYPE html>
<html lang="{html.escape(lang)}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light dark">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{html.escape(rec.canonical_url)}">
{href_tags}
<link rel="stylesheet" href="/assets/style.css">
{ld_tags}
</head>
<body>
<div class="wrap">
<header class="top">
  <a class="brand" href="/"><span class="brand-badge" aria-hidden="true">J</span>jozapps.com</a>
  <nav class="nav-links" aria-label="Main navigation">
    <a href="/convert/"{nav_attr("convert")}>Converter</a>
    <a href="/baking/"{nav_attr("baking")}>Baking</a>
    <a href="/travel/"{nav_attr("travel")}>Travel FX</a>
    <a href="/charts/"{nav_attr("charts")}>Charts</a>
    <a href="/numbertwist/"{nav_attr("numbertwist")}>Number Twist</a>
  </nav>
</header>
<main>
{body_html}{cta_block}
</main>
<footer>
  <span>© {date.today().year} jozapps.com — Ad-free Android apps &amp; utilities</span>
  <span><a href="/privacy/">Privacy &amp; Terms</a> · <a href="/numbertwist/#privacypolicy">Number Twist Privacy</a> · <a href="mailto:support@jozapps.com">support@jozapps.com</a></span>
</footer>
</div>
<script defer src="/assets/app.js"></script>
</body>
</html>
"""
        self.write(rel_path, doc)

    def build_all(self) -> None:
        self.write("CNAME", "jozapps.com\n")
        self.write(".nojekyll", "")
        self.write("assets/style.css", SHARED_CSS)
        self.write("assets/app.js", SHARED_JS)

        self._build_home_and_privacy()
        self._build_charts_cluster()
        self._build_mm_and_inch_cluster()
        self._build_linear_clusters()
        self._build_baking_cluster()
        self._build_travel_cluster()
        self._build_localized_clusters()
        self._copy_static_apps()
        self._write_sitemaps_and_robots()

    def _build_home_and_privacy(self) -> None:
        home_body = f"""<h1>jozapps.com</h1>
<p class="lead">Fast, free, ad-free Android apps and utilities by Jordan Jozwiak.</p>
<h2>Apps</h2>
<div class="cards">
  <div class="card-link">
    <strong>Unit &amp; Currency Converter</strong>
    <p>Simple app for converting common units in the Metric and English systems of measurement. Choose the unit type, enter a quantity, select the units, and presto!</p>
    <div class="chip-row">
      <a class="btn" href="{play_url("home")}" rel="noopener">Get on Google Play</a>
      <a class="chip" href="/convert/">Web Converter</a>
      <a class="chip" href="/baking/">Baking</a>
      <a class="chip" href="/travel/">Travel FX</a>
      <a class="chip" href="/charts/">Charts</a>
    </div>
  </div>
  <div class="card-link">
    <strong>Number Twist</strong>
    <p>Fast, ad-free mental math puzzle game featuring Classic, Gutsy, Untimed Zen, and Daily Twist modes.</p>
    <div class="chip-row">
      <a class="btn" href="/numbertwist/daily/">Play Daily Twist</a>
      <a class="chip" href="{html.escape(NUMBERTWIST_PLAY_URL, quote=True)}" rel="noopener">Get on Google Play</a>
      <a class="chip" href="/numbertwist/">App &amp; Privacy Page</a>
      <a class="chip" href="/numbertwist/#privacypolicy">Privacy Policy</a>
    </div>
  </div>
</div>
<h2>User Reviews</h2>
<div class="cards">
  <div class="card-link"><strong>★★★★★</strong>"I use this daily and it hasn't failed me yet." (<a href="https://play.google.com/store/apps/details?id=com.jozapps.MetricConverter&amp;reviewId=17543553355018552867" rel="noopener">Full Review</a>)</div>
  <div class="card-link"><strong>★★★★★</strong>"By far the most complete and easy to use converter." (<a href="https://play.google.com/store/apps/details?id=com.jozapps.MetricConverter&amp;reviewId=10864128276848380156" rel="noopener">Full Review</a>)</div>
  <div class="card-link"><strong>★★★★★</strong>"Very easy to use, responds very quickly" (<a href="https://play.google.com/store/apps/details?id=com.jozapps.MetricConverter&amp;reviewId=04999477731577989697" rel="noopener">Full Review</a>)</div>
  <div class="card-link"><strong>★★★★★</strong>"Accurate and useful." (<a href="https://play.google.com/store/apps/details?id=com.jozapps.MetricConverter&amp;reviewId=14979534381353437290" rel="noopener">Full Review</a>)</div>
</div>
<section id="privacy-policy" class="hero-card">
  <h2>Privacy Policy</h2>
  <p>TERMS OF SERVICE: This application reserves the right to anonymously track and report a user's activity (limited to pageviews and conversion types — never raw selected text or personal information) for the purpose of app improvement through Google Analytics / Firebase Analytics. The developer is not liable for any damages due to imprecision or inaccuracy of any conversions.</p>
  <p><a href="/privacy/">Unit Converter Privacy &amp; Terms</a> · <a href="/numbertwist/#privacypolicy">Number Twist Privacy Policy</a> · <a href="mailto:support@jozapps.com">support@jozapps.com</a></p>
</section>"""
        self.render_page(
            "index.html",
            "convert",
            "jozapps.com — Ad-Free Android Apps & Utilities",
            "Ad-free Android apps by Jordan Jozwiak: Unit & Currency Converter and Number Twist, plus fast offline-friendly web converters.",
            home_body,
            json_ld=[{
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": "jozapps.com",
                "url": f"{DOMAIN}/",
            }],
            show_cta=False,
        )

        privacy_body = """<p class="crumb"><a href="/">Home</a> / Privacy &amp; Terms</p>
<h1>Privacy Policy &amp; Terms of Service</h1>
<section class="hero-card">
  <p>TERMS OF SERVICE: This application and site reserve the right to anonymously log aggregated usage metrics (limited to screen/page views, feature interactions, and conversion categories — never raw selected text or personal information) for the purpose of product improvement through Google Analytics / Firebase Analytics. The developer is not liable for any damages due to imprecision or inaccuracy of any conversions.</p>
  <p>Looking for the <a href="/numbertwist/#privacypolicy">Number Twist Privacy Policy</a>?</p>
  <p>Contact: <a href="mailto:support@jozapps.com">support@jozapps.com</a></p>
</section>"""
        self.render_page(
            "privacy/index.html",
            "convert",
            "Privacy Policy & Terms of Service — Unit Converter | jozapps.com",
            "Privacy Policy and Terms of Service for Unit & Currency Converter on Android and jozapps.com.",
            privacy_body,
        )

        numbertwist_body = """<p class="crumb"><a href="/">jozapps.com</a> / Number Twist</p>
<h1>Number Twist</h1>
<p class="lead">Fast, ad-free mental math puzzle game for Android (<code>com.jozapps.NumberTwist</code>) featuring Classic, Gutsy, Untimed Zen, and Daily Twist modes.</p>
<div class="chip-row">
  <a class="btn" href="/numbertwist/daily/">Play Today's Daily Twist</a>
  <a class="chip" href="#privacypolicy">Privacy Policy</a>
</div>
<section id="privacypolicy" class="hero-card">
  <h2>Privacy Policy</h2>
  <p class="lead">Effective date: December 16, 2026 · App: <strong>Number Twist</strong> (<code>com.jozapps.NumberTwist</code>) · Developer: <strong>jozapps.com</strong></p>
  <p><strong>Overview:</strong> Number Twist is a free, ad-free mental math puzzle game. The developer does not collect personal information directly, displays no third-party advertisements, and does not sell user data.</p>
  <p><strong>On-Device Storage:</strong> Game progress, high scores, Daily Twist streaks, unlocked achievements, and app preferences (theme, sound, haptics, and solver hints) are stored locally on your device and may be backed up by Android's standard OS Auto Backup.</p>
  <p><strong>Anonymous Analytics (Firebase Analytics / Google Analytics for Firebase):</strong> The app logs aggregated, non-personal gameplay and UI events (such as screen views, selected game modes, difficulty, level progress, hint usage, and settings changes) solely to understand feature usage and improve gameplay. Advertising ID (<code>AD_ID</code>) collection and ad personalization signals are disabled.</p>
  <p><strong>Crash Diagnostics (Firebase Crashlytics):</strong> If the app encounters an error or crash, Firebase Crashlytics collects crash stack traces, basic device/OS diagnostics, and non-personal gameplay state keys (screen, game mode, difficulty, level, and player rank) solely to diagnose and fix bugs.</p>
  <p><strong>Google Play Games Services (Optional):</strong> You may optionally sign in with Google Play Games Services for leaderboards and achievements. That optional integration is provided by Google and governed by Google's Privacy Policy; all puzzle modes remain playable offline without signing in.</p>
  <p><strong>Data Deletion &amp; Contact:</strong> You can delete all locally stored game data anytime via Android Settings → Apps → Number Twist → Storage → Clear storage, and manage Play Games profile data in Google Play Games settings. For privacy questions, contact <a href="mailto:support@jozapps.com">support@jozapps.com</a>.</p>
</section>"""
        self.render_page(
            "numbertwist/index.html",
            "convert",
            "Number Twist — Mental Math Puzzle Game & Privacy Policy | jozapps.com",
            "Official page and Privacy Policy for Number Twist (com.jozapps.NumberTwist) on Android.",
            numbertwist_body,
            active_nav="numbertwist",
            cta_title="Play Number Twist on Android",
            cta_sub="Free, ad-free mental math puzzle game — Classic, Gutsy, Untimed Zen & Daily Twist.",
            cta_btn="Get Number Twist",
            cta_url=NUMBERTWIST_PLAY_URL,
        )

    def _build_charts_cluster(self) -> None:
        rows = []
        for mm in range(4, 33):
            inches = mm / MM_PER_INCH
            frac = format_mixed_fraction(inches)
            w = nearest_sae_wrench(float(mm))
            w_str = f"{w[0]} ({w[1]})" if w else "—"
            rows.append(
                f'<tr><td><a href="/convert/{mm}-mm-to-inches-fraction/">{mm} mm</a></td>'
                f"<td>{inches:.4f} in</td><td>{frac} in</td><td>{html.escape(w_str)}</td></tr>"
            )
        wrench_body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/charts/">Charts</a> / Metric to SAE Wrenches</p>
<h1>Metric to SAE Wrench &amp; Socket Conversion Chart (4 mm – 32 mm)</h1>
<p class="lead">Find the closest SAE wrench or socket size and fit tightness for common metric bolts and nuts.</p>
<div tabindex="0" role="region" aria-labelledby="wrench-cap" class="table-wrapper">
  <table>
    <caption id="wrench-cap" style="position:absolute;width:1px;height:1px;overflow:hidden;">Metric to SAE Wrench Equivalents</caption>
    <thead><tr><th>Metric</th><th>Decimal Inches</th><th>1/64" Fraction</th><th>Closest SAE Wrench &amp; Fit</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</div>"""
        self.render_page(
            "charts/metric-to-sae-wrench-equivalents/index.html",
            "convert",
            "Metric to SAE Wrench & Socket Size Conversion Chart (4–32 mm)",
            "Printable ad-free chart mapping metric wrenches (4 mm to 32 mm) to closest SAE socket fractions and fit tolerance.",
            wrench_body,
            active_nav="charts",
            campaign="workshop",
        )

        # Master mm-to-inches fraction chart & oven chart + hub pages
        mm_rows = [
            f'<tr><td><a href="/convert/{mm}-mm-to-inches-fraction/">{mm} mm</a></td>'
            f"<td>{mm / MM_PER_INCH:.4f} in</td><td>{format_mixed_fraction(mm / MM_PER_INCH)} in</td></tr>"
            for mm in range(1, 101)
        ]
        self.render_page(
            "charts/mm-to-inches-fraction-chart/index.html",
            "convert",
            "Millimeters to Inches & 1/64\" Fraction Chart (1–100 mm)",
            "Complete 1 mm to 100 mm conversion chart with decimal inches and nearest 1/64 tape-measure fractions.",
            f"""<p class="crumb"><a href="/">Home</a> / <a href="/charts/">Charts</a> / mm to Fractions</p>
<h1>Millimeters to Inches Fraction Chart (1 mm – 100 mm)</h1>
<div tabindex="0" role="region" aria-labelledby="mm-chart-cap" class="table-wrapper">
  <table><caption id="mm-chart-cap" style="position:absolute;width:1px;height:1px;overflow:hidden;">mm to inches chart</caption>
  <thead><tr><th>Millimeters</th><th>Decimal Inches</th><th>Nearest Fraction</th></tr></thead>
  <tbody>{''.join(mm_rows)}</tbody></table>
</div>""",
            active_nav="charts",
            campaign="workshop",
        )

        oven_temps = [120, 140, 150, 160, 170, 175, 180, 190, 200, 210, 220, 230, 240, 250, 260]
        oven_rows = [
            f'<tr><td><a href="/convert/{c}-c-to-f/">{c} °C</a></td><td>{round(c * 9 / 5 + 32)} °F</td><td>Gas Mark {max(1, round((c - 121) / 14))}</td></tr>'
            for c in oven_temps
        ]
        self.render_page(
            "charts/oven-temperature-chart/index.html",
            "convert",
            "Oven Temperature Conversion Chart (°C to °F & Gas Mark)",
            "Quick oven temperature chart converting Celsius to Fahrenheit and Gas Mark values for baking and roasting.",
            f"""<p class="crumb"><a href="/">Home</a> / <a href="/charts/">Charts</a> / Oven Temps</p>
<h1>Oven Temperature Conversion Chart (°C ↔ °F)</h1>
<div tabindex="0" role="region" aria-labelledby="oven-cap" class="table-wrapper">
  <table><caption id="oven-cap" style="position:absolute;width:1px;height:1px;overflow:hidden;">Oven temps</caption>
  <thead><tr><th>Celsius</th><th>Fahrenheit</th><th>Gas Mark (Approx)</th></tr></thead>
  <tbody>{''.join(oven_rows)}</tbody></table>
</div>""",
            active_nav="charts",
            campaign="baking",
        )

        self.render_page(
            "charts/index.html",
            "convert",
            "Printable Reference Charts — Wrenches, Fractions & Oven Temps",
            "Free printable, ad-free conversion charts for Metric to SAE wrenches, 1/64 inch fractions, and oven temperatures.",
            """<h1>Reference Charts</h1>
<div class="cards">
  <a class="card-link" href="/charts/metric-to-sae-wrench-equivalents/"><strong>Metric ↔ SAE Wrenches</strong>4 mm to 32 mm bolt &amp; socket fit chart.</a>
  <a class="card-link" href="/charts/mm-to-inches-fraction-chart/"><strong>mm to 1/64" Fractions</strong>1 mm to 100 mm woodworking &amp; CNC chart.</a>
  <a class="card-link" href="/charts/oven-temperature-chart/"><strong>Oven Temperature Chart</strong>Celsius, Fahrenheit, and Gas Marks.</a>
</div>""",
            active_nav="charts",
            campaign="workshop",
        )

        self.render_page(
            "convert/index.html",
            "convert",
            "Unit & Currency Converter — Free Online & Android App | jozapps.com",
            "Fast, ad-free unit converter for mm to inch fractions, SAE wrench equivalents, baking grams to cups, torque, PSI, and live travel currency cheat-sheets.",
            """<p class="crumb"><a href="/">Home</a> / Converter</p>
<h1>Unit &amp; Currency Converter — Fast, Free &amp; Ad-Free</h1>
<p class="lead">Convert millimeters to inch fractions, look up the nearest SAE wrench, weigh baking ingredients in grams or cups, and check offline travel currency amounts.</p>
<section class="hero-card" data-calc="linear" data-factor="0.0393700787" data-mode="mul">
  <div class="calc-grid">
    <div class="field"><label for="home-src">Millimeters (mm)</label><input id="home-src" data-role="src" type="number" step="any" value="14"></div>
    <div class="field"><label for="home-dst">Inches (in)</label><input id="home-dst" data-role="dst" type="number" step="any" value="0.5512"></div>
  </div>
  <div class="chip-row">
    <a class="chip" href="/convert/14-mm-to-inches-fraction/">14 mm = 35/64 in (9/16" wrench)</a>
    <a class="chip" href="/baking/120-grams-ap-flour-to-cups/">120 g Flour = 1 cup</a>
    <a class="chip" href="/travel/usd-to-jpy-offline-chart/">USD to JPY Travel Card</a>
    <a class="chip" href="/charts/metric-to-sae-wrench-equivalents/">Metric ↔ SAE Wrench Chart</a>
  </div>
</section>
<h2>Workshop &amp; Everyday Converters</h2>
<div class="cards">
  <a class="card-link" href="/convert/14-mm-to-inches-fraction/"><strong>mm to Inch Fractions + SAE</strong>1 mm to 150 mm with tape-measure fractions &amp; wrench hints.</a>
  <a class="card-link" href="/convert/100-nm-to-ft-lb/"><strong>Torque (N·m ↔ ft-lb)</strong>Automotive &amp; bike torque wrench specs.</a>
  <a class="card-link" href="/convert/35-psi-to-bar/"><strong>Tire Pressure (PSI ↔ bar)</strong>Instant tire &amp; shop compressor conversions.</a>
  <a class="card-link" href="/convert/180-c-to-f/"><strong>Temperature (°C ↔ °F)</strong>Weather and oven temperature conversions.</a>
  <a class="card-link" href="/convert/23-kg-to-lb/"><strong>Weight (kg ↔ lb)</strong>Luggage, shipping, and gym weight charts.</a>
  <a class="card-link" href="/convert/10-km-to-mi/"><strong>Distance (km ↔ mi, cm ↔ in)</strong>Travel distances and everyday dimensions.</a>
</div>
<h2>Explore Specialized Tools</h2>
<div class="cards">
  <a class="card-link" href="/charts/metric-to-sae-wrench-equivalents/"><strong>Workshop &amp; Wrenches</strong>1–150 mm fraction &amp; nearest SAE socket guides, torque, and PSI.</a>
  <a class="card-link" href="/baking/"><strong>Baking Cups &amp; Grams</strong>Convert grams and cups using accurate flour, sugar, and butter weights.</a>
  <a class="card-link" href="/travel/"><strong>Travel Cheat-Sheets</strong>Pocket currency amounts updated daily, plus °C/°F and luggage weight.</a>
  <a class="card-link" href="/de/umrechnen/"><strong>Global Languages</strong>Deutsch · Español · Português · Français converter hubs.</a>
</div>""",
            active_nav="convert",
            json_ld=[{
                "@context": "https://schema.org",
                "@type": "WebApplication",
                "name": "Unit & Currency Converter",
                "url": f"{DOMAIN}/convert/",
                "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "Web, Android",
            }],
            campaign="workshop",
        )

    def _build_mm_and_inch_cluster(self) -> None:
        mm_values: list[float] = list(range(1, 151)) + [x + 0.5 for x in range(1, 26)]
        for mm in mm_values:
            slug_num = str(int(mm)) if float(mm).is_integer() else str(mm).replace(".", "-")
            mm_disp = f"{int(mm)}" if float(mm).is_integer() else f"{mm}"
            inches = mm / MM_PER_INCH
            frac = format_mixed_fraction(inches)
            wrench = nearest_sae_wrench(float(mm))
            w_chip = f'<span class="chip">Closest SAE Wrench: {html.escape(wrench[0])} ({html.escape(wrench[1])})</span>' if wrench else ""
            eq = f"{mm_disp} mm = {inches:.4f} in (≈ {frac} in)"

            nearby = "".join(
                f'<a class="chip" href="/convert/{n}-mm-to-inches-fraction/">{n} mm</a>'
                for n in range(max(1, int(mm) - 3), min(151, int(mm) + 4))
                if n != mm
            )
            body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/convert/">Convert</a> / {mm_disp} mm to inches</p>
<h1>{mm_disp} mm to Inches &amp; Fraction</h1>
<section class="hero-card" data-calc="linear" data-factor="{1/MM_PER_INCH:.12f}" data-mode="mul">
  <div class="result-line">{mm_disp} mm = {inches:.4f} in &nbsp; (≈ {frac} in)</div>
  <div class="chip-row">{w_chip}<button class="btn btn-ghost" type="button" data-copy="{html.escape(eq, quote=True)}">Copy Result</button></div>
  <div class="calc-grid" style="margin-top:1rem;">
    <div class="field"><label for="c-src">Millimeters (mm)</label><input id="c-src" data-role="src" type="number" step="any" value="{mm_disp}"></div>
    <div class="field"><label for="c-dst">Inches (in)</label><input id="c-dst" data-role="dst" type="number" step="any" value="{inches:.4f}"></div>
  </div>
</section>
<div class="faq-item"><h3>How many inches is {mm_disp} mm?</h3><p>{mm_disp} millimeters equals {inches:.4f} decimal inches, or approximately {frac} inches rounded to the nearest 1/64 inch.</p></div>
<div class="chip-row">{nearby}</div>"""
            self.render_page(
                f"convert/{slug_num}-mm-to-inches-fraction/index.html",
                "convert",
                f"{mm_disp} mm to Inches ({frac} in) & Closest Wrench | jozapps.com",
                f"{mm_disp} mm equals {inches:.4f} inches (approx {frac} in). Includes interactive converter and closest SAE wrench match.",
                body,
                active_nav="convert",
                campaign="workshop",
                json_ld=[{
                    "@context": "https://schema.org",
                    "@type": "FAQPage",
                    "mainEntity": [{
                        "@type": "Question",
                        "name": f"How many inches is {mm_disp} mm?",
                        "acceptedAnswer": {"@type": "Answer", "text": f"{mm_disp} mm equals {inches:.4f} inches (approx {frac} in)."},
                    }],
                }],
            )

        # Fractional & decimal inches -> mm (1/16" steps from 1/16" to 4", plus integers 1..60)
        for num in range(1, 65):
            if math.gcd(num, 16) != 1 and num % 16 != 0:
                continue
            f = Fraction(num, 16)
            inches = float(f)
            mm = inches * MM_PER_INCH
            if f.denominator == 1:
                slug = f"{f.numerator}-inch-to-mm"
                lbl = f'{f.numerator}"'
            else:
                slug = f"{f.numerator}-{f.denominator}-inch-to-mm"
                lbl = f'{f.numerator}/{f.denominator}"'
            wrench = nearest_metric_wrench(inches)
            w_chip = f'<span class="chip">Closest Metric Wrench: {html.escape(wrench[0])} ({html.escape(wrench[1])})</span>' if wrench else ""
            body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/convert/">Convert</a> / {lbl} to mm</p>
<h1>{lbl} ({inches:.4f} in) to Millimeters (mm)</h1>
<section class="hero-card" data-calc="linear" data-factor="25.4" data-mode="mul">
  <div class="result-line">{lbl} = {mm:.2f} mm</div>
  <div class="chip-row">{w_chip}<button class="btn btn-ghost" type="button" data-copy="{lbl} = {mm:.2f} mm">Copy</button></div>
  <div class="calc-grid" style="margin-top:1rem;">
    <div class="field"><label for="c-src">Inches (in)</label><input id="c-src" data-role="src" type="number" step="any" value="{inches:.4f}"></div>
    <div class="field"><label for="c-dst">Millimeters (mm)</label><input id="c-dst" data-role="dst" type="number" step="any" value="{mm:.2f}"></div>
  </div>
</section>"""
            self.render_page(
                f"convert/{slug}/index.html",
                "convert",
                f"{lbl} ({inches:.4f} in) to mm — {mm:.2f} Millimeters",
                f"{lbl} equals {mm:.2f} millimeters. Instant fractional inch to mm converter and closest metric wrench size.",
                body,
                active_nav="convert",
                campaign="workshop",
            )

    def _build_linear_clusters(self) -> None:
        # 1. Torque: N·m <-> ft-lb
        for nm in list(range(5, 255, 5)) + [8, 12, 18, 22, 27, 32, 42]:
            ftlb = nm * 0.737562149
            self._emit_pair_page(f"convert/{nm}-nm-to-ft-lb/index.html", f"{nm} N·m", "N·m", f"{ftlb:.2f} ft-lb", "ft-lb", nm, ftlb, 0.737562149, "mul", "workshop")
        for ftlb in list(range(5, 255, 5)):
            nm = ftlb / 0.737562149
            self._emit_pair_page(f"convert/{ftlb}-ft-lb-to-nm/index.html", f"{ftlb} ft-lb", "ft-lb", f"{nm:.2f} N·m", "N·m", ftlb, nm, 1 / 0.737562149, "mul", "workshop")

        # 2. Tire & Shop Pressure: PSI <-> bar
        for psi in range(10, 121):
            bar = psi * 0.0689475729
            self._emit_pair_page(f"convert/{psi}-psi-to-bar/index.html", f"{psi} PSI", "PSI", f"{bar:.2f} bar", "bar", psi, bar, 0.0689475729, "mul", "workshop")

        # 3. Temperature: C <-> F (-40..260 C, 0..475 F step 5 + common weather)
        for c in range(-40, 261):
            f = c * 9 / 5 + 32
            self._emit_pair_page(f"convert/{c}-c-to-f/index.html", f"{c} °C", "°C", f"{format_num(f, 1)} °F", "°F", c, f, 1.8, "c2f", "units_global")
        f_vals = sorted(set(list(range(0, 480, 5)) + [32, 68, 72, 98, 212]))
        for f in f_vals:
            c = (f - 32) * 5 / 9
            self._emit_pair_page(f"convert/{f}-f-to-c/index.html", f"{f} °F", "°F", f"{format_num(c, 1)} °C", "°C", f, c, 5 / 9, "f2c", "units_global")

        # 4. Mass: kg <-> lb (1..250)
        for kg in range(1, 251):
            lb = kg * 2.20462262185
            self._emit_pair_page(f"convert/{kg}-kg-to-lb/index.html", f"{kg} kg", "kg", f"{lb:.2f} lb", "lb", kg, lb, 2.20462262185, "mul", "travel_fx")
        for lb in range(1, 251):
            kg = lb / 2.20462262185
            self._emit_pair_page(f"convert/{lb}-lb-to-kg/index.html", f"{lb} lb", "lb", f"{kg:.2f} kg", "kg", lb, kg, 1 / 2.20462262185, "mul", "units_global")

        # 5. Distance: cm <-> in (1..200) & km <-> mi (1..100 each)
        for cm in range(1, 201):
            inch = cm / 2.54
            self._emit_pair_page(f"convert/{cm}-cm-to-in/index.html", f"{cm} cm", "cm", f"{inch:.2f} in", "in", cm, inch, 1 / 2.54, "mul", "units_global")
        for km in range(1, 101):
            mi = km * 0.621371192
            self._emit_pair_page(f"convert/{km}-km-to-mi/index.html", f"{km} km", "km", f"{mi:.2f} mi", "mi", km, mi, 0.621371192, "mul", "travel_fx")
        for mi in range(1, 101):
            km = mi / 0.621371192
            self._emit_pair_page(f"convert/{mi}-mi-to-km/index.html", f"{mi} mi", "mi", f"{km:.2f} km", "km", mi, km, 1 / 0.621371192, "mul", "travel_fx")

    def _emit_pair_page(
        self,
        rel_path: str,
        src_title: str,
        src_unit: str,
        dst_title: str,
        dst_unit: str,
        src_val: float,
        dst_val: float,
        factor: float,
        mode: str,
        campaign: str,
    ) -> None:
        eq = f"{src_title} = {dst_title}"
        body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/convert/">Convert</a> / {html.escape(src_title)} to {html.escape(dst_unit)}</p>
<h1>{html.escape(src_title)} to {html.escape(dst_unit)}</h1>
<section class="hero-card" data-calc="linear" data-factor="{factor:.12f}" data-mode="{mode}">
  <div class="result-line">{html.escape(eq)}</div>
  <div class="chip-row"><button class="btn btn-ghost" type="button" data-copy="{html.escape(eq, quote=True)}">Copy Equation</button></div>
  <div class="calc-grid" style="margin-top:1rem;">
    <div class="field"><label for="c-src">{html.escape(src_unit)}</label><input id="c-src" data-role="src" type="number" step="any" value="{src_val}"></div>
    <div class="field"><label for="c-dst">{html.escape(dst_unit)}</label><input id="c-dst" data-role="dst" type="number" step="any" value="{format_num(dst_val, 3).replace(',', '')}"></div>
  </div>
</section>"""
        self.render_page(
            rel_path,
            "convert",
            f"{src_title} to {dst_unit} ({dst_title}) | jozapps.com",
            f"Convert {src_title} to {dst_unit}: {eq}. Free, instant, ad-free calculator.",
            body,
            active_nav="convert",
            campaign=campaign,
        )

    def _build_baking_cluster(self) -> None:
        hub_cards = "".join(
            f'<a class="card-link" href="/baking/{ing["slug"]}/"><strong>{html.escape(ing["name"])}</strong>1 US cup = {int(ing["g_per_cup"]) if ing["g_per_cup"].is_integer() else ing["g_per_cup"]} g</a>'
            for ing in INGREDIENTS
        )
        self.render_page(
            "baking/index.html",
            "baking",
            "Baking Weight ↔ Volume Converter (Grams to Cups by Ingredient)",
            "Convert grams, ounces, US cups, and tablespoons using real kitchen densities for flour, sugar, butter, honey, and more.",
            f"""<h1>Baking Converter: Grams ↔ Cups by Ingredient</h1>
<p class="lead">Select an ingredient below to convert between grams, ounces, cups, and spoons accurately.</p>
<div class="cards">{hub_cards}</div>""",
            active_nav="baking",
            campaign="baking",
        )

        gram_amounts = [25, 30, 40, 50, 60, 75, 80, 90, 100, 110, 120, 125, 130, 140, 150, 160, 175, 180, 200, 225, 240, 250, 275, 300, 350, 400, 450, 500]
        cup_Fracs = [("1-4", "1/4", 0.25), ("1-3", "1/3", 1/3), ("1-2", "1/2", 0.5), ("2-3", "2/3", 2/3), ("3-4", "3/4", 0.75), ("1", "1", 1.0), ("1-1-2", "1-1/2", 1.5), ("2", "2", 2.0), ("3", "3", 3.0)]

        for ing in INGREDIENTS:
            slug = ing["slug"]
            name = ing["name"]
            g_cup = ing["g_per_cup"]

            quick_rows = "".join(
                f'<tr><td><a href="/baking/{frac_slug}-cup-{slug}-to-grams/">{frac_lbl} US cup</a></td>'
                f"<td>{format_num(c_val * g_cup, 1)} g</td><td>{format_num((c_val * g_cup) / 28.349523125, 2)} oz</td></tr>"
                for frac_slug, frac_lbl, c_val in cup_Fracs
            )
            self.render_page(
                f"baking/{slug}/index.html",
                "baking",
                f"{name}: Grams to Cups & Spoons Chart ({format_num(g_cup, 1)} g/cup)",
                f"Convert {name} between grams, ounces, US cups, and tablespoons. 1 US cup of {name} weighs {format_num(g_cup, 1)} grams.",
                f"""<p class="crumb"><a href="/">Home</a> / <a href="/baking/">Baking</a> / {html.escape(name)}</p>
<h1>{html.escape(name)}: Cups ↔ Grams</h1>
<section class="hero-card" data-calc="baking" data-gpercup="{g_cup}">
  <p class="lead" style="margin-bottom:.75rem;">1 US cup {html.escape(name)} = <strong>{format_num(g_cup, 1)} g</strong> ({format_num(g_cup / 28.349523125, 2)} oz)</p>
  <div class="calc-grid">
    <div class="field"><label for="b-g">Grams (g)</label><input id="b-g" data-role="grams" type="number" step="any" value="{format_num(g_cup, 1).replace(',', '')}"></div>
    <div class="field"><label for="b-c">US Cups</label><input id="b-c" data-role="cups" type="number" step="any" value="1"></div>
  </div>
</section>
<div tabindex="0" role="region" aria-labelledby="bake-cap-{slug}" class="table-wrapper">
  <table><caption id="bake-cap-{slug}" style="position:absolute;width:1px;height:1px;overflow:hidden;">{html.escape(name)} cup chart</caption>
  <thead><tr><th>US Cups</th><th>Grams</th><th>Ounces</th></tr></thead>
  <tbody>{quick_rows}</tbody></table>
</div>""",
                active_nav="baking",
                campaign="baking",
            )

            for g in gram_amounts:
                cups = g / g_cup
                tbsp = cups * 16.0
                oz = g / 28.349523125
                frac = format_mixed_fraction(cups, 8)
                body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/baking/">Baking</a> / <a href="/baking/{slug}/">{html.escape(name)}</a> / {g}g</p>
<h1>{g} Grams of {html.escape(name)} to Cups</h1>
<section class="hero-card" data-calc="baking" data-gpercup="{g_cup}">
  <div class="result-line">{g} g {html.escape(name)} = {cups:.2f} cups (≈ {frac} US cup)</div>
  <div class="chip-row">
    <span class="chip">{tbsp:.1f} tbsp</span>
    <span class="chip">{oz:.2f} oz</span>
    <span class="chip">1 cup = {format_num(g_cup, 1)} g</span>
  </div>
  <div class="calc-grid" style="margin-top:1rem;">
    <div class="field"><label for="b-g">Grams (g)</label><input id="b-g" data-role="grams" type="number" step="any" value="{g}"></div>
    <div class="field"><label for="b-c">US Cups</label><input id="b-c" data-role="cups" type="number" step="any" value="{cups:.3f}"></div>
  </div>
</section>"""
                self.render_page(
                    f"baking/{g}-grams-{slug}-to-cups/index.html",
                    "baking",
                    f"{g} Grams of {name} in Cups ({cups:.2f} US cups) | jozapps.com",
                    f"{g}g of {name} equals {cups:.2f} US cups ({tbsp:.1f} tbsp / {oz:.2f} oz).",
                    body,
                    active_nav="baking",
                    campaign="baking",
                )

            for frac_slug, frac_lbl, c_val in cup_Fracs:
                grams = c_val * g_cup
                oz = grams / 28.349523125
                body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/baking/">Baking</a> / <a href="/baking/{slug}/">{html.escape(name)}</a></p>
<h1>{frac_lbl} Cup {html.escape(name)} to Grams</h1>
<section class="hero-card" data-calc="baking" data-gpercup="{g_cup}">
  <div class="result-line">{frac_lbl} US cup = {format_num(grams, 1)} g ({oz:.2f} oz)</div>
  <div class="calc-grid" style="margin-top:1rem;">
    <div class="field"><label for="b-c">US Cups</label><input id="b-c" data-role="cups" type="number" step="any" value="{c_val:.4f}"></div>
    <div class="field"><label for="b-g">Grams (g)</label><input id="b-g" data-role="grams" type="number" step="any" value="{grams:.1f}"></div>
  </div>
</section>"""
                self.render_page(
                    f"baking/{frac_slug}-cup-{slug}-to-grams/index.html",
                    "baking",
                    f"{frac_lbl} Cup {name} in Grams ({format_num(grams, 1)} g)",
                    f"{frac_lbl} US cup of {name} weighs {format_num(grams, 1)} grams ({oz:.2f} oz).",
                    body,
                    active_nav="baking",
                    campaign="baking",
                )

    def _build_travel_cluster(self) -> None:
        cards = "".join(
            f'<a class="card-link" href="/travel/{s.lower()}-to-{t.lower()}-offline-chart/"><strong>{s} → {t}</strong>Pocket denominations, weather &amp; luggage cheat-sheet.</a>'
            for s, t in TRAVEL_PAIRS[:24]
        )
        self.render_page(
            "travel/index.html",
            "travel",
            "Travel Currency Cheat-Sheets & Pocket Converters — jozapps.com",
            "Instant travel currency cards with daily FX rates, Celsius to Fahrenheit weather, and kg to lb luggage limits.",
            f"""<h1>Travel Pocket Cheat-Sheets</h1>
<p class="lead">Pick a currency pair for everyday pocket spending amounts, weather temps (°C ↔ °F), and luggage weight limits.</p>
<div class="cards">{cards}</div>""",
            active_nav="travel",
            campaign="travel_fx",
        )

        for src, dst in TRAVEL_PAIRS:
            r_src = EUR_RATES[src][1]
            r_dst = EUR_RATES[dst][1]
            rate = r_dst / r_src
            denoms = [100, 500, 1000, 5000, 10000] if rate < 0.05 or src in ("JPY", "KRW", "VND") else [5, 10, 20, 50, 100]
            rows = "".join(
                f'<tr><td>{format_num(d, 0)} {src}</td><td data-denom="{d}">{format_num(d * rate, 2)} {dst}</td></tr>'
                for d in denoms
            )
            body = f"""<p class="crumb"><a href="/">Home</a> / <a href="/travel/">Travel FX</a> / {src} → {dst}</p>
<h1>{src} to {dst} Travel Cheat-Sheet</h1>
<section class="hero-card" data-calc="travel" data-from="{src}" data-to="{dst}" data-rate="{rate:.8f}">
  <p class="lead" data-role="live-rate" style="font-weight:700;color:var(--text);">1 {src} = {format_num(rate, 4)} {dst} (Reference)</p>
  <div class="calc-grid">
    <div class="field"><label for="t-src">{src} ({html.escape(EUR_RATES[src][0])})</label><input id="t-src" data-role="src" type="number" step="any" value="{denoms[2]}"></div>
    <div class="field"><label for="t-dst">{dst} ({html.escape(EUR_RATES[dst][0])})</label><input id="t-dst" data-role="dst" type="number" step="any" value="{format_num(denoms[2] * rate, 2).replace(',', '')}"></div>
  </div>
</section>
<div tabindex="0" role="region" aria-labelledby="fx-cap-{src}-{dst}" class="table-wrapper">
  <table><caption id="fx-cap-{src}-{dst}" style="position:absolute;width:1px;height:1px;overflow:hidden;">Pocket currency table</caption>
  <thead><tr><th>{src}</th><th>{dst}</th></tr></thead>
  <tbody>{rows}</tbody></table>
</div>
<h2>Weather &amp; Checked Bag Limits</h2>
<div class="chip-row">
  <span class="chip">0 °C = 32 °F</span>
  <span class="chip">20 °C = 68 °F</span>
  <span class="chip">30 °C = 86 °F</span>
  <span class="chip">23 kg = 50.7 lb (Checked Bag)</span>
  <span class="chip">100 km/h = 62 mph</span>
</div>"""
            self.render_page(
                f"travel/{src.lower()}-to-{dst.lower()}-offline-chart/index.html",
                "travel",
                f"{src} to {dst} Travel Cheat-Sheet & Pocket Chart | jozapps.com",
                f"Convert {src} to {dst} with everyday pocket spending amounts, Celsius/Fahrenheit weather, and 23 kg luggage limits.",
                body,
                active_nav="travel",
                campaign="travel_fx",
            )

    def _build_localized_clusters(self) -> None:
        locales = [
            {
                "lang": "de",
                "base": "de/umrechnen",
                "campaign": "de_umrechnen",
                "h1": "Einheiten- &amp; Währungsrechner (Deutsch)",
                "lead": "Millimeter in Zoll (inkl. Brüche), °C in °F, kg in Pfund &amp; Backmaße schnell umrechnen.",
                "cta_title": "Auch offline nutzen?",
                "cta_sub": "Kostenlose Android-App herunterladen (~5 MB, 19 Sprachen)",
                "cta_btn": "App laden",
                "mm_slug": "mm-zu-zoll",
                "mm_title": "{v} mm in Zoll",
                "c_slug": "c-zu-f",
                "c_title": "{v} °C in °F",
                "kg_slug": "kg-zu-pfund",
                "kg_title": "{v} kg in Pfund",
            },
            {
                "lang": "es",
                "base": "es/convertir",
                "campaign": "es_convertir",
                "h1": "Conversor de Unidades y Divisas (Español)",
                "lead": "Convierte milímetros a pulgadas con fracciones, °C a °F, kg a libras y medidas de cocina.",
                "cta_title": "¿Lo necesitas sin internet?",
                "cta_sub": "Descarga la app gratis para Android (~5 MB, funciona sin conexión)",
                "cta_btn": "Descargar app",
                "mm_slug": "mm-a-pulgadas",
                "mm_title": "{v} mm a pulgadas",
                "c_slug": "c-a-f",
                "c_title": "{v} °C a °F",
                "kg_slug": "kg-a-libras",
                "kg_title": "{v} kg a libras",
            },
            {
                "lang": "pt",
                "base": "pt/converter",
                "campaign": "pt_converter",
                "h1": "Conversor de Unidades e Moedas (Português)",
                "lead": "Converta milímetros para polegadas (com frações), °C para °F e kg para libras rapidamente.",
                "cta_title": "Quer usar sem internet?",
                "cta_sub": "Baixe o app gratuito para Android (~5 MB, leve e offline)",
                "cta_btn": "Baixar app",
                "mm_slug": "mm-para-polegadas",
                "mm_title": "{v} mm para polegadas",
                "c_slug": "c-para-f",
                "c_title": "{v} °C para °F",
                "kg_slug": "kg-para-libras",
                "kg_title": "{v} kg para libras",
            },
            {
                "lang": "fr",
                "base": "fr/convertir",
                "campaign": "fr_convertir",
                "h1": "Convertisseur d'Unités &amp; Devises (Français)",
                "lead": "Convertissez millimètres en pouces (fractions), °C en °F, kg en livres et mesures cuisine.",
                "cta_title": "Besoin hors ligne sur Android ?",
                "cta_sub": "Téléchargez l'application gratuite (~5 Mo, rapide et sans publicité intrusive)",
                "cta_btn": "Obtenir l'app",
                "mm_slug": "mm-en-pouces",
                "mm_title": "{v} mm en pouces",
                "c_slug": "c-en-f",
                "c_title": "{v} °C en °F",
                "kg_slug": "kg-en-livres",
                "kg_title": "{v} kg en livres",
            },
        ]

        for loc in locales:
            base = loc["base"]
            sample_links = (
                f'<a class="chip" href="/{base}/14-{loc["mm_slug"]}/">14 mm</a>'
                f'<a class="chip" href="/{base}/20-{loc["c_slug"]}/">20 °C</a>'
                f'<a class="chip" href="/{base}/23-{loc["kg_slug"]}/">23 kg</a>'
            )
            self.render_page(
                f"{base}/index.html",
                "locales",
                html.unescape(loc["h1"]),
                html.unescape(loc["lead"]),
                f'<h1>{loc["h1"]}</h1><p class="lead">{loc["lead"]}</p><div class="chip-row">{sample_links}</div>',
                lang=loc["lang"],
                campaign=loc["campaign"],
                cta_title=loc["cta_title"],
                cta_sub=loc["cta_sub"],
                cta_btn=loc["cta_btn"],
            )
            for mm in range(1, 61):
                inches = mm / MM_PER_INCH
                t = loc["mm_title"].format(v=mm)
                self.render_page(
                    f"{base}/{mm}-{loc['mm_slug']}/index.html",
                    "locales",
                    f"{t} ({inches:.4f} in) — Unit Converter",
                    f"{mm} mm = {inches:.4f} in (≈ {format_mixed_fraction(inches)} in).",
                    f'<h1>{html.escape(t)}</h1><section class="hero-card"><div class="result-line">{mm} mm = {inches:.4f} in (≈ {format_mixed_fraction(inches)} in)</div></section>',
                    lang=loc["lang"],
                    campaign=loc["campaign"],
                    cta_title=loc["cta_title"],
                    cta_sub=loc["cta_sub"],
                    cta_btn=loc["cta_btn"],
                )
            for c in range(-20, 46):
                f = c * 9 / 5 + 32
                t = loc["c_title"].format(v=c)
                self.render_page(
                    f"{base}/{c}-{loc['c_slug']}/index.html",
                    "locales",
                    f"{t} ({format_num(f, 1)} °F) — Unit Converter",
                    f"{c} °C = {format_num(f, 1)} °F.",
                    f'<h1>{html.escape(t)}</h1><section class="hero-card"><div class="result-line">{c} °C = {format_num(f, 1)} °F</div></section>',
                    lang=loc["lang"],
                    campaign=loc["campaign"],
                    cta_title=loc["cta_title"],
                    cta_sub=loc["cta_sub"],
                    cta_btn=loc["cta_btn"],
                )
            for kg in range(1, 51):
                lb = kg * 2.20462262185
                t = loc["kg_title"].format(v=kg)
                self.render_page(
                    f"{base}/{kg}-{loc['kg_slug']}/index.html",
                    "locales",
                    f"{t} ({lb:.2f} lb) — Unit Converter",
                    f"{kg} kg = {lb:.2f} lb.",
                    f'<h1>{html.escape(t)}</h1><section class="hero-card"><div class="result-line">{kg} kg = {lb:.2f} lb</div></section>',
                    lang=loc["lang"],
                    campaign=loc["campaign"],
                    cta_title=loc["cta_title"],
                    cta_sub=loc["cta_sub"],
                    cta_btn=loc["cta_btn"],
                )

    def _copy_static_apps(self) -> None:
        daily_src = STATIC_DIR / "numbertwist" / "daily"
        if daily_src.is_dir():
            shutil.copytree(daily_src, self.out_dir / "numbertwist" / "daily", dirs_exist_ok=True)

    def _write_sitemaps_and_robots(self) -> None:
        today = date.today().isoformat()
        by_cluster: dict[str, list[PageRecord]] = {}
        for p in self.pages:
            by_cluster.setdefault(p.cluster, []).append(p)

        index_entries = []
        for cluster, recs in sorted(by_cluster.items()):
            sm_name = f"sitemap-{cluster}.xml"
            url_items = [
                f"  <url><loc>{html.escape(r.canonical_url)}</loc><lastmod>{today}</lastmod></url>"
                for r in recs
            ]
            if cluster == "convert" and (self.out_dir / "numbertwist" / "daily" / "index.html").is_file():
                url_items.append(
                    f"  <url><loc>{DOMAIN}/numbertwist/daily/</loc><lastmod>{today}</lastmod></url>"
                )
            urls = "\n".join(url_items)
            self.write(
                sm_name,
                f'<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n',
            )
            index_entries.append(f"  <sitemap><loc>{DOMAIN}/{sm_name}</loc><lastmod>{today}</lastmod></sitemap>")

        self.write(
            "sitemap.xml",
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(index_entries)
            + "\n</sitemapindex>\n",
        )
        self.write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build jozapps.com ad-free programmatic SEO site.")
    parser.add_argument("--out", default="dist", help="Output directory (default: dist)")
    args = parser.parse_args()

    builder = SiteBuilder(Path(args.out))
    builder.build_all()
    print(f"Built {len(builder.pages)} pages into {args.out}")


if __name__ == "__main__":
    main()
