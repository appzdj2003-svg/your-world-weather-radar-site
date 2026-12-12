#!/usr/bin/env python3
"""Static site builder for Your World Weather Radar. Run: python3 _src/build.py  (writes HTML into the repo root).
Deals: fetched from the Slickdeals RSS at build time into assets/deals.json (keeps the old file if offline)."""
import json, os, re, html, datetime, urllib.parse, urllib.request, email.utils, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from guides import GUIDES
import outlook as OUTLOOK
import ogcards as OG

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://weather.yourworldapps.si/"
PKG = "com.yourworld.weatheranalyzer"
PLAY = f"https://play.google.com/store/apps/details?id={PKG}"
APPSTORE_ID = "6822555783"
APPSTORE = f"https://apps.apple.com/us/app/your-world-weather-radar/id{APPSTORE_ID}"   # iOS: free, Premium $4.99/mo only (no yearly), iOS 17+
APP = "Your World Weather Radar"
YOUTUBE = "https://www.youtube.com/channel/UCv_HP3UU30nKawvJ0AgHL3A"   # "Your World Apps" (@yourworldapps)
HUB = "https://yourworldapps.si/"
ORG = {"@type": "Organization", "name": "Your World Apps", "url": HUB, "logo": SITE + "assets/icon-512.png", "sameAs": [YOUTUBE, HUB]}
# Per-page social cards (1200x630), rendered by _src/ogcards.py from real app screenshots / gear photos. Keyed by page path.
OG_SPECS = {
 "index.html": dict(kicker="Free rain ETA", title="Know when rain hits your spot", sub="Live radar, storm tracks and weather alerts for Android and iPhone", visual=["shot-home.jpg", "app-radar.jpg"]),
 "outlook.html": dict(kicker="Live now", title="The whole planet's weather, live", sub="Satellite loop, hurricanes and typhoons, US alerts and the Sun", visual=["app-radar.jpg"]),
 "features.html": dict(kicker="Features", title="What's free and what's Premium", sub="Rain ETA, radar, alerts, AI briefings, cams and more", visual=["app-hurricane.jpg", "shot-home.jpg"]),
 "pricing.html": dict(kicker="Pricing", title="Free to download. Premium from $4.99/mo", sub="$4.99/mo or $47.99/yr on Google Play; $4.99/mo on iPhone", visual=["shot-home.jpg"]),
 "alert-planner/index.html": dict(kicker="Alert Planner", title="Plan alerts for a day out", sub="Place, activity and dates in one link for your phone", visual=["app-hurricane.jpg"]),
 "trip-planner/index.html": dict(kicker="Trip Planner", title="Weather for your whole trip", sub="Destination, dates and how you're traveling", visual=["app-radar.jpg"]),
 "ask.html": dict(kicker="Ask Atlas", title="Weather safety answers in plain English", sub="Sourced from NWS and NOAA guides", visual=["shot-home.jpg"]),
 "gear/index.html": dict(kicker="Weather gear", title="Gear for when the weather turns", sub="Radios, rain gear, power and lights for storm days", visual=["app-hurricane.jpg", "app-radar.jpg"]),
 "guides/index.html": dict(kicker="Weather guides", title="Weather safety guides", sub="Radar, watches vs. warnings, hurricanes, lightning and more", visual=["app-radar.jpg"]),
 "static-fire/index.html": dict(kicker="Free simulator", title="Starship static fire simulator", sub="Fan-made and simulated, not real. Runs in your browser", visual=["static-fire-shot.jpg"]),
 "launches/index.html": dict(kicker="Rocket launches", title="Next launch countdown and schedule", sub="Upcoming launches worldwide and weather at the main US launch sites", visual=["launch-teaser.jpg"]),
 "flight/index.html": dict(kicker="Track my flight", title="Track my flight", sub="Live plane, weather and delay outlook for your trip", visual=["app-radar.jpg", "shot-home.jpg"]),
 "get/index.html": dict(kicker="Get the app", title="Your World Weather Radar", sub="Get it on iPhone and Android", visual=["shot-home.jpg", "app-radar.jpg"]),
 "go/index.html": dict(kicker="Get the app", title="Know when rain hits your spot", sub="Free rain ETA, live radar and alerts on Google Play and the App Store", visual=["shot-home.jpg", "app-hurricane.jpg"]),
}
OG_IMG = {}  # path -> "og/<slug>.jpg", filled by build_og()
def build_og():
    from guides import GUIDES as _G
    specs = dict(OG_SPECS)
    for i, g in enumerate(_G):
        specs[f"guides/{g['slug']}.html"] = dict(kicker="Weather guide", title=g["short"], sub="Sourced from the NWS and NOAA", visual=[("app-radar.jpg", "app-hurricane.jpg", "shot-home.jpg")[i % 3]])
    slugs = {path: (re.sub(r"[^a-z0-9]+", "-", path.replace(".html", "").replace("/index", "")).strip("-") or "home") for path in specs}
    made = OG.build({slugs[p]: specs[p] for p in specs})
    for p in specs:
        if slugs[p] in made: OG_IMG[p] = made[slugs[p]]
PRICE_M, PRICE_Y = "4.99", "47.99"          # must match Google Play exactly
TRIAL = f"Premium: 7-day free trial for new subscribers, then ${PRICE_M}/mo or ${PRICE_Y}/yr on Google Play, or ${PRICE_M}/mo on iPhone. Cancel anytime in your store account."
def trial_line(cls="trial"): return f'<p class="{cls}"><span aria-hidden="true">🎁</span> {E(TRIAL)}</p>'
AMZ_TAG = "yourworldapps-20"
SUPPORT, PRIVACY_MAIL = "support@yourworldapps.si", "support@yourworldapps.si"
E = lambda s: html.escape(s, quote=True)
enc = lambda s: urllib.parse.quote(s, safe="")
PAGES = []
import hashlib
def V(name):  # cache-busting: short content hash of the asset
    f = ROOT / "assets" / name
    return name + ("?v=" + hashlib.sha1(f.read_bytes()).hexdigest()[:10] if f.exists() else "")

NAV = [("index.html", "Home"), ("gear/", "Gear"), ("watch/", "Watch"), ("flight/", "Track my flight"), ("features.html", "Features"), ("alert-planner/", "Alert Planner"), ("trip-planner/", "Trip Planner"), ("ask.html", "Ask Atlas"), ("outlook.html", "Outlook"), ("launches/", "Launches"),
       ("guides/", "Guides"), ("pricing.html", "Pricing"), ("support.html", "Support")]
MIC_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V22h2v-3.08A7 7 0 0 0 19 12z"/></svg>'
def mic(target, submit): return f'<button type="button" class="mic" data-voice-for="{target}" data-voice-submit="{submit}" aria-label="Speak your plan" aria-pressed="false" title="Speak">{MIC_SVG}</button>'
PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M4 2.5v19l16-9.5z"/></svg>'

def play_ref(slug, sec):
    return PLAY + "&referrer=" + enc(f"utm_source=weathersite&utm_medium={slug}&utm_campaign={sec}")
APPLE_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M16.37 12.6c-.02-2.3 1.88-3.4 1.96-3.46-1.07-1.56-2.73-1.78-3.32-1.8-1.41-.14-2.76.83-3.48.83-.72 0-1.82-.81-3-.79-1.54.02-2.97.9-3.76 2.28-1.6 2.78-.41 6.9 1.15 9.16.76 1.1 1.67 2.34 2.86 2.3 1.15-.05 1.58-.74 2.97-.74 1.38 0 1.77.74 2.98.72 1.23-.02 2.01-1.12 2.76-2.23.87-1.28 1.23-2.52 1.25-2.58-.03-.01-2.4-.92-2.42-3.66zM14.1 5.86c.63-.77 1.06-1.83.94-2.89-.91.04-2.01.61-2.66 1.37-.58.67-1.1 1.76-.96 2.8 1.01.08 2.05-.52 2.68-1.28z"/></svg>'
def as_btn(cls="", sec="cta"):
    return f'<a class="btn as-btn {cls}" data-ev="app_store" data-prov="app_store" data-sec="{sec}" href="{APPSTORE}" target="_blank" rel="noopener">{APPLE_SVG}Download on the App Store</a>'
def play_btn(slug, cls="primary", sec="cta", label="Get it on Google Play"):
    return f'<a class="btn {cls}" href="{E(play_ref(slug, sec))}" target="_blank" rel="noopener">{PLAY_SVG}{label}</a>'
def store_btns(slug, cls="primary", sec="cta"):
    return f'<span class="store-btns">{play_btn(slug, cls, sec)}{as_btn("", sec)}</span>'

# ---------- Google Analytics 4 (website only) with Consent Mode v2 ----------
# Ads storage is always denied (no ads). Analytics storage defaults to denied for the EEA, UK and Switzerland (by Google's IP
# region) and granted elsewhere. Visitors whose device time zone looks European see a banner (site-ui.js) and gtag.js doesn't
# load for them until they tap Allow. A saved choice (localStorage) wins everywhere; "No thanks" means gtag.js never loads.
GA_ID = "G-BDB2EH3W4Z"
GA_REGIONS = ["AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB", "CH"]
GA_HEAD = ('<script>(function(){var w=window,d=document,ID="' + GA_ID + '",K="yw-analytics-consent",c=null,tz="",on=false;'
    'w.dataLayer=w.dataLayer||[];function g(){dataLayer.push(arguments)}w.gtag=g;'
    'try{c=localStorage.getItem(K)}catch(e){}if(c!=="granted"&&c!=="denied")c=null;'
    'try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||""}catch(e){}'
    'var eu=/^Europe\\//.test(tz)||/^(Atlantic\\/(Canary|Madeira|Azores|Reykjavik|Faroe)|Arctic\\/Longyearbyen)$/.test(tz);'
    'var A={ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied",wait_for_update:500};'
    'g("consent","default",Object.assign({analytics_storage:"denied",region:' + json.dumps(GA_REGIONS).replace(" ", "") + '},A));'
    'g("consent","default",Object.assign({analytics_storage:"granted"},A));'
    'if(c)g("consent","update",{analytics_storage:c});'
    'function load(){if(on)return;on=true;g("js",new Date());g("config",ID);var s=d.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtag/js?id="+ID;d.head.appendChild(s)}'
    'w.YW_GA={eu:eu,choice:c,set:function(v){this.choice=v;try{localStorage.setItem(K,v)}catch(e){}g("consent","update",{analytics_storage:v});'
    'if(v==="granted")load();else d.cookie.split(";").forEach(function(x){var n=x.split("=")[0].trim();if(/^_ga/.test(n))["",";domain=.yourworldapps.si",";domain="+location.hostname].forEach(function(m){d.cookie=n+"=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/"+m})})}};'
    'if(c==="granted"||(!c&&!eu))load()})();</script>')

def page(path, title, desc, body, hero=None, prio="0.6", scripts=(), jsonld=None, slug=None, minimal=False, playbar=True, head_extra="", sitemap=True):
    depth = path.count("/"); p = "../" * depth
    url = SITE + ("" if path == "index.html" else path.replace("index.html", ""))
    cur = path.split("/")[0] + "/" if "/" in path else path
    def _nav_a(h, t):
        href = "./" if h == "index.html" and not p else f"{p}{'' if h == 'index.html' else h}"
        if h == "index.html" and p: href = p
        attrs = f'href="{href}"'
        if h == cur: attrs += ' aria-current="page"'
        if h == "flight/": attrs += ' data-ev="flight_page" data-sec="nav"'
        if h == "gear/": attrs = 'class="nav-gear" ' + attrs + ' style="background:#FEF3C7;color:#0F172A;border:2px solid #B45309;font-weight:800"'
        return f"<a {attrs}>{t}</a>"
    nav = "".join(_nav_a(h, t) for h, t in NAV)
    slug = slug or (re.sub(r"[^a-z0-9]+", "-", path.replace(".html", "").replace("/index", "")).strip("-") or "home")
    lds = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in (jsonld or []))
    sc = "".join(f'<script src="{p}assets/{V(s)}"></script>' for s in scripts + ("site-ui.js",))
    menu = ('<nav class="nav" id="main-nav" aria-label="Main" style="display:flex;gap:4px;margin-left:auto"><a href="../">Home</a><a href="../gear/" class="nav-gear" style="background:#FEF3C7;color:#0F172A;border:2px solid #B45309;font-weight:800">Gear</a></nav>' if path in ("go/index.html", "get/index.html") else "") if minimal else f'<button type="button" class="menu-btn" aria-expanded="false" aria-controls="main-nav" aria-label="Open menu"><span class="mb-i" aria-hidden="true"></span><span class="mb-t">Menu</span></button><nav class="nav" id="main-nav" aria-label="Main">{nav}</nav>'
    bar = "" if not playbar else f'<div class="playbar" id="playbar" role="region" aria-label="Get the app"><img src="{p}assets/icon-192.png" width="36" height="36" alt=""><div class="pb-t"><b>{APP}</b><span>Free rain ETA &amp; live radar</span></div><a class="btn primary" href="{E(play_ref(slug, "stickybar"))}" target="_blank" rel="noopener">{PLAY_SVG}Get it on Google Play</a><button type="button" class="pb-x" aria-label="Dismiss">&times;</button></div>\n'

    full = title if APP in title else f"{title} | {APP}"
    ogi = OG_IMG.get(path, "og-image.png")
    doc = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(full)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{APP}"><meta property="og:title" content="{E(full)}">
<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}assets/{V(ogi)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(full)}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{SITE}assets/{V(ogi)}"><meta name="theme-color" content="#0F172A">
<meta name="apple-itunes-app" content="app-id={APPSTORE_ID}"><link rel="icon" href="{p}assets/favicon.png"><link rel="apple-touch-icon" href="{p}assets/icon-192.png">
<link rel="stylesheet" href="{p}assets/{V('site.css')}">{head_extra}<noscript><style>.top .nav{{display:flex!important;overflow-x:auto}}.menu-btn{{display:none!important}}</style></noscript>{lds}<script>window.YW_ATLAS="/assets/{V('atlas.svg')}"</script>{GA_HEAD}</head><body>
<header class="top"><div class="wrap"><a class="brand" href="{p or './'}"><img src="{p}assets/icon-192.png" width="34" height="34" alt="">{APP}</a>{menu}</div></header>
<main>{hero or ""}<div class="wrap">{body}</div></main>
<footer><div class="wrap"><div class="cols">
<div><h4>{APP}</h4><ul><li><a href="{E(play_ref(slug,"footer"))}" target="_blank" rel="noopener">Get it on Google Play</a></li><li><a href="{APPSTORE}" target="_blank" rel="noopener">Download on the App Store</a></li><li><a href="{p}features.html">Features</a></li><li><a href="{p}pricing.html">Pricing</a></li><li><a href="{p}alert-planner/">Forecast &amp; Alert Planner</a></li><li><a href="{p}trip-planner/">Weather Trip Planner</a></li><li><a href="{p}launches/">Rocket launches</a></li></ul></div>
<div><h4>Weather guides</h4><ul>{"".join(f'<li><a href="{p}guides/{g["slug"]}.html">{E(g["short"])}</a></li>' for g in GUIDES)}</ul></div>
<div><h4>More</h4><ul><li><a href="{p}gear/">Weather gear</a></li><li><a href="{p}support.html">Support</a></li><li><a href="{p}privacy.html">Privacy policy</a></li><li><a href="{p}privacy.html#website" data-cookie-settings>Cookie settings</a></li><li><a href="{p}affiliate-disclosure.html">Affiliate disclosure</a></li><li><a href="https://hunt.yourworldapps.si/" target="_blank" rel="noopener">Sister app: Your World Hunt</a></li><li><a href="{YOUTUBE}" target="_blank" rel="noopener">Watch on YouTube</a></li></ul></div>
</div><p class="fine">Forecasts and alerts are informational only, not official emergency, marine or aviation advice. Follow the National Weather Service and local officials. As an Amazon Associate I earn from qualifying purchases. &copy; {datetime.date.today().year} Your World Apps. Google Play is a trademark of Google LLC. App Store is a service mark of Apple Inc.</p></div></footer>
{bar}{sc}</body></html>'''
    doc = re.sub(r'href="' + re.escape(PLAY) + '"', f'href="{E(play_ref(slug, "inline"))}"', doc)
    out = ROOT / path; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(doc)
    if path != "404.html" and sitemap: PAGES.append((url, prio))

def hero(h1, lead="", kicker=None, extra=""):
    return f'<section class="hero"><div class="wrap">{f"<span class=kicker>{E(kicker)}</span>" if kicker else ""}<h1>{E(h1)}</h1>{f"<p class=lead>{lead}</p>" if lead else ""}{extra}</div></section>'

def hero_atlas(h1, lead, kicker):
    return f'<section class="hero"><div class="wrap"><h1 class="atl-h1"><img src="/assets/{V("atlas.svg")}" width="72" height="72" alt="">{E(h1)}</h1><p class=lead>{lead}</p></div></section>'

def cta(p, slug, text):
    return f'<div class="cta"><img src="{p}assets/icon-192.png" alt=""><div class="grow"><h3>{APP}</h3><p>{E(text)}</p></div>{store_btns(slug)}</div>'

# ---------- Your World Weather Radar Outlook ----------
BASEMAP = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&SRS=EPSG:4326&BBOX=-180,-90,180,90&WIDTH=1440&HEIGHT=720&FORMAT=image/jpeg&LAYERS=BlueMarble_ShadedRelief_Bathymetry"
PLAY_ICO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 4.5v15l12-7.5z"/></svg>'
def owo_map(lite=False):
    return f'''<div class="owo-map" id="owo-map"{' data-lite="1"' if lite else ""}><img class="owo-base" src="{E(BASEMAP)}" alt="World map" width="1440" height="720">
<div class="owo-frames"></div><div class="owo-pins"></div><div class="owo-scan" aria-hidden="true"></div>
<div class="owo-live"><i></i>LIVE <span id="owo-time">Loading satellite…</span></div></div>
<p class="owo-attr">Infrared satellite loop (colder, brighter colors mark stronger storms): GOES-East, GOES-West and Himawari via NASA GIBS. Europe, Africa and the Indian Ocean: hourly Meteosat imagery via EUMETView. Contains modified EUMETSAT Meteosat data 2026 (CC BY 4.0)<span class="owo-gt">, latest <span id="owo-ev-t"></span></span>. Storm pins: NHC, JTWC and GDACS. Typhoon data: JTWC (US Navy), public domain.</p>'''
def owo_briefing():
    return f'''<div class="owo-brief"><button type="button" class="owo-play" id="owo-play">{PLAY_ICO}<span>Play live briefing</span></button>
<p class="dim small">A 1-minute spoken rundown of the live data on this page. Your browser's own voice reads it aloud.</p><div class="owo-cap" id="owo-cap" hidden aria-live="polite"></div></div>'''
TEASERS = [
 ("🧠", "AI storm briefings", "NOW, 6–24H and 2D to 10D tabs, written for your exact spot. NOW is free; the longer windows are Premium.",
  '<div class="tabs mini"><span class="on">NOW</span><span>6–24H</span><span>2D</span><span>5D</span><span>10D</span></div><i class="sk w90"></i><i class="sk w75"></i><i class="sk w85"></i><i class="sk w60"></i>'),
 ("🌀", "Hurricane tracking", "The NHC forecast track and cone right on your radar, plus a HURRICANE briefing tab when a storm is active.",
  '<svg class="cone" viewBox="0 0 200 90"><path d="M20 70 Q90 60 180 15 L190 40 Q100 80 20 74z" fill="rgba(255,255,255,.35)"/><path d="M20 72 Q95 62 185 27" stroke="#fff" stroke-width="2.5" fill="none" stroke-dasharray="5 5"/><circle cx="20" cy="72" r="6" fill="#F59E0B"/></svg>'),
 ("🔥", "Hazard layers", "Fire, earthquake and volcano layers, plus marine, aviation and space overlays, on the same map.",
  '<div class="chips"><span>🔥 Fire</span><span>🌋 Volcano</span><span>📳 Quakes</span><span>🌊 Marine</span><span>✈️ Aviation</span><span>🚀 Launches</span></div>'),
 ("👥", "Close-One", "Pick someone and their place. When a storm hits there, the app drafts a text for you to send.",
  '<div class="bubble">⚠️ Storm warning near Mom’s place<br><i class="sk w80"></i><i class="sk w55"></i></div>'),
]
def owo_teasers(slug):
    cards = "".join(f'<div class="owo-tease"><div class="owo-prev" aria-hidden="true">{prev}<div class="owo-lock">🔒 Premium</div></div><h3>{i} {E(t)}</h3><p>{E(d)}</p></div>' for i, t, d, prev in TEASERS)
    return f'''<section class="owo-prem"><span class="kicker">Taste of Premium</span><h2>This is the free sample. The app goes deeper.</h2>
<p class="dim">Premium is ${PRICE_M}/month or ${PRICE_Y}/year through Google Play, or ${PRICE_M}/month on iPhone. The radar, alerts, cams and NOW briefing stay free.</p>
<div class="owo-tgrid">{cards}</div><div class="btns" style="justify-content:center">{play_btn(slug, "primary glow", "outlook")}{as_btn("", "outlook")}<a class="btn ghost-d" href="pricing.html">Compare Free and Premium</a></div></section>'''

SUN_CSS = '<style>.sun-sec{margin:34px 0 8px;padding:22px 18px;border-radius:24px;background:#030508;color:#DCE8F0;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace}.sun-sec h2{color:#2EE6D6;margin:0 0 4px;font-family:inherit;letter-spacing:.06em}.sun-sec .sun-lead{color:#7A8B99;margin:0 0 16px;font-size:.9rem}.sun-sec a{color:#2EE6D6}.sun-sec p,.sun-sec li,.sun-sec dd{color:#C9D6E0}.sun-sec .sun-foot,.sun-sec .sun-attr,.sun-sec .sun-lead,.sun-sec .sun-empty{color:#8A9BA9}.sun-sec .sun-lock,.sun-sec .sun-safe{color:#E8A317}.sun-top{display:grid;grid-template-columns:minmax(220px,320px) 1fr;gap:14px;align-items:start}.sun-disk{margin:0;background:#000;border-radius:16px;overflow:hidden;border:1px solid #1C3344}.sun-disk img{display:block;width:100%;height:auto;aspect-ratio:1}.sun-noimg{aspect-ratio:1;display:grid;place-items:center;color:#7A8B99;font-size:.85rem}.sun-disk figcaption{font-size:.72rem;color:#7A8B99;padding:7px 10px}.sun-disk figcaption i{display:inline-block;width:7px;height:7px;border-radius:50%;background:#FF4D5E;margin-right:6px;vertical-align:1px}.sun-disk figcaption i.off{background:#7A8B99}.sun-card{background:#0C131C;border:1px solid #1C3344;border-radius:10px;padding:12px}.sun-card h3{margin:0 0 10px;font:700 .78rem/1.2 inherit;letter-spacing:.14em;color:#2EE6D6;display:flex;justify-content:space-between;gap:8px}.sun-card h3 span{font-weight:400;letter-spacing:0;color:#7A8B99;font-size:.68rem}.sun-now{border-color:rgba(46,230,214,.45)}.sun-boxes{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.sun-box{border:1px solid;border-radius:8px;padding:8px;text-align:center;display:grid;gap:2px}.sun-box b{font-size:1.35rem}.sun-box small{font-size:.6rem;letter-spacing:.1em;color:#7A8B99}.sun-box span{font-size:.72rem}.sun-box.ok{border-color:#22E07A;color:#22E07A;background:rgba(34,224,122,.07)}.sun-box.mid{border-color:#E8A317;color:#E8A317;background:rgba(232,163,23,.08)}.sun-box.hi{border-color:#FF3B4E;color:#FF3B4E;background:rgba(255,59,78,.08)}.sun-card dl{display:grid;grid-template-columns:70px 1fr;gap:4px 8px;margin:12px 0 0;font-size:.8rem}.sun-card dt{color:#7A8B99}.sun-card dd{margin:0}.sun-plain{list-style:none;padding:0;margin:12px 0 0;display:grid;gap:5px;font-size:.78rem;color:#B8C7D3}.sun-plain b{color:#2EE6D6;margin-right:4px}.sun-foot{font-size:.68rem;color:#7A8B99;margin:10px 0 0}.sun-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin-top:12px;align-items:start}.sun-next{border-color:rgba(232,163,23,.45)}.sun-next h3{color:#E8A317}.sun-days{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.sun-day{border:1px solid #1C3344;border-radius:8px;padding:7px;display:grid;gap:2px;text-align:center}.sun-day.on{border-color:#E8A317}.sun-day small{font-size:.62rem;color:#7A8B99}.sun-day b{font-size:.9rem}.sun-day i{font-style:normal;font-weight:700;font-size:.8rem}.sun-day span{font-size:.58rem;color:#7A8B99}.sun-day i.ok{color:#22E07A}.sun-day i.mid{color:#E8A317}.sun-day i.hi{color:#FF3B4E}.sun-aur{border-color:rgba(34,224,122,.45)}.sun-aur h3{color:#22E07A}.sun-aur p{font-size:.8rem;margin:0 0 8px}.sun-lock{color:#E8A317}.sun-ecls{border-color:rgba(179,157,219,.45)}.sun-ecls h3{color:#B39DDB}.sun-ecl{display:grid;grid-template-columns:52px 1fr auto;gap:8px;align-items:baseline;padding:6px 0;border-top:1px solid #1C3344;text-decoration:none;color:#DCE8F0;font-size:.78rem}.sun-ecl:first-of-type{border-top:0}.sun-ecl small{font-size:.62rem;color:#7A8B99}.sun-ecl b{display:block;font-size:.9rem}.sun-ecl b.solar{color:#E8A317}.sun-ecl em{font-style:normal;font-size:.68rem;color:#7A8B99}.sun-ecl .k{font-size:.7rem;text-align:right}.sun-safe{color:#E8A317;font-size:.7rem;margin:8px 0 0}.sun-cta{margin-top:14px;border:1px solid rgba(46,230,214,.35);border-radius:12px;padding:16px;background:linear-gradient(180deg,#070B10,#0C131C)}.sun-cta h3{margin:0 0 6px;color:#DCE8F0;font-family:inherit}.sun-cta p{margin:0 0 10px;font-size:.8rem;color:#B8C7D3}.sun-cta ul{margin:0 0 12px;padding-left:18px;font-size:.8rem;display:grid;gap:3px}.sun-cta li::marker{content:"🔒 "}.sun-cta .btn{font-family:system-ui,-apple-system,"Segoe UI",sans-serif}.sun-attr{font-size:.68rem;color:#7A8B99;margin:12px 0 0}.sun-empty{color:#7A8B99}@media(max-width:720px){.sun-top{grid-template-columns:1fr}.sun-disk{max-width:340px;margin:0 auto;width:100%}}</style>'
SUN_SEC = '\n<section class="sun-sec" id="sun" aria-labelledby="sun-h"><h2 id="sun-h">☀️ Sun Outlook</h2><p class="sun-lead">Today\'s Sun and the space weather it\'s sending our way, from the same NOAA and NASA feeds as the app\'s Sun tab.</p>\n<div id="owo-sun"><p class="owo-empty shimmer">Loading the Sun…</p></div>\n<div class="sun-cta"><h3>See the full Sun tab in Your World Weather Radar</h3><p>Free in the app: the live Sun with active regions, space weather now, the next 3 days, eclipses visible from your location, alerts for strong (G3+) geomagnetic storms and a reminder the day before an eclipse. Premium adds:</p>\n<ul><li>A 6-hour Sun loop</li><li>Extra layers: visible light, magnetic field, corona and AIA 193</li><li>The live Sky radar animation</li><li>Aurora chance at your location, with where to look</li><li>More solar alerts: radio blackouts, radiation storms, aurora at your location and extra eclipse reminders</li></ul>\n<div class="btns">{btn}</div></div>\n<p class="sun-attr">Sun data: <a href="https://www.swpc.noaa.gov/" target="_blank" rel="noopener">NOAA SWPC</a> and <a href="https://sdo.gsfc.nasa.gov/" target="_blank" rel="noopener">NASA SDO</a> (Sun image: NASA/SDO and the AIA science team). Eclipse dates: <a href="https://eclipse.gsfc.nasa.gov/" target="_blank" rel="noopener">NASA eclipse catalog</a> (Espenak &amp; Meeus). Refreshed with each site update. Informational only, not an official warning: for alerts, follow <a href="https://www.swpc.noaa.gov/" target="_blank" rel="noopener">NOAA SWPC</a>.</p></section>\n'

YT_SHORT = ("T2bragifDqc", "The whole planet's weather in 25 seconds")
def yt_short():
    vid, t = YT_SHORT
    return f'''<section class="yt-wrap" aria-label="Video"><a class="yt-facade" href="https://www.youtube.com/shorts/{vid}" data-yt="{vid}" data-yt-title="{E(t)}" target="_blank" rel="noopener" aria-label="Play video: {E(t)}">
<img src="assets/{V(f'yt-{vid}.jpg')}" width="360" height="640" alt="" loading="lazy"><span class="yt-play" aria-hidden="true"></span></a>
<div class="yt-txt"><span class="kicker">▶ Short</span><h2>{E(t)}</h2><p class="dim">A 25-second look at the planet's weather from our YouTube channel. Nothing loads from YouTube until you tap play.</p>
<p><a href="{YOUTUBE}" target="_blank" rel="noopener">More on our YouTube channel →</a></p></div></section>'''

def outlook_page():
    sun = SUN_SEC.replace("{btn}", play_btn("outlook", "primary glow", "sun", "See the Sun tab on Google Play"))
    b = f'''<div class="owo">{owo_map()}{owo_briefing()}
<div class="owo-stats-row"><div><b id="owo-storm-n">–</b><span>active tropical cyclones</span></div><div><b id="owo-alert-n">–</b><span>severe US alerts</span></div></div>
{yt_short()}
<h2>🌀 Active tropical storms</h2><div class="owo-storms" id="owo-storms"><p class="owo-empty shimmer">Loading NHC, JTWC and GDACS…</p></div>
<p class="owo-attr">Sources: <a href="https://www.nhc.noaa.gov/" target="_blank" rel="noopener">NOAA National Hurricane Center</a> (Atlantic &amp; Pacific, refreshed with each site update; cone graphics by NHC) and <a href="https://www.gdacs.org/" target="_blank" rel="noopener">GDACS</a> (global, live; European Commission JRC &amp; UN OCHA). Typhoon data: <a href="https://www.metoc.navy.mil/jtwc/jtwc.html" target="_blank" rel="noopener">JTWC (US Navy)</a>, public domain (Western Pacific, Indian Ocean and Southern Hemisphere; refreshed with each site update). JTWC shading is the 34-kt wind area, not a cone of uncertainty. Not an official local warning: always follow official advisories and your local weather service.</p>
<h2>🚨 US severe weather alerts</h2><div id="owo-alerts" data-limit="5"><p class="owo-empty shimmer">Loading NWS alerts…</p></div>
<p class="owo-attr">Source: <a href="https://www.weather.gov/" target="_blank" rel="noopener">National Weather Service</a> (api.weather.gov), live.</p>
{SUN_CSS}{sun}
<h2 id="launches">🚀 Today's launches</h2><div class="owo-launches" id="owo-launch"><p class="owo-empty shimmer">Loading the launch schedule…</p></div>
<p class="ln-all"><a class="btn dark" href="launches/">See all launches, countdowns and pad weather →</a></p>
<h2>🌍 Today around the world</h2><div class="owo-cities" id="owo-cities"><p class="owo-empty shimmer">Loading…</p></div>
<p class="owo-attr"><span id="owo-cities-at">Airport observations (METAR).</span> Source: <a href="https://aviationweather.gov/" target="_blank" rel="noopener">NOAA Aviation Weather Center</a>.</p>
{owo_teasers("outlook")}</div>'''
    page("outlook.html", "Your World Weather Radar Outlook", "Live world weather: an animated satellite loop, active hurricanes and typhoons, US severe weather alerts and conditions in major cities, from NOAA, NWS, NASA and GDACS.",
         b, hero("Your World Weather Radar Outlook", "Live storms, warnings and weather around the globe, updated as you watch.", "🌍 Live"), "0.9", scripts=("outlook.js",))

def home_outlook():
    return f'''<section class="owo owo-home"><span class="kicker">🌍 Live now</span><h2 style="margin-top:.2em">Your World Weather Radar Outlook</h2>
<p class="dim">What the planet's weather is doing right now: storms, warnings and cities.</p>{owo_map(lite=False)}
<div class="owo-stats-row"><div><b id="owo-storm-n">–</b><span>active tropical cyclones</span></div><div><b id="owo-alert-n">–</b><span>severe US alerts</span></div></div>
<div class="owo-storms" id="owo-storms" data-limit="2"><p class="owo-empty shimmer">Loading storms…</p></div>
<div class="btns" style="justify-content:center"><a class="btn primary glow" href="outlook.html">See the full live Outlook →</a></div></section>'''

HUNT = "https://hunt.yourworldapps.si/"
def hunt_promo():
    return f'''<a class="hunt-promo" href="{HUNT}" target="_blank" rel="noopener"><div class="hp-ico" aria-hidden="true">🦌</div><div class="hp-body">
<span class="hp-kick">Sister app</span><h3>Hunt smarter with Your World Hunt</h3><ul>
<li>🧭 Hunting map with GPS return and directions</li><li>💨 Wind, barometric pressure, moon and sun times, plus deer feeding times (Premium)</li>
<li>🗺️ Trip Planner with Ask Hawk and Top spots: public refuges and private lodges near you</li><li>🎧 Guides with a Listen button, in English and Spanish</li></ul>
<span class="hp-go">Visit hunt.yourworldapps.si →</span></div></a>'''


HUNT_SHOP_SURVIVAL = "https://hunt.yourworldapps.si/shop/survival-emergency-food.html"
def shop_survival_url(placement):
    q = urllib.parse.urlencode({
        "utm_source": "weather_site",
        "utm_medium": "web",
        "utm_campaign": "survival_gear",
        "utm_content": placement,
    })
    return f"{HUNT_SHOP_SURVIVAL}?{q}"
def gear_shop_promo(placement):
    """Calm shop card for the Hunt survival page. Dismissible; no Amazon tag; GA4 via data-ev=gear_shop."""
    href = shop_survival_url(placement)
    return (
        f'<aside class="gs-promo" data-gs-promo="{E(placement)}" role="complementary" aria-label="Your World shop">'
        f'<button type="button" class="gs-x" aria-label="Dismiss this shop suggestion">&times;</button>'
        f'<a href="{E(href)}" target="_blank" rel="noopener" data-ev="gear_shop" data-placement="{E(placement)}">'
        f'<span class="kicker">Your World shop</span>'
        f"<h2>Survival &amp; emergency food</h2>"
        f"<p>Meals, water filters, and first-aid kits for a home kit.</p>"
        f'<span class="gs-go">Browse the Your World shop →</span></a></aside>'
    )

# ---------- features (from the app source; keep in sync) ----------
FEATURES = [
 ("☔", "Rain ETA", "free", "An early heads-up on when rain should reach your exact spot, worked out from live radar, with an optional notification. Included free."),
 ("📡", "Live radar", "free", "Rain in classic colors with snow kept light blue. Play the loop back and ahead, and add layers for lightning, hurricanes, fire, quakes and more."),
 ("🚨", "Weather alerts", "free", "National Weather Service alerts as compact cards, with rain and storm notifications in the background."),
 ("🧠", "AI Briefing tabs", "mix", "A short briefing for each window: NOW, 6–24H and day tabs from 2D to 10D. NOW is free; the longer windows are Premium."),
 ("📱", "On-device Gemma AI", "prem", "Optionally download Google's Gemma 3 (1B) model to write briefings on your phone. Your forecast never leaves the device, and it works offline after the download."),
 ("🌀", "Hurricane tracking", "prem", "NHC forecast track and cone on the map, plus a HURRICANE briefing tab when a storm is active."),
 ("🎥", "Weather cams", "free", "Live cameras near you from USGS, NOAA, Windy.com and WebCOOS coastal cams, plus YouTube live streams."),
 ("🛰️", "Off-Grid Safety", "free", "Save your last location and text it to emergency contacts. If your phone supports satellite texting, it can go out with no cell signal. Carrier message and data rates may apply."),
 ("👥", "Close-One", "prem", "Pick someone and their place. When a storm hits there, the app drafts a text for you to send."),
 ("🪶", "Lite mode", "free", "Gentler on older phones and slow Wi-Fi: Radar loads overlays gradually and caps heavy layers."),
]
TAG = {"free": '<span class="tag free">Free</span>', "prem": '<span class="tag prem">Premium</span>', "mix": '<span class="tag free">NOW free</span><span class="tag prem">More with Premium</span>'}
def feature_cards():
    return '<div class="grid">' + "".join(f'<div class="card"><div class="ico">{i}</div><h3>{E(t)} {TAG[k]}</h3><p>{E(d)}</p></div>' for i, t, k, d in FEATURES) + "</div>"


def flight_home():
    """Premium Track-my-flight card on the home page (right after the hero). Honest copy: estimate + US FAA."""
    return ('<a class="fl-promo" href="flight/" data-ev="flight_page" data-sec="home">'
            '<span class="fl-promo-i" aria-hidden="true">✈️</span><span class="fl-promo-b">'
            '<span class="fl-promo-k">Free on this site</span>'
            '<h2>Track my flight</h2>'
            '<p>Watch your plane live on the radar, with weather at both airports, US FAA delay programs, '
            "a plain-English delay estimate, and what to do if you're delayed.</p>"
            '<span class="fl-promo-go">Open Track my flight →</span></span></a>')

# Google Search Console site ownership (homepage meta + root HTML file).
GSC_META = '<meta name="google-site-verification" content="diLzzCKxrlEdbNNhGk8-NutdOKtYp0cP8r8gByLR47E" />'
GSC_FILE = "googled20b928d18727c1f.html"
GSC_FILE_BODY = "google-site-verification: googled20b928d18727c1f.html"

def watch_fig(p, kind, name, caption, alt, tag="", pick=None):
    img = V(f"watch/{name}")
    src = f"{p}assets/{img}"
    wh = {"aw": (416, 496), "soon": (560, 670)}[kind]
    cap = f"{E(caption)}{tag}"
    if pick:
        pressed = "true" if pick.get("on") else "false"
        return (
            f'<button type="button" class="wp-fig {kind}" data-wp-pick data-src="{src}" '
            f'data-name="{E(pick["name"])}" data-tag="{E(pick["tag"])}" data-kind="{E(pick["kind"])}" '
            f'data-alt="{E(alt)}" aria-pressed="{pressed}" aria-label="{E(alt)}">'
            f'<img src="{src}" width="{wh[0]}" height="{wh[1]}" alt="" loading="lazy">'
            f'<span class="wp-cap">{cap}</span></button>'
        )
    return (f'<figure class="wp-fig {kind}"><img src="{src}" width="{wh[0]}" height="{wh[1]}" alt="{E(alt)}" loading="lazy">'
            f'<figcaption>{cap}</figcaption></figure>')

def watch_pitch():
    return (
        '<div class="wp-offer">'
        f'<p class="trial"><span aria-hidden="true">🎁</span> Premium: 7-day free trial for new subscribers, then ${PRICE_M}/mo or ${PRICE_Y}/yr. Cancel anytime in your store account.</p>'
        '<p>Keel and Alto are free. Premium unlocks the Luxury and Field collections.</p>'
        f'<div class="btns wp-stores">{store_btns("watch", "primary", "watchpromo")}</div>'
        '</div>'
    )

def watch_coming(p):
    prem = TAG["prem"]
    return "".join([
        watch_fig(p, "soon", "soon-ignition.webp", "Ignition", "Ignition, a Premium rocket-launch countdown dial", prem),
        watch_fig(p, "soon", "soon-apogee.webp", "Apogee", "Apogee, a Premium rocket-launch countdown dial", prem),
        watch_fig(p, "soon", "soon-gantry.webp", "Gantry", "Gantry, a Premium rocket-launch countdown dial", prem),
    ])

def watch_dials(p, full=False):
    """Luxury and Field teaser (home) or the full 12-dial gallery (/watch/)."""
    free, prem = TAG["free"], TAG["prem"]
    luxury_all = [
        ("aw-keel.webp", "Keel", "Keel, a free luxury dial", free, "free"),
        ("aw-alto.webp", "Alto", "Alto, a free luxury dial", free, "free"),
        ("aw-aureole.webp", "Aureole", "Aureole, a Premium luxury dial", prem, "prem"),
        ("aw-nimbus.webp", "Nimbus", "Nimbus, a Premium luxury dial", prem, "prem"),
        ("aw-lyra.webp", "Lyra", "Lyra, a Premium luxury dial", prem, "prem"),
        ("aw-atelier.webp", "Atelier", "Atelier, a Premium luxury dial", prem, "prem"),
    ]
    field_all = [
        ("aw-recon.webp", "Recon", "Recon, a Premium Field dial", prem, "prem"),
        ("aw-sentinel.webp", "Sentinel", "Sentinel, a Premium Field dial", prem, "prem"),
        ("aw-harbor.webp", "Harbor", "Harbor, a Premium Field dial", prem, "prem"),
        ("aw-skyline.webp", "Skyline", "Skyline, a Premium Field dial", prem, "prem"),
        ("aw-orbit.webp", "Orbit", "Orbit, a Premium Field dial", prem, "prem"),
        ("aw-cutter.webp", "Cutter", "Cutter, a Premium Field dial", prem, "prem"),
    ]
    luxury = luxury_all if full else [luxury_all[0], luxury_all[2], luxury_all[3]]  # Keel, Aureole, Nimbus
    field = field_all if full else [field_all[0], field_all[4], field_all[5]]  # Recon, Orbit, Cutter
    lux_html, field_html = [], []
    for i, (fn, name, alt, tag, kind) in enumerate(luxury):
        lux_html.append(watch_fig(p, "aw", fn, name, alt, tag, {"name": name, "tag": "Free" if kind=="free" else "Premium", "kind": kind, "on": i==0}))
    for fn, name, alt, tag, kind in field:
        field_html.append(watch_fig(p, "aw", fn, name, alt, tag, {"name": name, "tag": "Free" if kind=="free" else "Premium", "kind": kind, "on": False}))
    keel = V("watch/aw-keel.webp")
    stage = (
        f'<div class="wp-stage"><img src="{p}assets/{keel}" width="416" height="496" alt="Keel, a free luxury dial" loading="lazy">'
        f'<p class="wp-stage-cap"><span class="wp-stage-name">Keel</span><span class="tag free">Free</span></p></div>'
    )
    return stage, "".join(lux_html), "".join(field_html)

def watch_platforms(sec):
    return (
        '<div class="wp-platforms">'
        '<div class="card wp-plat">'
        '<h3>Apple Watch</h3>'
        '<p>The iPhone 1.0.5 update adds an Apple Watch app with 12 dials and counting, complications, a Smart Stack widget and the Premium Field series. The Launch dials Ignition, Apogee and Gantry are live in iOS 1.0.6 (Nov 17, 2026) and 1.0.7 (Dec 3, 2026): Premium countdown dials that run full screen inside the Apple Watch app, plus a Launch complication for corner, circular, rectangular and inline spots on any Apple face, and a Smart Stack card with a live countdown.</p>'
        f'<div class="btns">{as_btn("", sec)}</div>'
        '</div>'
        '<div class="card wp-plat">'
        '<h3>Wear OS</h3>'
        '<p>The Wear OS watch app includes the same 12 faces and counting, a tile, complications and wrist weather alerts. Get it with Your World Weather Radar on Google Play.</p>'
        f'<div class="btns">{play_btn("watch", "primary", sec)}</div>'
        '</div>'
        '</div>'
    )

def watch_soon_block(p):
    return (
        '<div class="wp-soon">'
        '<p class="kicker">Now on Apple Watch</p>'
        '<h3>Ignition, Apogee and Gantry</h3>'
        '<p>These Launch dials are live on the App Store. They are Premium countdown dials that run full screen inside the Apple Watch app. They shipped in iOS 1.0.6 (live Nov 17, 2026) and are in 1.0.7 (live Dec 3, 2026). There is also a Launch complication for corner, circular, rectangular and inline spots on any Apple face, and a Smart Stack card with a live countdown.</p>'
        f'<div class="wp-grid" role="list">{watch_coming(p)}</div>'
        '</div>'
    )

def watch_promo():
    """Homepage teaser: a few live dials, with a link to the full /watch/ gallery."""
    stage, luxury, field = watch_dials("", full=False)
    return (
        '<section class="wp" id="watch" aria-labelledby="wp-h">'
        '<p class="kicker">On your wrist</p>'
        '<h2 id="wp-h">Weather on your wrist. 12 dials and counting.</h2>'
        '<p class="wp-lead">12 dials and counting on Apple Watch, and 12 faces and counting on Wear OS, with complications and a glanceable widget. The Apple Watch app is included with iPhone 1.0.5. On Android, the Wear OS watch app comes with the app on Google Play.</p>'
        f'{watch_pitch()}'
        '<div class="wp-showcase" data-wp-demo>'
        f'{stage}'
        '<div class="wp-picks">'
        '<p class="wp-hint dim small">Tap a dial to preview it.</p>'
        '<div class="wp-group"><h3>Luxury</h3><div class="wp-grid" role="list">' + luxury + '</div></div>'
        '<div class="wp-group"><h3>Field</h3><div class="wp-grid" role="list">' + field + '</div></div>'
        '</div></div>'
        '<p class="wp-seeall"><a class="btn dark" href="watch/">See all watch dials →</a></p>'
        + watch_platforms("watchpromo")
        + watch_soon_block("")
        + '</section>'
    )

def watch_page():
    """Dedicated /watch/ gallery of all 12 live dials, plus the Launch dials."""
    p = "../"
    stage, luxury, field = watch_dials(p, full=True)
    faq = (
        '<section class="wp-faq" aria-labelledby="wp-faq-h">'
        '<h2 id="wp-faq-h">Watch FAQ</h2>'
        '<h3>What is free?</h3>'
        '<p>Keel and Alto are free. Premium unlocks the rest of the Luxury collection and the Field series.</p>'
        '<h3>How much is Premium?</h3>'
        f'<p>New subscribers get a 7-day free trial, then ${PRICE_M}/mo or ${PRICE_Y}/yr on Apple Watch and Wear OS. Cancel anytime in your store account.</p>'
        '<h3>Does it work on Apple Watch and Wear OS?</h3>'
        '<p>Yes. The Apple Watch app is included with iPhone 1.0.5, with 12 dials, complications and a Smart Stack widget. The Wear OS app comes with Your World Weather Radar on Google Play, with the same 12 faces, a tile, complications and wrist weather alerts.</p>'
        '<h3>What are the Launch dials?</h3>'
        '<p>Ignition, Apogee and Gantry are live on the App Store. They are Premium countdown dials that run full screen inside the Apple Watch app. They shipped in iOS 1.0.6 (live Nov 17, 2026) and are in 1.0.7 (live Dec 3, 2026). There is also a Launch complication for corner, circular, rectangular and inline spots on any Apple face, and a Smart Stack card with a live countdown.</p>'
        '</section>'
    )
    body = (
        '<section class="wp wp-page" aria-labelledby="wp-h">'
        '<p class="wp-lead">12 dials and counting on Apple Watch, and 12 faces and counting on Wear OS, with complications and a glanceable widget.</p>'
        f'{watch_pitch()}'
        '<div class="wp-showcase wp-showcase-full" data-wp-demo>'
        f'{stage}'
        '<div class="wp-picks">'
        '<p class="wp-hint dim small">Tap a dial to preview it.</p>'
        '<div class="wp-group"><h3>Luxury</h3><div class="wp-grid" role="list">' + luxury + '</div></div>'
        '<div class="wp-group"><h3>Field</h3><div class="wp-grid" role="list">' + field + '</div></div>'
        '</div></div>'
        + watch_platforms("watchpage")
        + watch_soon_block(p)
        + faq
        + f'<div class="wp-seeall" style="margin-top:28px">{store_btns("watch", "primary", "watchpage")}</div>'
        + '</section>'
    )
    lead = "12 dials on Apple Watch and 12 faces on Wear OS, with a free Keel and Alto, Premium Luxury and Field collections, and a 7-day free trial."
    page(
        "watch/index.html",
        "Watch dials: 12 dials on Apple Watch and Wear OS",
        "12 dials and counting on Apple Watch, and 12 faces and counting on Wear OS. Keel and Alto are free. Premium unlocks the Luxury and Field collections, with a 7-day free trial, then $4.99/mo or $47.99/yr.",
        body,
        hero("Weather on your wrist. 12 dials and counting.", lead, "On your wrist"),
        "0.8", jsonld=[{'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': 'What is free?', 'acceptedAnswer': {'@type': 'Answer', 'text': 'Keel and Alto are free. Premium unlocks the rest of the Luxury collection and the Field series.'}}, {'@type': 'Question', 'name': 'Does it work on Apple Watch and Wear OS?', 'acceptedAnswer': {'@type': 'Answer', 'text': 'Yes. The Apple Watch app is included with iPhone 1.0.5, with 12 dials, complications and a Smart Stack widget. The Wear OS app comes with Your World Weather Radar on Google Play, with the same 12 faces, a tile, complications and wrist weather alerts.'}}, {'@type': 'Question', 'name': 'What are the Launch dials?', 'acceptedAnswer': {'@type': 'Answer', 'text': 'Ignition, Apogee and Gantry are live on the App Store. They are Premium countdown dials that run full screen inside the Apple Watch app. They shipped in iOS 1.0.6 (live Nov 17, 2026) and are in 1.0.7 (live Dec 3, 2026). There is also a Launch complication for corner, circular, rectangular and inline spots on any Apple face, and a Smart Stack card with a live countdown.'}}]}],
    )



HOME_DESC = "Know when rain hits your spot: a free rain ETA for your exact location, plus a live weather radar app, storm tracks and weather alerts. For iPhone and Android."
def home():
    h = f'''<section class="hero home"><div class="blip"></div><div class="wrap"><div>
<h1>Your World Weather Radar: know when rain hits your spot</h1>
<p class="lead">A free rain ETA for your exact location, plus a live weather radar app with National Weather Service alerts, AI briefings, and nearby weather cams. For iPhone and Android.</p>
<p class="hero-watch-wrap"><a class="hero-watch" href="watch/">Now on Apple Watch and Wear OS →</a></p>
<div class="home-cta">
<div class="btns home-store">{play_btn("home","primary","hero")}{as_btn("", "hero")}</div>
<a class="home-qr" href="get/" aria-label="Scan to get the app on iPhone or Android">
<span class="home-qr-card"><img src="assets/{V('qr-get.png')}" width="112" height="112" alt="QR code that opens Get Your World Weather Radar — picks Google Play or the App Store for your phone"></span>
<span class="home-qr-cap"><b>Scan with your phone</b><small>iPhone or Android</small></span>
</a>
</div>
<div class="btns home-plan"><a class="btn ghost" href="alert-planner/">Plan alerts for a day out →</a></div>
{trial_line("trial on-dark")}
<p class="small" style="color:#94A3B8">No account needed. No ads of our own, no ad tracking, and we never sell your data. Optional anonymous crash and usage reports can be turned off in Settings.</p></div>
<div class="phone"><img src="assets/{V('shot-home.jpg')}" width="300" height="533" alt="Your World Weather Radar home screen"></div></div></section>'''
    HOME_GEAR = r'''<section class="gearspot" id="gear-spotlight" aria-labelledby="gearspot-h" style="margin:28px 0 10px;background:#FFFBEB;border:2px solid #B45309;border-radius:16px;padding:22px 22px 20px;color:#0F172A"><style>.gearspot h2{color:#0F172A;margin:.2em 0 .35em}.gearspot p{color:#0F172A}.gearspot .kicker{color:#92400E;font-weight:800}.gearspot-preview{display:grid;gap:10px;grid-template-columns:repeat(3,1fr);margin:4px 0 16px}.gearspot-preview a{display:block;background:#fff;border:1px solid #CBD5E1;border-radius:12px;overflow:hidden;text-decoration:none;color:#0F172A;font-weight:700;text-align:center}.gearspot-preview a:hover{border-color:#B45309}.gearspot-preview img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover}.gearspot-preview span{display:block;padding:8px 6px;font-size:.9rem;color:#0F172A}@media(max-width:480px){.gearspot-preview span{font-size:.78rem;padding:6px 4px}}.gearspot-cats{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));margin:14px 0 18px}.gearspot-cats a{display:block;background:#fff;border:1px solid #CBD5E1;border-radius:12px;padding:12px 14px;color:#0F172A;text-decoration:none;font-weight:700}.gearspot-cats a:hover{border-color:#B45309}.gearspot-cats a span{display:block;font-weight:500;color:#1E293B;font-size:.9rem;margin-top:3px}</style><p class="kicker">Weather &amp; storm gear</p><h2 id="gearspot-h">Gear up before the next storm, and get holiday-ready</h2><p>Our weather and storm gear picks, grouped by category: NOAA weather radios, emergency kits, rain gear, and backup power and lanterns. Useful to have ready at home, and practical gifts for the holidays.</p><div class="gearspot-preview"><a href="gear/" data-ev="gear_home" data-sec="gear-preview"><img src="assets/items/station.webp?v=20261212s" width="560" height="420" loading="lazy" alt=""><span>Weather stations</span></a><a href="gear/" data-ev="gear_home" data-sec="gear-preview"><img src="assets/items/crankradio.webp?v=20261212s" width="560" height="420" loading="lazy" alt=""><span>NOAA weather radios</span></a><a href="gear/" data-ev="gear_home" data-sec="gear-preview"><img src="assets/items/powerstation.webp?v=20261212s" width="560" height="420" loading="lazy" alt=""><span>Backup power</span></a></div><div class="gearspot-cats"><a href="gear/#radios">📻 NOAA weather radios<span>Alarms for warnings, even with no cell signal or power.</span></a><a href="gear/#emergency">🔦 Emergency kits<span>Emergency kits, first aid, headlamps and lanterns.</span></a><a href="gear/#rain">☔ Rain gear<span>Umbrellas, rain jackets, boots, ponchos and dry bags.</span></a><a href="gear/#batteries">🔋 Backup power<span>Portable power stations and solar panels.</span></a></div><div class="btns" style="margin:0"><a class="btn primary" href="gear/" data-ev="gear_home" data-sec="gear-spotlight">Shop weather &amp; storm gear →</a></div><p class="small" style="margin:12px 0 0;color:#1E293B">Gear links go to Amazon. As an Amazon Associate I earn from qualifying purchases.</p></section>'''
    b = f'''{HOME_GEAR}{watch_promo()}{flight_home()}{sun_feature()}{ftl_home()}{home_outlook()}<h2>Everything you need when the weather turns</h2><p class="dim">Most of the app is free. Premium adds longer briefings, hurricane and hazard trackers, and Close-One.</p>{feature_cards()}
<div class="split" style="margin-top:40px"><div><h2 style="margin-top:0">An AI briefing for each part of the forecast</h2>
<div class="tabs"><span class="on">NOW</span><span>6–24H</span><span>2D</span><span>3D</span><span>4D</span><span>5D</span><span>7D</span><span>10D</span></div>
<p>Tap a tab and get a short, plain-English summary of that window. Built-in briefings are written on your phone from forecast data. With Premium you can download Gemma to write them on-device, or use your own AI provider key.</p>
<h2>Radar you can actually read</h2><p>Classic rain colors, snow that stays light blue, and a timeline you can scrub. Turn on lightning, hurricane, fire or earthquake layers only when you need them.</p></div>
<div class="shot"><img src="assets/{V('app-radar.jpg')}" width="320" height="569" alt="Radar screen with live rain over Richmond, Virginia, and the loop timeline" loading="lazy"></div></div>
<div class="split" style="margin-top:20px"><figure style="margin:0;justify-self:center;max-width:280px"><div class="shot" style="max-width:280px"><img src="assets/{V('app-cams.jpg')}" width="600" height="1398" alt="The app's Cams view: live webcams near Reykjavik, Iceland, with thumbnails credited to Windy" loading="lazy"></div><figcaption class="dim small" style="text-align:center;margin-top:8px">In the app: live cams near you (Reykjavik, Iceland shown). Webcam images via Windy.</figcaption></figure>
<div><h2 style="margin-top:0">Weather cams near you, free</h2><p>Real camera views from USGS, NOAA, Windy.com and <strong>WebCOOS</strong> coastal cams (SECOORA / NOAA IOOS), plus YouTube live streams. Coastal imagery courtesy of WebCOOS.</p>
<h2>Off-Grid Safety, free for everyone</h2><p>When you're out of signal near a severe alert, the app helps you text your saved location to your emergency contacts. If your phone supports satellite texting, it can go out by satellite. Use Emergency SOS or call 911 first. <em>Satellite texting may require a compatible plan. Carrier message and data rates may apply.</em></p></div></div>
<h2>Plan ahead</h2><div class="grid">
<a class="card" href="alert-planner/" style="text-decoration:none"><div class="ico">🔔</div><h3>Forecast &amp; Alert Planner</h3><p>Tell us the place, activity and dates. You get a link and QR code that open the plan in the app.</p></a>
<a class="card" href="trip-planner/" style="text-decoration:none"><div class="ico">🧳</div><h3>Weather Trip Planner</h3><p>Destination, dates and how you're traveling, in one link for your phone.</p></a>
<a class="card" href="guides/" style="text-decoration:none"><div class="ico">📚</div><h3>Weather guides</h3><p>Reading radar, watches vs. warnings, hurricanes, lightning and more, sourced from NWS and NOAA.</p></a></div>
{gear_shop_promo("home")}{hunt_promo()}{cta("", "home", "Free on Google Play and the App Store. Premium is $" + PRICE_M + "/month or $" + PRICE_Y + "/year on Android, $" + PRICE_M + "/month on iPhone.")}'''
    ld = [{"@context": "https://schema.org", "@type": "MobileApplication", "name": APP, "operatingSystem": "Android, iOS 17.0+", "applicationCategory": "WeatherApplication",
           "author": ORG,
           "description": "A free rain ETA for your exact location, plus a live weather radar app, storm tracks and weather alerts. For iPhone and Android.",
           "installUrl": [APPSTORE, PLAY],
           "sameAs": [PLAY, APPSTORE], "url": SITE,
           "screenshot": [SITE + "assets/shot-home.jpg", SITE + "assets/app-radar.jpg"],
           "offers": [{"@type": "Offer", "price": "0", "priceCurrency": "USD"}]},
          dict({"@context": "https://schema.org"}, **ORG),
          {"@context": "https://schema.org", "@type": "WebSite", "name": APP, "url": SITE, "publisher": ORG}]
    page("index.html", f"{APP}: Rain ETA & Weather Radar App", HOME_DESC, b, h, "1.0", jsonld=ld, scripts=("outlook.js", "teaser.js"), head_extra=SHOW_CSS()+HOME_QR_CSS+GSC_META)

def features():
    b = f'''<div class="trial-box">{trial_line("trial")}<p class="dim small">Everything marked Free is included free, with no subscription.</p></div>''' + feature_cards() + f'''<h2>Also in the app</h2><ul>
<li>Forecasts from several weather models, with how much they agree</li><li>Marine data: water temperature, waves, buoys and NOAA tides (Premium)</li>
<li>Aviation, boating and space overlays, including rocket launches (Premium)</li><li>Fire, earthquake and volcano layers (Premium)</li></ul>
<div class="callout">Forecasts and alerts are informational only. They aren't official emergency, marine or aviation advice. Follow the NWS and local officials.</div>{cta("", "features", "Get the free app on Google Play or the App Store. " + TRIAL)}'''
    page("features.html", "Features", "Every feature in Your World Weather Radar: radar, alerts, AI briefings, Gemma on-device AI, hurricane tracking, weather cams, Off-Grid Safety and Lite mode.", b, hero("Features", "What's free, what's Premium, and how each part works.", "The app"), "0.8")

def pricing():
    b = f'''<div class="prices"><div class="price"><h3>Free</h3><div class="amt">$0</div><ul><li>Live radar</li><li>NWS alerts and rain/storm notifications</li><li>NOW AI briefing</li><li>Nearby weather cams</li><li>Off-Grid Safety</li><li>Lite mode</li></ul></div>
<div class="price"><h3>Premium monthly</h3><div class="amt">${PRICE_M}<span class="per"> / month</span></div><ul><li>6–24H and 2D–10D AI briefings</li><li>On-device Gemma AI</li><li>Hurricane and hazard trackers</li><li>Close-One</li><li>Marine, aviation and space overlays</li></ul></div>
<div class="price best"><h3>Premium yearly</h3><div class="amt">${PRICE_Y}<span class="per"> / year</span></div><ul><li>Everything in Premium</li><li>Billed once a year</li></ul></div></div>
<p class="dim small">Prices in USD, billed through Google Play. Prices in other countries are set by Google Play in local currency. Manage or cancel any time in Google Play → Payments &amp; subscriptions. On iPhone, Premium is ${PRICE_M}/month with a 7-day free trial (no yearly plan yet), billed by Apple. Manage it in Settings → your name → Subscriptions. The iPhone app needs iOS 17 or later.</p>{cta("", "pricing", "Download free on Google Play or the App Store.")}'''
    page("pricing.html", "Pricing", f"Your World Weather Radar is free on Android and iPhone. Premium is ${PRICE_M} per month or ${PRICE_Y} per year through Google Play, or ${PRICE_M} per month on iPhone.", b, hero("Simple pricing", "Free to download. Premium unlocks the deeper forecast tools.", "Pricing"), "0.8")

def privacy():
    src = (Path(__file__).parent / "privacy_source.html").read_text()
    inner = re.search(r"<body>(.*)</body>", src, re.S).group(1)
    inner = re.sub(r"<h1>.*?</h1>", "", inner, count=1, flags=re.S)
    b = '<div class="article" style="margin-top:24px">' + inner + f'<h2 id="website">This website</h2><p>This website (not the app) uses <strong>Google Analytics 4</strong> to count visits and clicks, including taps on the Google Play link. It sets first-party cookies (<code>_ga</code> and <code>_ga_*</code>) to tell new visits from returning ones. Google processes this data for us under <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google&#39;s privacy policy</a>, including your IP address and browser details, as with any website you visit. We don&#39;t use it for ads or ad personalization: ad storage and ad signals are always turned off. Visitors in the EU, the UK and Switzerland are asked first: if your device is set to a European time zone, you see a short banner and Google Analytics doesn&#39;t load until you tap Allow, and if Google places you in those countries, it sets no analytics cookies unless you allow them (Google may still receive basic visit counts without cookies). You can change your choice at any time with the <a href="#website" data-cookie-settings>Cookie settings</a> link in the footer; choosing No thanks stops Google Analytics from loading and removes its cookies. You can also use Google&#39;s <a href="https://tools.google.com/dlpage/gaoptout" target="_blank" rel="noopener">opt-out browser add-on</a>.</p><p>The live Outlook (on the home page and the Outlook page) loads some data straight from public sources in your browser: satellite imagery and the world map from NASA GIBS and EUMETSAT, storm events from GDACS and US alerts from the National Weather Service, so those services receive your IP address, as with any website you visit. Hurricane data from the National Hurricane Center, typhoon and cyclone warnings from the U.S. Navy&#39;s Joint Typhoon Warning Center (JTWC), airport observations, the launch schedule, and the Sun Outlook&#39;s NOAA Space Weather Prediction Center data and NASA Solar Dynamics Observatory Sun image are fetched by our site every few hours and served from this site, so viewing them doesn&#39;t contact those agencies. The Sun Outlook&#39;s eclipse dates are a fixed list from NASA&#39;s eclipse catalog, built into the page. The Outlook page includes a YouTube video. Nothing is loaded from YouTube until you tap play. When you do, the video loads from YouTube in privacy-enhanced mode (youtube-nocookie.com), so YouTube receives your IP address and may set cookies or similar storage under <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google&#39;s privacy policy</a>. The Android app\'s optional, anonymous usage and crash reports (Google Firebase) are described above.</p><p id="trip-planner">Trip Planner: when you plan a trip, your browser fetches the forecast for your destination. US places come from the National Weather Service (api.weather.gov), straight from your browser, so the National Weather Service receives your IP address, as with any website you visit. Other places come from MET Norway through our forecast relay, which does not pass your IP address to MET. The relay runs on Cloudflare, which handles your connection to it. Only the destination&#39;s coordinates are sent, never your name or account. Your last trip is remembered on this device only.</p><p class="dim small">The app policy above mirrors the policy shown inside the app. Questions or deletion requests: <a href="mailto:{PRIVACY_MAIL}">{PRIVACY_MAIL}</a>.</p></div>'
    page("privacy.html", "Privacy Policy", "Privacy policy for Your World Weather Radar: what leaves your phone, who receives it, and why.", b, hero("Privacy Policy", f"{APP} for Android and iPhone", "Privacy"), "0.4")

def support():
    b = f'''<div class="grid" style="margin-top:24px"><div class="card"><div class="ico">✉️</div><h3>Email support</h3><p><a href="mailto:{SUPPORT}">{SUPPORT}</a></p><p class="dim small">Tell us your phone model, Android version and app version (Settings → About).</p></div>
<div class="card"><div class="ico">🔒</div><h3>Privacy and data deletion</h3><p><a href="mailto:{PRIVACY_MAIL}">{PRIVACY_MAIL}</a></p><p class="dim small">See the <a href="privacy.html">privacy policy</a>.</p></div>
<div class="card"><div class="ico">💳</div><h3>Subscriptions</h3><p>On Android, Premium is billed by Google Play: manage or cancel it in Google Play → Payments &amp; subscriptions. On iPhone, it's billed by Apple: manage it in Settings → your name → Subscriptions.</p></div></div>
<h2>Common questions</h2>
<h3>Alerts aren't arriving on time</h3><p>Check that notifications are allowed for the app, and let it ignore battery optimization when it asks. Some phones delay background work.</p>
<h3>The radar is slow on my phone</h3><p>Turn on <strong>Lite mode</strong> in Settings. Radar then loads overlays gradually and caps the heavy layers.</p>
<h3>How does Off-Grid satellite texting work?</h3><p>The app saves your last location and opens a text to your emergency contacts. Your phone and carrier handle satellite sending, if your phone supports it. Satellite texting may require a compatible plan, and carrier message and data rates may apply. In an emergency, use Emergency SOS or call 911 first.</p>
<h3>Do I need an account?</h3><p>No. The app has no accounts.</p>'''
    page("support.html", "Support", "Get help with Your World Weather Radar.", b, hero("Support", "We read every message.", "Help"), "0.5", jsonld=[{'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': "Alerts aren't arriving on time", 'acceptedAnswer': {'@type': 'Answer', 'text': 'Check that notifications are allowed for the app, and let it ignore battery optimization when it asks. Some phones delay background work.'}}, {'@type': 'Question', 'name': 'The radar is slow on my phone', 'acceptedAnswer': {'@type': 'Answer', 'text': 'Turn on Lite mode in Settings. Radar then loads overlays gradually and caps the heavy layers.'}}, {'@type': 'Question', 'name': 'How does Off-Grid satellite texting work?', 'acceptedAnswer': {'@type': 'Answer', 'text': 'The app saves your last location and opens a text to your emergency contacts. Your phone and carrier handle satellite sending, if your phone supports it. Satellite texting may require a compatible plan, and carrier message and data rates may apply. In an emergency, use Emergency SOS or call 911 first.'}}, {'@type': 'Question', 'name': 'Do I need an account?', 'acceptedAnswer': {'@type': 'Answer', 'text': 'No. The app has no accounts.'}}]}])

def disclosure():
    page("affiliate-disclosure.html", "Affiliate disclosure", "How affiliate links work on this site.",
         '<div class="article" style="margin-top:24px"><p>Some links in the Gear section are Amazon affiliate links (tag <code>yourworldapps-20</code>). If you buy through them, we may earn a commission at no extra cost to you. <strong>As an Amazon Associate I earn from qualifying purchases.</strong></p><p>We don\'t show prices, ratings or reviews, because they change. Always check the details on the retailer\'s site. Deal headlines come from the public Slickdeals RSS feed and aren\'t endorsements.</p></div>',
         hero("Affiliate disclosure"), "0.2")

# ---------- guides ----------
BYSLUG = {g["slug"]: g for g in GUIDES}
def related(g):
    r = [BYSLUG[x] for x in g.get("related", []) if x in BYSLUG]
    return ('<h2 data-nolisten>Related guides</h2><div class="grid">' + "".join(f'<a class="card" href="{x["slug"]}.html" style="text-decoration:none"><div class="ico">{x["emoji"]}</div><h3>{E(x["short"])}</h3></a>' for x in r) + "</div>") if r else ""
GEAR_CALLOUTS = {'hurricane-preparedness': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 Building your hurricane kit?</strong> See our picks for <a href="../gear/#radios">NOAA weather radios</a>, <a href="../gear/#emergency">emergency kits, lanterns and power banks</a>, and <a href="../gear/#generators">generators</a>. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'lightning-safety': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 After the storm</strong> If lightning knocks out power, a <a href="../gear/#radios">NOAA weather radio</a>, <a href="../gear/#emergency">lanterns and headlamps</a> keep you informed and able to see. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'off-grid-emergency-weather': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 Packing for off-grid?</strong> Browse <a href="../gear/#radios">NOAA weather radios</a>, <a href="../gear/#emergency">power banks, headlamps and emergency kits</a>, and <a href="../gear/#batteries">portable power stations</a>. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'flood-safety-turn-around': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 Get ready before flood season</strong> Keep a <a href="../gear/#radios">NOAA weather radio</a> and an <a href="../gear/#emergency">emergency kit</a> ready, and check out <a href="../gear/#rain">rain gear and dry bags</a>. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'thunderstorm-lightning-safety': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 Ready for severe storms?</strong> A <a href="../gear/#radios">NOAA weather radio</a> and <a href="../gear/#emergency">lanterns, headlamps and power banks</a> help when storms knock out power. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'tornado-watch-vs-warning': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 More than one way to get warnings</strong> See our <a href="../gear/#radios">NOAA weather radio</a> picks, plus <a href="../gear/#emergency">emergency kits and lights</a> for your shelter spot. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>', 'watch-vs-warning': '<aside class="gear-callout" aria-label="Weather gear" style="margin:22px 0;padding:14px 18px;background:#FFFBEB;border:1px solid #FDE68A;border-left:5px solid #B45309;border-radius:12px;color:#0F172A"><p style="margin:0;color:#0F172A"><strong>🎒 Getting alerts</strong> A <a href="../gear/#radios">NOAA weather radio</a> is one more way to get warnings, even when the power or cell signal is out. <a href="../gear/" style="font-weight:700">See all weather &amp; storm gear →</a></p></aside>'}
def guides():
    cards = "".join(f'<a class="card" href="{g["slug"]}.html" style="text-decoration:none"><div class="ico">{g["emoji"]}</div><h3>{E(g["short"])}</h3><p>{E(g["desc"])}</p></a>' for g in GUIDES)
    page("guides/index.html", "Weather Guides", "Plain-English weather safety guides sourced from the National Weather Service and NOAA.", f'<div class="grid" style="margin-top:24px">{cards}</div>', hero("Weather guides", "Short, practical and sourced from the National Weather Service and NOAA.", "Learn"), "0.8")
    for g in GUIDES:
        src = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{E(t)}</a></li>' for t, u in g["sources"])
        shop = gear_shop_promo("emergency_kit") if g["slug"] == "weather-emergency-kit" else ""
        body = (f'<div class="listen" data-listen=".article" hidden></div><div class="article"><p class="crumbs"><a href="../">Home</a> / <a href="./">Guides</a> / {E(g["short"])}</p>{g["body"]}'
                f'{shop}{GEAR_CALLOUTS.get(g["slug"], "")}{related(g)}{cta("../", "guide-" + g["slug"], g["app"])}<h2 data-nolisten>Sources</h2><ul class="sources">{src}</ul>{hunt_promo()}<p class="dim small">Last reviewed {datetime.date.today():%B %Y}. General information only; follow official guidance in an emergency.</p></div>')
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "description": g["desc"], "author": {"@type": "Organization", "name": "Your World Apps"},
               "dateModified": datetime.date.today().isoformat(), "mainEntityOfPage": SITE + f'guides/{g["slug"]}.html'}]
        page(f'guides/{g["slug"]}.html', g["title"], g["desc"], body, hero(g["title"], "", "Guide"), "0.7", jsonld=ld, scripts=("listen.js",))

# ---------- gear ----------
def amz(q): return f"https://www.amazon.com/s?k={enc(q)}&tag={AMZ_TAG}"
def amz_dp(asin): return f"https://www.amazon.com/dp/{asin}?tag={AMZ_TAG}"  # verified product page
import gearart, gearimg
# (section id, title, intro, tone, [(art, product name, note[, asin, label])]). Real named products; links are Amazon searches for the exact name,
# or the product page when an ASIN is given (all sections; ASINs checked on amazon.com 2026-10-22, rechecked 2026-10-26, 2026-11-03 and 2026-11-16). "Best value" = list-price/typical-price discount >=20% verified that day. Labels are our picks; never prices.
GEAR = [
 ("rain", "☔ Rain gear", "Stay dry from the driveway to the trailhead.", "rain", [
   ("umbrella", "Repel windproof travel umbrella", "Compact auto open/close umbrella built for wind.", "B0160HYB8S", "Best value"),
   ("umbrella", "totes compact auto open umbrella", "Classic auto open/close folding umbrella.", "B071CWYNNW", "Best value"),
   ("jacket", "Columbia men's Watertight II rain jacket", "Packable waterproof shell for everyday rain.", "B0FYHTD33N", "Best value"),
   ("boots", "Hunter women's Original Tall rain boot", "Tall waterproof rubber rain boot.", "B01DJ3S8F8", "Best value"),
   ("boots", "KEEN men's Targhee 4 waterproof hiking boot", "Waterproof mid hiker for wet trails.", "B0CNF7PV5T", "Best value"),  # normal label: Top pick
   ("jacket", "Frogg Toggs Ultra-Lite2 rain suit", "Budget jacket and pants set that packs small.", "B07VZH1GSG", "Best value"),  # normal label: Budget pick
   ("jacket", "Marmot men's PreCip Eco rain jacket", "Lightweight waterproof, breathable jacket for hiking.", "B0CMRS1Q55", ""),
   ("drybag", "Earth Pak waterproof dry bag", "Roll-top bag with shoulder strap.", "B06XD2N14J", "Top pick"),
   ("boots", "XTRATUF men's 6 inch ankle deck boot", "Waterproof rubber boot for docks, boats and puddles.", "B074NGKL9G", ""),
   ("poncho", "Frogg Toggs Ultra-Lite2 poncho", "Covers you and a small pack.", "B00DIGKQH0", "Budget pick"),
   ("drybag", "Sea to Summit Lightweight Dry Bag", "Keeps phone, clothes and papers dry.", "B0BVWG3DGM", ""),
   ("poncho", "Sea to Summit Ultra-Sil Nano Tarp-Poncho", "Works as a poncho, pack cover or small shelter tarp.", "B00HUL25Q4", "Premium pick"),
 ]),
 ("radios", "📻 NOAA weather radios", "Alarms for warnings even with no cell signal or power.", "gear", [
   ("radio", "Midland WR120B NOAA weather radio", "Desktop alert radio with SAME county coding.", "B00176T9OY", "Budget pick"),
   ("radio", "Midland ER310 emergency crank radio", "Hand-crank and solar NOAA radio with flashlight.", "B015QIC1PW", "Top pick"),
   ("radio", "Midland WR400 NOAA weather radio", "Larger tabletop alert radio with SAME and battery backup.", "B071HFV836", ""),
   ("radio", "Kaito KA500 hand crank weather radio", "Hand-crank, solar, USB or AA power, with NOAA alerts and a phone charger.", "B001F0MNRM", "Premium pick"),
 ]),
 ("stations", "🏠 Weather stations & instruments", "Your own readings for your own yard.", "gear", [
   ("thermo", "ThermoPro TP50 thermometer hygrometer", "Indoor temperature and humidity.", "B01H1R0K68", "Best value"),
   ("gauge", "AcuRite wireless digital rain gauge", "Self-emptying collector reads rainfall on an indoor display.", "B004V1XJW0", ""),
   ("lightning", "AcuRite 02020 portable lightning detector", "Counts strikes and estimates storm distance, up to 25 miles.", "B00EO1H3X8", ""),
   ("station", "Ambient Weather WS-2902 weather station", "Wi-Fi station with outdoor sensor array.", "B01N5TEHLI", "Top pick"),
   ("station", "AcuRite Iris 5-in-1 weather station", "Wind, rain, temperature and humidity on a color display.", "B00N1XCA9M", ""),
   ("station", "Davis Instruments Vantage Vue weather station", "Integrated wireless sensor suite.", "B00481TX32", "Premium pick"),
   ("gauge", "AcuRite 5 inch magnifying rain gauge", "Simple clear gauge for the yard.", "B000A3IMP2", "Budget pick"),
   ("thermo", "Govee H5075 thermometer hygrometer", "Bluetooth temperature and humidity logger.", "B07Y36FWTT", ""),
   ("anemo", "Kestrel 3000 pocket weather meter", "Handheld wind, temperature and humidity.", "B001JEPJZ2", "Premium pick"),
   ("anemo", "BTMETER BT-100 handheld anemometer", "Pocket wind speed meter.", "B07J64TCBQ", "Budget pick"),
 ]),
 ("emergency", "🔦 Emergency & power", "For outages, storms and trips past the edge of coverage.", "power", [
   ("kit", "Ready America 70280 emergency kit", "2-person, 3-day backpack with food, water and supplies.", "B000FJQQVI", "Best value"),
   ("light", "Energizer WeatheReady PRO-360 LED lantern", "Battery lantern for power outages.", "B01N5MBY3J", "Best value"),
   ("power", "Anker 10,000mAh power bank", "Slim pocket charger for phones.", "B0D5CLSMFB", "Best value"),  # normal label: Budget pick
   ("light", "Black Diamond Spot 400 headlamp", "Hands-free light, rated waterproof.", "B0H1R7G7VN", "Top pick"),
   ("power", "Jackery Explorer 300 portable power station", "Runs small devices and charges phones in outages.", "B082TMBYR6", ""),
   ("kit", "First Aid Only 298 piece first aid kit", "All-purpose first-aid kit.", "B000069EYA", "Safety pick"),
 ]),
 ("generators", "⚡ Generators & generator safety", "Keep the fridge, lights and phones going through a long outage.", "power", [
   ("power", "Westinghouse iGen5000DFc dual fuel inverter generator", "Gas or propane, remote electric start, quiet inverter power.", "B099KSY4XG", "Best value"),
   ("power", "Champion 25 ft 30 amp generator power cord", "L14-30 cord for a manual transfer switch your electrician installs.", "B076HQ2THC", "Best value"),  # normal label: none
   ("power", "PowerSmart 2500 watt inverter generator", "Light gas inverter for the basics: fridge, lights, chargers.", "B089FDFDH5", "Budget pick"),
   ("power", "Champion 4000-watt dual fuel inverter generator", "Gas or propane, RV ready, a step up in power.", "B0D6SQR1L1", "Top pick"),
   ("power", "Honda EU2200i inverter generator", "Quiet, proven 2200 W gas inverter.", "B079YF1HF6", "Premium pick"),
   ("power", "Kidde battery carbon monoxide alarm", "A CO alarm on every level is a must if you run a generator.", "B004Y6V5CI", "Safety pick"),
   ("power", "HUANCHAIN 50 ft 12 gauge outdoor extension cord", "Heavy-duty cord so the generator can sit well away from the house.", "B09WR4ZHRD", ""),
 ]),
 ("batteries", "🔋 Power stations & solar", "Quiet battery backup you can run indoors. Recharge from the wall, a car or the sun.", "power", [
   ("power", "EcoFlow 220W bifacial portable solar panel", "Folding panel to recharge a power station when the grid is down.", "B09TKM8PBQ", "Best value"),  # normal label: none
   ("power", "Anker SOLIX C1000 portable power station", "1,056 Wh LiFePO4 battery, 1800 W AC output.", "B0C5C89QKZ", ""),
   ("power", "EcoFlow RIVER 3 portable power station", "Small 245 Wh unit for phones, lights and a router.", "B0DB1S36YP", "Budget pick"),
   ("power", "Jackery Explorer 1000 v2 portable power station", "1,070 Wh LiFePO4 battery, 1500 W AC output.", "B0D7PPG25F", "Top pick"),
   ("power", "BLUETTI AC180 portable power station", "1,152 Wh LiFePO4 battery, 1800 W AC output.", "B0C1SMJTDT", ""),
 ]),
 ("solarcables", "☀️ Solar cables & connectors", "Hook a portable panel to a power station, extend the run, or branch two panels.", "power", [
   ("solarcable", "Vansdon 10AWG XT60 solar cable, 50 ft", "10 AWG cable with solar (MC4-style) plugs on one end and XT60 on the other, to charge a portable power station. Other lengths are on the product page.", "B0DSKHW19P", "Top pick"),
   ("solarcable", "Renogy 20 ft 10AWG solar extension cables", "A red and black pair of 20 ft 10 AWG leads with male and female connectors, to put more space between a panel and the rest of the system.", "B07Z8YCR68", "Best value"),
   ("solarcable", "TEMCo 10 AWG solar extension cable, 50 ft red and black", "A 50 ft red plus 50 ft black 10 AWG pair with Staubli MC4 connectors for a longer run.", "B071DXN1WH", "Premium pick"),
   ("mc4kit", "iCrimp solar MC4 crimping tool kit", "Crimper, cutter, stripper and solar connector spanners for putting connectors on 10–14 AWG solar cable.", "B07BFT3B4V", ""),
   ("adapter", "PAEKQ 10AWG MC4 to Anderson adapter, 1.6 ft", "Short 10 AWG adapter from MC4 panel leads to an Anderson port on a power station. Check polarity on your gear before you plug in.", "B09PG38HFL", ""),
   ("ybranch", "BougeRV solar Y-branch connectors, 1 pair", "A 2-to-1 Y pair (one FMM and one MFF) for wiring two solar panels in parallel.", "B07DJ5PHSB", ""),
 ]),
 ("outage", "🔌 Outage backup for home & phone", "Keep Wi-Fi, phones and lights on when the power flickers or fails.", "power", [
   ("light", "Glocusent rechargeable LED lantern", "Bright rechargeable lantern that can also charge a phone.", "B0FL22QSGP", ""),
   ("power", "INIU 20000mAh power bank", "Slim 20,000 mAh charger to keep phones going.", "B0FX7T4H7D", "Budget pick"),
   ("power", "CyberPower CP1500PFCLCD UPS battery backup", "Bigger sine-wave UPS for a computer plus network gear.", "B00429N19W", ""),
   ("power", "APC BE600M1 UPS battery backup", "Keeps a modem and router online through short outages.", "B01FWAZEIU", "Top pick"),
 ]), ("cbaudio", "📻 CB radio to phone audio", "Hear CB road and weather chatter through your phone with a wired kit. Pages checked on amazon.com 2026-10-28.", "gear", [
   ("cord", "StarTech USB-C to 3.5mm headset adapter (USBCAUDIO2)", "USB-C sound card with a real TRRS mic input that Android phones accept.", "B0DSGCMRLF", "Kit part 1"),
   ("cord", "StarTech 3.5mm headset splitter (MUYHSMFF)", "Splits the TRRS jack into separate mic and headphone ports. Use the mic port.", "B078NRG76S", "Kit part 1b"),
   ("cord", "Amazon Basics 3.5mm male to male aux cable, 4 ft", "Runs from the CB's EXT SP jack to the isolator.", "B00NO73MUQ", "Kit part 2"),
   ("cord", "Cable Matters 3.5mm ground loop noise isolator", "Cuts engine whine and hum between the CB and the phone.", "B08G9J74VX", "Kit part 3"),
   ("radio", "Uniden PRO520XL compact CB radio", "Small 40-channel CB with a built-in external speaker jack.", "B00004VXNI", "Compact pick"),
   ("radio", "Midland 75-822 CB radio", "40-channel CB that works mobile or handheld, with an external speaker jack.", "B00000K2YR", ""),
   ("radio", "Cobra 29 LTD Classic CB radio", "Classic full-size 40-channel CB with an external speaker jack on the back.", "B0BVGTZCLB", "Top pick"),
   ("radio", "Uniden Bearcat 980 SSB CB radio", "40-channel CB with sideband, NOAA weather channels and a rear EXT SP jack.", "B007B5ZAES", "Premium pick"),
   ("radio", "Uniden Bearcat 880 CB radio", "40-channel CB with NOAA weather channels and an external speaker jack.", "B006TA2F1M", ""),
 ]),
]
GEN_SAFETY = ('<p class="callout"><strong>Generator safety:</strong> Run a generator outdoors only, far from windows, doors and vents. '
              'Never run one indoors, in a garage, basement or shed, even with the door open. Exhaust has carbon monoxide, which you can\'t see or smell. '
              'Never plug a generator into a wall outlet; use extension cords or a transfer switch installed by a licensed electrician.</p>')
CB_AUDIO = ('<p class="callout"><strong>How it connects:</strong> Plug the cable into the CB\'s EXT SP (external speaker) jack, through the isolator, into the splitter\'s mic port, then the USB-C adapter into your phone. '
            'It works with most CBs that have an EXT SP jack. Start with the CB volume low and turn it up slowly. Every CB also needs an antenna.</p>')
SOLAR_CABLES = ('<p class="callout"><strong>Match the plugs:</strong> Many portable panels use MC4 connectors. Many power stations take XT60 or Anderson. Confirm the ports and polarity on your gear before you buy.</p>')
def gear():
    jump = '<div class="tabs" style="margin-top:18px">' + "".join(f'<a href="#{sid}" class="btn" style="padding:7px 14px;font-size:.85rem">{E(t)}</a>' for sid, t, *_ in GEAR) + "</div>"
    secs = ""; seen = set()
    def gid(k, n):  # anchor on the first card of each image key, e.g. /gear/#g-jacket (Trip Planner gear card links here)
        g = gearimg.key(k, n)
        if g in seen: return ""
        seen.add(g); return f' id="g-{g}"'
    def card(k, n, d, asin="", label=""):
        tag = f'<i class="pc-tag">{E(label)}</i>' if label else ""
        return (f'<a class="pcard"{gid(k, n)} href="{E(amz_dp(asin) if asin else amz(n))}" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art">{gearimg.art(k, tone, n)}</span>'
                f'<span class="pc-body">{tag}<b>{E(n)}</b><span>{E(d)}</span><em>See on Amazon →</em></span></a>')
    for sid, title, sub, tone, items in GEAR:
        safety = GEN_SAFETY if sid == "generators" else CB_AUDIO if sid == "cbaudio" else SOLAR_CABLES if sid == "solarcables" else ""
        secs += f'<h2 id="{sid}">{E(title)}</h2><p class="dim">{E(sub)}</p>{safety}<div class="pgrid">' + "".join(card(*it) for it in items) + "</div>"
        if sid == "outage": secs += gear_shop_promo("gear")
    deals = load_deals()
    # Storm-power deals can be older than the newest rain/radio headlines, so the newest generator, power station and
    # UPS battery backup deal each keep a slot in the 12 shown; the rest fill by date. Same filters and age limit as every other deal.
    pw = [d for d in (next((d for d in deals if rx.search(d["title"])), None) for rx in STORM_POWER) if d]
    deals = sorted(pw + [d for d in deals if d not in pw][:12 - len(pw)], key=lambda d: d["posted"], reverse=True)
    dl = "".join(f'<div class="deal"><a href="{E(d["link"])}" target="_blank" rel="nofollow noopener">{E(d["title"])}</a><time>{E(d["posted"][:10])}</time></div>' for d in deals[:12])
    dsec = f'<h2 id="deals">🔥 Weather &amp; emergency deals</h2><p class="dim small">Latest matching headlines from the Slickdeals RSS feed, refreshed when the site is built. Prices and availability change fast.</p><div class="card">{dl}</div>' if dl else ""
    GIFT_PICKS = r'''<section class="gift-picks" id="gifts" aria-labelledby="gifts-h" style="margin:22px 0 6px;padding:18px 18px 20px;background:#FFFBEB;border:2px solid #B45309;border-radius:16px;color:#0F172A"><style>.gift-picks .pgrid{grid-template-columns:repeat(2,1fr)}@media(min-width:900px){.gift-picks .pgrid{grid-template-columns:repeat(3,1fr)}}.gift-picks .pc-body .gift-for{align-self:flex-start;display:inline-block;font-size:.74rem;font-weight:800;color:#78350F;background:#FDE68A;border-radius:999px;padding:2px 9px;margin:2px 0}.gift-picks .pc-body .gift-why{font-size:.86rem;color:#1E293B;line-height:1.4}.gift-picks .pc-body em.gift-cta{align-self:flex-start;display:inline-block;white-space:nowrap;background:#F59E0B;color:#0F172A;font-weight:800;font-size:.86rem;border-radius:999px;padding:8px 14px;margin-top:10px;box-shadow:0 1px 2px rgba(15,23,42,.15)}.gift-picks .pcard:hover em.gift-cta{background:#D97706;color:#0F172A}@media(max-width:480px){.gift-picks{padding:14px 12px 16px!important}.gift-picks .pc-art{aspect-ratio:1/1}.gift-picks .pc-body{padding:10px}.gift-picks .pc-body b{font-size:.88rem}.gift-picks .pc-body .gift-why{font-size:.8rem}.gift-picks .pc-body em.gift-cta{font-size:.76rem;padding:7px 9px}}</style><h2 id="gifts-h" style="margin:.1em 0 .3em;color:#0F172A">🎁 Top Holiday &amp; Gift Picks</h2><p style="margin:0 0 14px;color:#0F172A">Six practical picks from our gear list. Tap any card to open it on Amazon.</p><div class="pgrid"><a class="pcard" href="https://www.amazon.com/dp/B01N5TEHLI?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/station.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><i class="pc-tag">Top pick</i><b>Ambient Weather WS-2902 weather station</b><span class="gift-for">For weather fans</span><span class="gift-why">A home weather station that shows your own yard readings.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B00176T9OY?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/radio.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><i class="pc-tag">Budget pick</i><b>Midland WR120B NOAA weather radio</b><span class="gift-for">For any home</span><span class="gift-why">A desktop NOAA alert radio with SAME county coding.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B015QIC1PW?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/crankradio.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><i class="pc-tag">Top pick</i><b>Midland ER310 emergency crank radio</b><span class="gift-for">For power outages</span><span class="gift-why">A hand-crank and solar NOAA radio with a flashlight.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B0DB1S36YP?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/powerstation.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><i class="pc-tag">Budget pick</i><b>EcoFlow RIVER 3 portable power station</b><span class="gift-for">For backup power</span><span class="gift-why">A small 245 Wh power station for phones, lights and a router.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B0FL22QSGP?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/lantern.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>Glocusent rechargeable LED lantern</b><span class="gift-for">For camp &amp; outages</span><span class="gift-why">A bright rechargeable lantern that can also charge a phone.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B000FJQQVI?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/kit.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><i class="pc-tag">Best value</i><b>Ready America 70280 emergency kit</b><span class="gift-for">For peace of mind</span><span class="gift-why">A 2-person, 3-day emergency backpack with food, water and supplies.</span><em class="gift-cta">See on Amazon →</em></span></a></div></section><section class="winter-picks gift-picks" id="winter" aria-labelledby="winter-h" style="margin:22px 0 6px;padding:18px 18px 20px;background:#F0F9FF;border:2px solid #0369A1;border-radius:16px;color:#0F172A"><style>.winter-picks .pgrid{grid-template-columns:repeat(2,1fr)}@media(max-width:999px){.winter-picks .pgrid .pcard:last-child{grid-column:1/-1;width:calc(50% - 7px);justify-self:center}}@media(min-width:1000px){.winter-picks .pgrid{grid-template-columns:repeat(6,1fr)}.winter-picks .pgrid .pcard{grid-column:span 2}.winter-picks .pgrid .pcard:nth-child(4){grid-column:2/span 2}.winter-picks .pgrid .pcard:nth-child(5){grid-column:4/span 2}}.winter-picks .pc-body .gift-for{align-self:flex-start;display:inline-block;font-size:.74rem;font-weight:800;color:#0C4A6E;background:#E0F2FE;border-radius:999px;padding:2px 9px;margin:2px 0}.winter-picks .pc-body .gift-why{font-size:.86rem;color:#1E293B;line-height:1.4}.winter-picks .pc-body em.gift-cta{align-self:flex-start;display:inline-block;white-space:nowrap;background:#F59E0B;color:#0F172A;font-weight:800;font-size:.86rem;border-radius:999px;padding:8px 14px;margin-top:10px;box-shadow:0 1px 2px rgba(15,23,42,.15)}.winter-picks .pcard:hover em.gift-cta{background:#D97706}@media(max-width:480px){.winter-picks{padding:14px 12px 16px!important}.winter-picks .pc-art{aspect-ratio:1/1}.winter-picks .pc-body{padding:10px}.winter-picks .pc-body b{font-size:.88rem}.winter-picks .pc-body .gift-why{font-size:.8rem}.winter-picks .pc-body em.gift-cta{font-size:.76rem;padding:7px 9px}}</style><h2 id="winter-h" style="margin:.1em 0 .3em;color:#0F172A">❄️ Winter &amp; Car Stocking Stuffers</h2><p style="margin:0 0 14px;color:#0F172A">Five small winter and car gifts. Tap any card to open it on Amazon.</p><div class="pgrid"><a class="pcard" href="https://www.amazon.com/dp/B0HL84JRW6?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/handwarmers.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>OCOOPA dual-sided rechargeable hand warmers, 2 pack</b><span class="gift-for">For cold mornings</span><span class="gift-why">A rechargeable 2-pack of pocket hand warmers for chilly days.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B015TKUPIC?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/jumpstarter.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>NOCO Boost GB40 12V 1000A jump starter</b><span class="gift-for">For any glovebox</span><span class="gift-why">A compact lithium jump starter that also works as a USB power bank.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B000HACYNY?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/snowbrush.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>SubZero 16511 23 inch snowbrush and ice scraper</b><span class="gift-for">For winter drivers</span><span class="gift-why">A snowbrush with an ice scraper for clearing frosty windshields.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B06X9N431V?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/carkit.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>Ready America 70350 roadside essentials kit</b><span class="gift-for">For the trunk</span><span class="gift-why">A 33-piece car emergency kit with jumper cables, first aid and tools.</span><em class="gift-cta">See on Amazon →</em></span></a><a class="pcard" href="https://www.amazon.com/dp/B01G8TPT9S?tag=yourworldapps-20" target="_blank" rel="sponsored nofollow noopener"><span class="pc-art"><img class="gart" src="/assets/items/heatedjacket.webp?v=20261212s" width="560" height="420" loading="lazy" alt="" style="object-fit:cover"></span><span class="pc-body"><b>ORORO men's classic heated jacket</b><span class="gift-for">For cold commutes</span><span class="gift-why">A rechargeable heated softshell jacket for cold walks and commutes.</span><em class="gift-cta">See on Amazon →</em></span></a></div></section>'''
    watch_card = (
        f'<a class="card wp-gear" href="../watch/">'
        f'<span class="wp-gear-art"><img src="../assets/{V("watch/aw-keel.webp")}" width="416" height="496" alt="Keel, a free luxury watch dial" loading="lazy"></span>'
        '<span class="wp-gear-body"><span class="kicker">On your wrist</span>'
        '<h2>Wear it on your watch</h2>'
        '<p>12 dials and counting on Apple Watch and Wear OS. Keel and Alto are free. Premium unlocks the Luxury and Field collections.</p>'
        '<span class="wp-gear-go">See the watch dials →</span></span></a>'
    )
    secs = re.sub(r"(assets/items/(?:station|radio|crankradio|powerstation|lantern|kit)\.webp)(?!\?)", r"\1?v=20261212s", secs)  # cache-bust Lanbot studio renders
    b = ('<p class="disclosure" style="margin-top:22px;color:#1E293B"><strong>Disclosure:</strong> Cards link to the Amazon product page for each named product. We may earn a commission at no extra cost to you. As an Amazon Associate I earn from qualifying purchases. Labels like “Top pick” are our own picks, not Amazon deals. We don\'t show prices or ratings because they change daily, so check the current price on Amazon. Card art is our own illustration, not a product photo. <a href="../affiliate-disclosure.html">Details</a></p>'
         + GIFT_PICKS + jump + secs + watch_card + cta("../", "gear", "Pair your gear with live radar and NWS alerts."))
    gear_items = []
    for _m in re.finditer(r'<a class="pcard"[^>]*>(.*?)</a>', secs, re.S):
        _href = html.unescape(re.search(r'href="([^"]+)"', _m.group(0)).group(1)); _name = html.unescape(re.sub('<[^>]+>', '', re.search(r'<b>(.*?)</b>', _m.group(1)).group(1))).strip()
        gear_items.append({"@type": "ListItem", "position": len(gear_items) + 1, "item": {"@type": "Product", "name": _name, "url": _href}})
    for _k, _a, _n in [('handwarmers', 'B0HL84JRW6', 'OCOOPA dual-sided rechargeable hand warmers, 2 pack'), ('jumpstarter', 'B015TKUPIC', 'NOCO Boost GB40 12V 1000A jump starter'), ('snowbrush', 'B000HACYNY', 'SubZero 16511 23 inch snowbrush and ice scraper'), ('carkit', 'B06X9N431V', 'Ready America 70350 roadside essentials kit'), ('heatedjacket', 'B01G8TPT9S', "ORORO men's classic heated jacket")]:
        gear_items.append({"@type": "ListItem", "position": len(gear_items) + 1, "item": {"@type": "Product", "name": _n, "url": f"https://www.amazon.com/dp/{_a}?tag=yourworldapps-20"}})
    gear_ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "Weather & storm gear picks", "url": SITE + "gear/", "numberOfItems": len(gear_items), "itemListElement": gear_items}]
    page("gear/index.html", "Weather Gear: Rain Gear, Weather Radios, Stations & Emergency Kits", "Rain jackets, ponchos, boots, dry bags, NOAA weather radios, home weather stations, rain gauges, lightning detectors, generators, power stations, solar cables and connectors, UPS battery backups and emergency gear.", b, hero("Weather gear", "Rain gear, radios, instruments, backup power, solar cables and emergency kit worth owning before storm season.", "Gear"), "0.7", jsonld=gear_ld, playbar=False)

DEAL_KW = ["weather radio", "weather station", "rain gauge", "rain jacket", "umbrella", "rain boots", "dry bag", "power bank", "power station", "inverter generator", "portable generator", "battery backup", "emergency radio", "lantern", "headlamp", "flashlight", "first aid kit", "poncho", "solar cable", "MC4 connector"]
# Slickdeals search RSS is loose (a "lantern" query returns floor lamps, "umbrella" returns patio umbrellas, and some results
# match nothing at all: lawn sweepers, Halloween lights, AV receivers). So a headline is only kept when it names weather,
# outdoor, emergency or rain gear (DEAL_OK) and names nothing off-topic (DEAL_BAD). Deals older than DEAL_MAX_DAYS are
# dropped because their prices are likely gone. The same filter runs on the cached deals.json, so an offline build stays clean.
DEAL_OK = re.compile(r"weather radio|noaa|emergency (weather )?radio|hand[- ]?crank|crank radio|weather station|rain gauge|barometer|anemometer"
                     r"|lightning detector|weather alert|two-way radio|walkie[- ]?talkie|\brain\b[\w\s'’&-]{0,25}\b(jacket|coat|boots?|pants|suit|poncho|gear|shell)\b"
                     r"|raincoat|rainboots?|poncho|waterproof[\w\s-]{0,15}\b(jacket|coat|boots?|bag|pants)\b|\bumbrellas?\b|dry bag|power bank|portable charger"
                     r"|power station|generator|solar panel|solar cable|solar (extension )?wire|mc4|\bxt60\b|\bups\b[\w\s/-]{0,30}battery backup|lantern|headlamp|flashlight|first[- ]aid|emergency kit|survival kit|emergency blanket", re.I)
DEAL_BAD = re.compile(r"halloween|christmas|holiday|xmas|patio|market umbrella|beach umbrella|\blamp\b|floor|desk fan|\bfan\b|duster|vacuum|\bmop\b"
                      r"|receiver|sweeper|lawn|leaf|xbox|playstation|ps5|nintendo|switch|\bgame|vinyl|\blp\b|album|lego|ceiling|hook|grill"
                      r"|docking station|\bnas\b|jump starter|magsafe|qi2|wireless charging|\bcap\b|\bhats?\b|backpack|storage bag|ice pack|cooler|\btoys?\b|inflatable|decor|fairy|string lights|squirrel|feeder|picnic|flicker|flame|hanging|garden|pathway|landscape|yard", re.I)
DEAL_MAX_DAYS = 60
STORM_POWER = [re.compile(r"generator", re.I), re.compile(r"power station", re.I), re.compile(r"battery backup", re.I)]
def deal_ok(d):
    t = d.get("title", "")
    if not DEAL_OK.search(t) or DEAL_BAD.search(t): return False
    try: age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(d["posted"])).days
    except Exception: return False
    return age <= DEAL_MAX_DAYS
def load_deals():
    f = ROOT / "assets/deals.json"; items = []
    try:
        for kw in DEAL_KW:
            u = "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1&q=" + enc(kw)
            x = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read().decode("utf-8", "replace")
            n = 0
            for it in re.findall(r"<item>(.*?)</item>", x, re.S):
                if n >= 4: break
                t = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", re.search(r"<title>(.*?)</title>", it, re.S).group(1))).strip()
                l = html.unescape(re.search(r"<link>(.*?)</link>", it, re.S).group(1)).strip()
                pd = re.search(r"<pubDate>(.*?)</pubDate>", it)
                posted = email.utils.parsedate_to_datetime(pd.group(1)).isoformat() if pd else ""
                d = {"title": t, "link": l, "posted": posted}
                if l and deal_ok(d) and not any(i["link"] == l or i["title"] == t for i in items): items.append(d); n += 1
        items.sort(key=lambda i: i["posted"], reverse=True)
        if items: f.write_text(json.dumps({"source": "Slickdeals RSS", "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "items": items}, indent=1))
    except Exception as e:
        print("deals fetch failed, keeping cached deals.json:", e)
    return [d for d in json.loads(f.read_text())["items"] if deal_ok(d)] if f.exists() else []

# ---------- planners ----------
# The app's verified App Links claim exactly /plan, /plan.html, /trip and /trip.html (android:path, not pathPrefix), so the
# planners live at /alert-planner/ and /trip-planner/ and site navigation stays in the browser. Shared plan links keep using
# /plan#v1.… and /trip#v1.… so they DO open the app. The old paths remain as tiny redirect pages for browsers without the app.
def legacy_planners():
    for old, new, t in (("plan.html", "alert-planner/", "Forecast & Alert Planner"), ("trip.html", "trip-planner/", "Weather Trip Planner")):
        (ROOT / old).write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(t)} | {APP}</title><link rel="canonical" href="{SITE}{new}"><meta name="robots" content="noindex">
<script>location.replace("/{new}" + location.search + location.hash);</script></head>
<body style="font-family:system-ui;padding:24px"><p>The {E(t)} has moved: <a href="/{new}">{SITE}{new}</a></p></body></html>''')

def planner(path, kind):
    if kind == "trip": return trip_planner(path)
    ex = "Hiking in Asheville, NC this Saturday, warn me about lightning"
    title = "Forecast & Alert Planner"
    lead = "Pick a place, what you're doing and when. Get a link and QR code that open the plan in the app."
    b = f'''<div class="wiz"><div class="wcard" style="margin-bottom:16px"><h3 style="margin-top:0">⚡ Quick Plan: say it in one sentence</h3>
<div class="quick"><input type="text" id="qtext" placeholder="{E(ex)}" aria-label="Describe your plan">{mic("qtext", "qgo")}<button class="btn primary" id="qgo">Plan it</button></div>
<p class="note">Try: “{E(ex)}”. Tap 🎤 to speak. Parsed in your browser; this site sends nothing anywhere (your browser's own speech service handles voice).</p><div class="parsed" id="qout"></div></div>
<div class="wcard"><div class="prog"><i id="prog"></i></div><div id="wiz"></div></div>
<p class="note" style="text-align:center">Don't have the app? {play_btn("plan", "dark", "planner", "Get it on Google Play")} {as_btn("", "planner")}</p></div>'''
    page(path, title, lead, b, hero(title, lead, "Planner"), "0.8",
         scripts=("vendor/qrcode.js", "codec-core.js", "plancodec.js", "quickparse.js", "wizard.js", "plan.js", "voice.js", "listen.js"))

# Weather Trip Planner: Ask Atlas (travel agent) + trip form in the hero; results (NWS forecast, best days, day-by-day plan,
# prefilled outbound searches, packing, app link) are rendered by assets/trip.js. Logic lives in assets/tripcore.js (tested).
# MET Norway forecasts for non-US trips. Options: "direct" = browser calls api.met.no (allowed for low-volume
# sites, identified by the Origin header), or the URL of the caching proxy in _src/worker/ (sends a proper User-Agent).
METNO = os.environ.get("METNO", "https://yw-metno.yourworldapps.workers.dev").strip()   # our free relay in _src/worker/; METNO="" turns it off

def trip_planner(path):
    ex = "Road trip from Atlanta to Nashville Oct 30 - Nov 1"
    title = "Weather Trip Planner"
    lead = "Ask Atlas, your travel agent: plan around the forecast, find the best weather days, then book on the sites you already use."
    sugg = ["Weekend in Nashville this weekend", "Fly to Denver next week for a week", "Yellowstone camping next weekend", "Will lightning be a risk on my hike?"]
    h = f'''<section class="hero tp-hero"><div class="wrap"><span class="kicker">Trip Planner</span><h1>Plan your trip around the weather</h1><p class="lead">{E(lead)}</p>
<div class="tp-card" id="tp"{f' data-metno="{E(METNO)}"' if METNO else ""}><div class="atl-head"><img class="atl-av" src="/assets/{V('atlas.svg')}" width="44" height="44" alt=""><div><b>Ask Atlas</b><span>Your travel agent for weather-smart trips</span></div></div>
<div class="ask-log tp-log" id="tlog" aria-live="polite"><div class="msg bot atl"><b><img class="atl-ic" src="/assets/{V('atlas.svg')}" width="24" height="24" alt="">Atlas<button type="button" class="lsay" data-say="msg" aria-label="Listen" title="Listen">🔊</button></b><p>Hi, I'm Atlas. Tell me where and when you're going and I'll check the forecast, find the best days, plan each day and line up searches for flights, hotels and cars. You book on the site you choose.</p></div></div>
<div class="quick"><input type="text" id="qtext" placeholder="{E(ex)}" aria-label="Ask Atlas about your trip" autocomplete="off">{mic("qtext", "qgo")}<button class="btn primary" id="qgo">Ask</button></div>
<div class="parsed" id="tsugg">{"".join(f'<button type="button" class="sug tp-sug">{E(x)}</button>' for x in sugg)}</div>
<details class="tp-fd" open><summary>Or fill in the details</summary>
<form id="tform" class="tp-form" novalidate autocomplete="off">
<label class="tp-f tp-wide"><span>Where to</span><input id="f-to" type="text" placeholder="City, town or national park" required></label>
<label class="tp-f tp-wide"><span>From <small>(optional)</small></span><input id="f-from" type="text" placeholder="Your starting city"></label>
<label class="tp-f"><span>Start</span><input id="f-sd" type="date" required></label>
<label class="tp-f"><span>End</span><input id="f-ed" type="date"></label>
<label class="tp-f"><span>Trip type</span><select id="f-act"></select></label>
<label class="tp-f"><span>Getting there</span><select id="f-mode"></select></label>
<details class="tp-flight tp-wide" id="tp-flight"><summary>Add your flight <small>(optional — Live trip view)</small></summary>
<div class="tp-flight-grid">
<label class="tp-f"><span>Flight number</span><input id="f-fn" type="text" placeholder="e.g. DL809 or JSX101" autocomplete="off" inputmode="text"></label>
<label class="tp-f"><span>Flight date</span><input id="f-fd" type="date"></label>
<label class="tp-f"><span>Scheduled depart <small>(optional)</small></span><input id="f-fdep" type="datetime-local"></label>
<label class="tp-f"><span>Scheduled arrive <small>(optional)</small></span><input id="f-farr" type="datetime-local"></label>
</div>
<p class="note">With a flight number, your plan gets a Live trip view: follow your plane on the radar with weather at both airports and along the route, a countdown to landing, and your first days adjusted if you're delayed.</p>
</details>
<p class="err tp-wide" id="terr" role="alert"></p>
<button class="btn primary tp-go tp-wide">Plan my trip</button></form></details>
<p class="note">Tap 🎤 to speak. Atlas runs in your browser: it reads the National Weather Service forecast for US destinations and never books, holds or prices anything. Voice uses your browser's own speech service.</p></div></div></section>'''
    # Same big blue Track-my-flight promo as the home page; GA section stays trip_planner.
    b = f'''<a class="fl-promo" href="../flight/" data-ev="flight_page" data-sec="trip_planner"><span class="fl-promo-i" aria-hidden="true">✈️</span><span class="fl-promo-b"><span class="fl-promo-k">Free on this site</span><h2>Track my flight</h2><p>Watch your plane live on the radar, with weather at both airports, US FAA delay programs, a plain-English delay estimate, and what to do if you're delayed.</p><span class="fl-promo-go">Open Track my flight →</span></span></a>
<div id="tres" class="tp-res" hidden></div>
<section class="tp-why"><h2>Why plan with Atlas</h2><div class="tp-wg">
<div><b>🌦️ Weather first</b><span>See each trip day's forecast before you pick dates or book: National Weather Service with active alerts in the US, MET Norway worldwide.</span></div>
<div><b>🏆 Best days</b><span>Atlas points out the driest, calmest stretch in the forecast and moves your dates in one tap.</span></div>
<div><b>🧳 Book where you like</b><span>One tap opens Google Flights, Booking.com, Airbnb, Kayak or Google Maps with your trip filled in. No account, no fees.</span></div>
<div><b>📱 Take it with you</b><span>Send the trip to Your World Weather Radar for radar and alerts on the road.</span></div></div>
<p class="note" style="text-align:center">Don't have the app? {play_btn("trip", "dark", "planner", "Get it on Google Play")} {as_btn("", "planner")}</p>
<p class="note tp-attr">Forecasts and alerts: <a href="https://www.weather.gov/" target="_blank" rel="noopener">National Weather Service</a> (US).{' Forecasts elsewhere: <a href="https://www.met.no/en" target="_blank" rel="noopener">MET Norway</a> (<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>), summarized into daily values by us.' if METNO else ""} Place search: <a href="https://www.geonames.org/" target="_blank" rel="noopener">GeoNames</a> (CC BY 4.0). Flight, hotel, rental and map links open those companies' own sites; we're not affiliated with them and don't see their prices.</p></section>'''
    page(path, title, "Weather trip planner with Ask Atlas, your travel agent: the forecast for your trip days (NWS in the US, MET Norway worldwide), best-weather dates, a day-by-day plan and one-tap flight, hotel and car searches.", b, h, "0.8",
         scripts=("vendor/qrcode.js", "codec-core.js", "tripcodec.js", "flightcore.js", "quickparse.js", "askdata.js", "ask.js", "tripcore.js", "metno.js", "tripgear.js", "trip.js", "voice.js", "listen.js"),
         head_extra=SHOW_CSS("../") + f'<link rel="stylesheet" href="../assets/{V("flight.css")}">')

def ask():
    import askdata
    qa = [{"k": k, "q": q, "a": a, "u": f"/guides/{u}.html", "t": BYSLUG[u]["short"]} for k, q, a, u in askdata.QA]
    qa += [{"k": k, "q": q, "a": a, "u": "/" + u[3:], "t": "More"} for k, q, a, u in askdata.APP_QA]
    (ROOT / "assets/askdata.js").write_text("/* generated by _src/build.py from _src/askdata.py */\nwindow.YW_ASK = " + json.dumps(qa, ensure_ascii=False) + ";\n")
    sugg = ["Hiking in Asheville, NC this Saturday", "Road trip from Atlanta to Nashville Oct 30 - Nov 1", "Where should I shelter from a tornado?", "What do the radar colors mean?", "How much water can sweep away a car?", "How much is Premium?"]
    b = f'''<div class="wiz"><div class="wcard"><div class="ask-log" id="log" aria-live="polite"><div class="msg bot"><b><img class="atl-ic" src="/assets/{V('atlas.svg')}" width="24" height="24" alt="">Atlas<button type="button" class="lsay" data-say="msg" aria-label="Listen" title="Listen">🔊</button></b><p>Hi! Ask me a weather safety question, or describe a day out or a trip, and I'll set up a forecast plan you can open in the app.</p></div></div>
<form class="quick" id="askf" style="margin-top:14px"><input type="text" id="askq" placeholder="Ask about storms, radar, hurricanes, or plan a trip…" aria-label="Ask Atlas" autocomplete="off">{mic("askq", "askf")}<button class="btn primary">Ask</button></form>
<div class="parsed" id="sugg" style="margin-top:12px">{"".join(f'<button type="button" class="sug">{E(x)}</button>' for x in sugg)}</div>
<p class="note">Atlas runs entirely in your browser from our guides. Nothing you type is sent anywhere, and there's no AI service behind it. Voice input uses your browser's own speech service. For emergencies, follow the NWS and local officials.</p></div></div>'''
    page("ask.html", "Ask Atlas", "Ask Atlas: quick weather safety answers from NWS and NOAA sourced guides, plus one-sentence forecast and trip planning.", b,
         hero_atlas("Ask Atlas", "Weather safety answers and one-line planning, sourced from the NWS and NOAA.", "Ask"), "0.7", scripts=("codec-core.js", "quickparse.js", "askdata.js", "ask.js", "voice.js", "listen.js"))

# ---------- /get/ smart store QR landing (UA redirect; desktop shows both stores) ----------
def get_page():
    """Phones jump to the right store; desktop/unknown see both buttons. Used by the shared QR flyer."""
    head = (
        '<script>(function(){var ua=navigator.userAgent||"";'
        'var iOS=/iPhone|iPod/i.test(ua)||/iPad/i.test(ua)||(/Macintosh/i.test(ua)&&navigator.maxTouchPoints>1);'
        'var android=/Android/i.test(ua);'
        'if(iOS){location.replace("' + APPSTORE + '");return;}'
        'if(android){location.replace("' + PLAY + '");return;}'
        '})();</script>'
        '<style>.get-hero .wrap{text-align:center;padding:40px 20px 28px;max-width:560px}'
        '.get-hero h1{font-size:clamp(1.6rem,5vw,2rem);margin:.35em 0 .25em}'
        '.get-btns{display:flex;flex-direction:column;align-items:stretch}''.get-btns .btn{justify-content:center;width:100%;max-width:360px;margin:0 auto}'
        '@media(min-width:480px){.get-btns{flex-direction:row!important;flex-wrap:wrap}.get-btns .btn{width:auto;max-width:none}}</style>'
    )
    h = f'''<section class="hero go-hero get-hero"><div class="wrap">
<img class="go-ico" src="../assets/{V("icon-192.png")}" width="72" height="72" alt="" style="margin:0 auto 8px;border-radius:16px">
<span class="kicker">Get the app</span>
<h1>{APP}</h1>
<p class="lead">Know when rain hits your spot. Free rain ETA, live radar and weather alerts for Android and iPhone.</p>
</div></section>'''
    play = play_btn("get", "primary", "get", "Get it on Google Play")
    apple = as_btn("", "get")
    b = f'''<div class="get-body" style="text-align:center;padding:8px 0 40px;max-width:520px;margin:0 auto">
<p class="dim" style="margin:0 0 18px">Pick your phone&rsquo;s store. On a phone this page usually opens the right one for you.</p>
<div class="btns get-btns" style="justify-content:center;align-items:stretch;gap:12px">{play}{apple}</div>
<noscript><div class="btns get-btns" style="justify-content:center;margin:24px 0">{play}{apple}</div>
<p class="dim small" style="text-align:center">JavaScript is off, so pick your store above.</p></noscript>
<p class="dim small" style="margin-top:28px"><a href="../">Visit the full website</a> · <a href="../features.html">Features</a> · <a href="../pricing.html">Pricing</a></p>
</div>'''
    page("get/index.html", f"Get {APP}", "Download Your World Weather Radar on the App Store and Google Play. Free rain ETA, live radar and alerts for iPhone and Android.",
         b, h, "0.7", slug="get", minimal=True, playbar=False, head_extra=head, sitemap=True)

# ---------- /go/ social bio landing page (+ /tiktok/ and /facebook/ aliases) ----------
# ?src= is whitelisted; it becomes the Play install referrer (utm_source=<src>&utm_medium=social&utm_campaign=bio) and is
# copied into the page URL as UTMs before Google Analytics is configured, so the visit is attributed to the platform.
GO_SRCS = ("tiktok", "facebook", "reddit", "x", "youtube", "instagram")
GO_ALIASES = ("tiktok", "facebook")
def go_page():
    fallback = play_ref("go", "bio")
    head = ('<script>(function(){var W=' + json.dumps(list(GO_SRCS)) + ',q=new URLSearchParams(location.search),s=(q.get("src")||q.get("utm_source")||"").toLowerCase();'
            'if(W.indexOf(s)<0)return;window.YW_GO_SRC=s;if(q.get("utm_source")!==s||q.has("src")){q.delete("src");q.set("utm_source",s);q.set("utm_medium","social");q.set("utm_campaign","bio");'
            'try{history.replaceState(null,"",location.pathname+"?"+q.toString()+location.hash)}catch(e){}}})();</script>')
    shots = "".join(f'<figure class="go-shot"><img src="../assets/{V(f)}" width="300" height="533" alt="{E(a)}" loading="{l}"><figcaption>{E(c)}</figcaption></figure>'
                    for f, a, c, l in (("shot-home.jpg", "Your World Weather Radar home screen with a rain ETA", "Rain ETA for your spot", "eager"),
                                       ("app-radar.jpg", "Radar screen with live rain", "Live radar you can scrub", "lazy"),
                                       ("app-hurricane.jpg", "Hurricane track on the radar", "Hurricane tracks (Premium)", "lazy")))
    big = f'<a class="btn primary go-play" data-go-play href="{E(fallback)}" target="_blank" rel="noopener">{PLAY_SVG}Get it on Google Play</a>'
    h = f'''<section class="hero go-hero"><div class="wrap"><img class="go-ico" src="../assets/icon-192.png" width="72" height="72" alt="">
<h1>{APP}</h1><p class="lead">Know when rain hits your spot. Free rain ETA, live radar, storm tracks and weather alerts for Android and iPhone.</p>
{big}{as_btn("", "go")}{trial_line("trial on-dark")}<p class="small go-free">Free to download. Rain ETA, radar and alerts are included free.</p></div></section>'''
    b = f'''<ul class="go-list"><li><b>☔ Rain ETA</b><span>An early heads-up on when rain should reach your exact location.</span></li>
<li><b>📡 Live radar &amp; storm tracks</b><span>Scrub the radar loop, and follow NHC hurricane and JTWC typhoon tracks on our live Outlook.</span></li>
<li><b>🚨 Weather alerts</b><span>National Weather Service alerts as compact cards, with rain and storm notifications.</span></li></ul>
<div class="go-shots">{shots}</div>
<div class="go-again">{big}{as_btn("", "go")}{trial_line("trial")}</div>
<p class="dim small" style="text-align:center"><a href="../">Visit the full website</a> · <a href="../outlook.html">Live storm Outlook</a> · <a href="../pricing.html">Pricing</a></p>
<script>(function(){{var s=window.YW_GO_SRC;if(!s)return;var u="{PLAY}&referrer="+encodeURIComponent("utm_source="+s+"&utm_medium=social&utm_campaign=bio");
document.querySelectorAll("[data-go-play]").forEach(function(a){{a.href=u}})}})();</script>'''
    page("go/index.html", f"Get {APP}", "Know when rain hits your spot: free rain ETA, live radar, storm tracks and NWS alerts for iPhone and Android.", b, h, "0.7",
         slug="go", minimal=True, playbar=False, head_extra=head, sitemap=True)
    for a in GO_ALIASES:
        (ROOT / a).mkdir(exist_ok=True)
        (ROOT / a / "index.html").write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{APP}</title><link rel="canonical" href="{SITE}go/"><meta name="robots" content="noindex">
<script>var q=new URLSearchParams(location.search);q.set("src","{a}");location.replace("/go/?"+q.toString()+location.hash);</script>
<noscript><meta http-equiv="refresh" content="0;url=/go/?src={a}"></noscript></head>
<body style="font-family:system-ui;padding:24px"><p><a href="/go/?src={a}">Get {APP} on Google Play</a></p></body></html>''')

def misc():
    (ROOT / GSC_FILE).write_text(GSC_FILE_BODY)  # Search Console; keep across rebuilds
    page("404.html", "Page not found", "Page not found.", f'<p style="margin-top:24px">That page isn\'t here. <a href="/">Go home</a>.</p>', hero("Page not found"))
    sm = "".join(f"<url><loc>{u}</loc><lastmod>{datetime.date.today()}</lastmod><priority>{p}</priority></url>" for u, p in PAGES)
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")


# ---------- Sun feature + FEEL THE LAUNCH teaser (home) and the /launches/ page ----------
# Free vs Premium below is checked against the app source (keep in sync):
#  - Rocket launches on the radar map = the Space overlays: RadarOverlayPrefs.freeTierOnly() sets spaceLaunches=false and
#    hasPremiumOverlays() includes anySpace, so pins, countdowns and launch cards are Premium.
#  - Launch push alerts (T-1 h reminder + liftoff) are Premium (SysSheet ROCKET LAUNCHES toggle is locked for free users).
#  - The FEEL THE LAUNCH button on a launch card has no entitlement check of its own (LaunchDeckLink.kt), so it is NOT
#    labeled Premium here. The Launch Deck site itself is never linked from this website.
HOME_QR_CSS = (
    '<style>'
    '.home-cta{display:flex;flex-wrap:wrap;align-items:center;gap:14px 18px;margin:22px 0 10px}'
    '.home-cta .btns{margin:0}'
    '.home-plan{margin:0 0 6px}'
    '.home-qr{display:none;text-decoration:none;color:#E2E8F0;flex:0 0 auto;flex-direction:column;align-items:center;gap:8px;text-align:center}'
    '.home-qr-card{display:block;background:#fff;border-radius:14px;padding:8px;box-shadow:0 8px 24px rgba(2,6,23,.28);line-height:0}'
    '.home-qr-card img{width:112px;height:112px;display:block;border-radius:4px}'
    '.home-qr-cap{display:flex;flex-direction:column;gap:1px;font-size:.82rem;line-height:1.25}'
    '.home-qr-cap b{font-weight:700;color:#F8FAFC}'
    '.home-qr-cap small{font-size:.72rem;color:#CBD5E1}'
    '.home-qr:hover .home-qr-card{box-shadow:0 10px 28px rgba(2,6,23,.4)}'
    '.home-qr:focus-visible{outline:3px solid #7DD3FC;outline-offset:3px;border-radius:12px}'
    '@media(min-width:700px){.home-qr{display:inline-flex}.home-cta .home-store{flex-direction:column;align-items:stretch;gap:10px;max-width:280px}.home-cta .home-store .btn{justify-content:center;width:100%}}'
    '@media(max-width:699px){.home-cta .home-store{width:100%}.home-cta .home-store .btn{justify-content:center}}'
    '</style>'
)

def SHOW_CSS(p="/"): return f'<link rel="stylesheet" href="{p}assets/{V("launches.css")}">'

def sun_feature():
    return f'''<section class="sunf" aria-labelledby="sunf-h"><div class="sunf-shot"><img src="assets/{V('app-sun.jpg')}" width="540" height="1080" alt="The Sun tab in Your World Weather Radar: today's Sun from NASA SDO and space weather now from NOAA" loading="lazy"></div>
<div class="sunf-t"><span class="kicker">☀️ New: the Sun tab</span><h2 id="sunf-h">Today's Sun, in plain words</h2>
<p>See the live Sun from NASA's Solar Dynamics Observatory with its active regions marked, and NOAA's solar storm, radio blackout and radiation levels explained in plain words, plus the next 3 days, the aurora outlook and eclipses you can see from where you are.</p>
<ul class="sunf-l"><li><span class="tag free">Free</span> Live Sun image, space weather now, the next 3 days, eclipses visible from your location, and alerts for strong (G3+) geomagnetic storms</li>
<li><span class="tag prem">Premium</span> A 6-hour Sun loop, extra layers (visible light, magnetic field, corona), the live Sky radar animation and aurora chance at your location</li></ul>
<div class="btns"><a class="btn dark" href="outlook.html#sun">See today's Sun →</a>{play_btn("home", "primary", "sun", "Get the Sun tab")}</div>
<p class="dim small">Sun data from NOAA SWPC and NASA SDO. Informational only, not an official space weather warning.</p></div></section>'''

def ftl_video(p, slug, sec):
    poster = f"{p}assets/{V('launch-teaser.jpg')}"
    webm = f'<source src="{p}assets/{V("launch-teaser.webm")}" type="video/webm">' if (ROOT / "assets/launch-teaser.webm").exists() else ""
    # MP4 (H.264 Main, yuv420p, faststart) first: it plays everywhere, including Samsung Internet and Safari.
    return f'''<div class="ftl is-idle"><video muted playsinline webkit-playsinline preload="none" poster="{poster}" width="720" height="1280" disablepictureinpicture aria-label="FEEL THE LAUNCH: a 15-second simulated practice run, countdown to liftoff"><source src="{p}assets/{V("launch-teaser.mp4")}" type="video/mp4">{webm}</video>
<button type="button" class="ftl-hit" aria-label="Play the 15-second teaser"><span class="ftl-play" aria-hidden="true"><svg viewBox="0 0 24 24"><path fill="currentColor" d="M7 4.5v15l12-7.5z"/></svg></span></button>
<div class="ftl-end" hidden><b>FEEL THE LAUNCH</b><p>Countdown, liftoff, inside and outside views, in 3D.</p>{play_btn(slug, "primary glow ftl-cta", sec, "Feel the full launch: get the app")}<button type="button" class="ftl-again">↺ Watch again</button></div></div>'''

def ftl_home():
    return f'''<section class="ftlh" aria-labelledby="ftlh-h">{ftl_video("", "home", "feel-the-launch")}
<div class="ftlh-t"><span class="kicker">🚀 Rocket launches</span><h2 id="ftlh-h">Feel the launch</h2>
<p>Tap <b>FEEL THE LAUNCH</b> on a launch card in the app and an immersive 3D view of that launch opens in your browser: the countdown, liftoff and climb, from outside or inside the rocket. A practice run lets you try it any time.</p>
<p class="dim small">The clip is a simulated practice run, not footage of a real launch.</p>
<div class="btns"><a class="btn dark" href="launches/">See upcoming launches →</a></div></div></section>'''

def _static_launches():
    """Build-time fallback (no-JS and search engines): the snapshot's next launches as plain text. assets/launches.js replaces it."""
    try: items = json.loads((ROOT / "assets/outlook.json").read_text())["launches"]["items"]
    except Exception: return "", ""
    now = datetime.datetime.now(datetime.timezone.utc); rows = []
    for l in items:
        try: t = datetime.datetime.fromisoformat(l["net"].replace("Z", "+00:00"))
        except Exception: continue
        if t < now - datetime.timedelta(hours=2) and l.get("status") not in ("Success", "Failure"): continue
        rows.append((t, l))
    if not rows: return "", ""
    t0, n = rows[0]
    hero = f'<div class="ln-next"><span class="ln-stat">{E(n.get("statusName") or n.get("status") or "")}</span><h2 class="ln-mission">{E(n.get("mission") or n.get("name") or "")}</h2><p class="ln-when">{t0:%a %b %-d, %H:%M} UTC</p><p>{E(n.get("rocket") or "")} · {E(n.get("provider") or "")}<br>{E(n.get("pad") or "")}, {E(n.get("site") or "")}</p></div>'
    lst = "".join(f'<article class="ln-card"><div class="ln-cb"><h3>{E(l.get("mission") or l.get("name") or "")}</h3><p>{t:%b %-d, %H:%M} UTC · {E(l.get("rocket") or "")} · {E(l.get("provider") or "")}</p><p class="dim">{E(l.get("site") or "")}</p></div></article>' for t, l in rows[1:25])
    return hero, lst

TIPS = [
 ("⏱️", "Times slip. Check before you go", "Launch times move often, and scrubs on the day are common. Check the launch provider's website or social accounts for the latest time before you head out."),
 ("🌅", "Twilight launches put on the best show", "Shortly after sunset or before sunrise, sunlight can still hit the exhaust plume high up while the sky is dark where you are, which can make it glow. It depends on the time and the sky."),
 ("🔭", "Distance and the sound delay", "You can see a launch from far away when the sky is clear, but the rocket looks small. Binoculars help. If you're close enough to hear it, the rumble arrives seconds after liftoff."),
 ("🏖️", "Florida's Space Coast", "Around Cape Canaveral and Kennedy, people watch from public parks, beaches and riverfronts in places like Titusville, Cocoa Beach and Port Canaveral. Kennedy Space Center Visitor Complex sells viewing tickets for some launches."),
 ("🌉", "Vandenberg and Starbase", "Vandenberg launches are often visible from many parts of Southern California when the sky is clear. Near Starbase, the road and beach close for launches; follow the local closure notices."),
 ("🚧", "Respect closures", "Stay out of closed roads, beaches and restricted areas, and don't fly drones near launch sites. If you can't be there, the provider's webcast is the best seat."),
]

def launches_page():
    hero_s, list_s = _static_launches()
    tips = "".join(f'<div class="ln-tip"><span aria-hidden="true">{i}</span><h3>{E(t)}</h3><p>{E(d)}</p></div>' for i, t, d in TIPS)
    show = f'''<section class="ln-show" aria-labelledby="ln-show-h"><div class="wrap ln-show-in">{ftl_video("../", "launches", "feel-the-launch")}
<div class="ln-show-t"><span class="kicker">In the app</span><h2 id="ln-show-h">FEEL THE LAUNCH</h2><p>Tap it on a launch card in {APP} for an immersive 3D view of that launch: countdown, liftoff and climb, outside or inside the rocket.</p>
<p class="dim small">Clip: simulated practice run, not a real launch.</p><a class="ln-show-next" href="#ln-next-h">Next launch countdown ↓</a></div></div></section>'''
    h = show + f'''<section class="hero ln-hero"><div class="wrap"><span class="kicker">🚀 Rocket launches</span><h1 id="ln-next-h">Next launch</h1>
<div id="ln-hero">{hero_s or '<p class="ln-empty">Loading the launch schedule…</p>'}</div><p class="ln-age" id="ln-age">Times from the latest schedule snapshot.</p></div></section>'''
    b = f'''<section aria-labelledby="ln-up-h"><h2 id="ln-up-h">Upcoming launches</h2><p class="dim">The next launches around the world, with live countdowns. Times are targets and often change.</p>
<div class="ln-filters" id="ln-filters"></div><div class="ln-list" id="ln-list">{list_s}</div></section>
<section id="pad-weather" aria-labelledby="ln-pw-h"><h2 id="ln-pw-h">🌤️ Weather at the main US launch sites</h2><p class="dim">Latest observations from the airfield nearest each launch site. This is the weather right now, not a launch weather forecast.</p>
<div class="ln-pads" id="ln-pads"><p class="ln-empty">Loading pad weather…</p></div>
<p class="owo-attr"><span id="ln-pads-at"></span>Observations (METAR): <a href="https://aviationweather.gov/" target="_blank" rel="noopener">NOAA Aviation Weather Center</a>. The go/no-go weather call for a launch comes from the launch provider and range weather officers, not from this page.</p></section>
<section aria-labelledby="ln-tips-h"><h2 id="ln-tips-h">🔭 Watching a launch</h2><div class="ln-tips">{tips}</div></section>
<section class="ln-app" aria-labelledby="ln-app-h"><span class="kicker">In the app</span><h2 id="ln-app-h">Launches in {APP}</h2>
<div class="ln-appgrid">
<div class="ln-feats"><div class="ln-feat"><h3>🚀 Rocket launches on the radar map <span class="tag prem">Premium</span></h3><p>Part of the space overlays: pad pins with a T−0 countdown, and the ascent arc once the rocket lifts off. Tap a pad for its launch card.</p></div>
<div class="ln-feat"><h3>🔔 Launch alerts <span class="tag prem">Premium</span></h3><p>A reminder an hour before liftoff, and an alert when the launch is in flight.</p></div>
<div class="ln-feat"><h3>🎢 FEEL THE LAUNCH</h3><p>A button on each launch card (see the clip at the top of this page). It opens an immersive 3D view of that launch in your browser: the countdown, liftoff and climb, from outside or inside the rocket, with a practice run you can try any time.</p></div>
<p class="dim small">Launch cards are on the radar map, which shows launches with the Premium space overlays. Premium is ${PRICE_M}/month or ${PRICE_Y}/year, with a 7-day free trial for new subscribers.</p>
<div class="btns">{play_btn("launches", "primary glow", "app-pitch")}{as_btn("", "app-pitch")}<a class="btn" href="../pricing.html">Compare Free and Premium</a></div></div></div></section>
<p class="owo-attr ln-credit">Launch data: <a href="https://thespacedevs.com/llapi" target="_blank" rel="noopener">Launch Library 2 by The Space Devs</a>, refreshed with each site update (about every 3 hours). Times change often and launches can slip or scrub without notice: check the launch provider for official times and information. Countdowns run in your browser from the snapshot and don't update by themselves when a launch moves. Launch-weather odds appear only when an official launch weather forecast is published.</p>'''
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "Rocket launches: next launch countdown, schedule and pad weather", "url": SITE + "launches/",
           "isPartOf": {"@type": "WebSite", "name": APP, "url": SITE}}]
    page("launches/index.html", "Rocket Launches: Next Launch Countdown, Schedule & Pad Weather",
         "Countdown to the next rocket launch, the upcoming launch schedule worldwide, weather at the main US launch sites and tips for watching a launch.",
         b, h, "0.8", scripts=("launches.js", "teaser.js"), jsonld=ld, head_extra=SHOW_CSS("../"))


def static_fire_page():
    # Free, fan-made SIMULATED static fire (bundle: _src/staticfire -> assets/static-fire/). Nothing on it is real data.
    sim = "SIMULATED · NOT REAL"
    h = f'''<section class="hero sf-hero"><div class="wrap"><span class="kicker">🔥 Free simulator</span><h1>Starship Static Fire · Simulator</h1>
<p class="lead">A pretend Starship static fire in your browser: water deluge, 33 engines, steam. Every number is made up.</p></div></section>'''
    b = f'''<section aria-label="Simulator"><div class="sf-wrap" id="sf-wrap"><div class="sf-stage" id="sf-stage" data-three="../assets/{V('static-fire/sf3d.js')}" data-assets="../assets/static-fire/" role="region" aria-label="Simulated Starship static fire">
<canvas id="sf-gl" hidden></canvas><canvas id="sf-lite" hidden aria-hidden="true"></canvas>
<div class="sf-callout" id="sf-callout" aria-hidden="true"></div>
<button type="button" class="sf-go" id="sf-go">▶ Start static fire<small>{sim}</small></button><div class="sf-tier" id="sf-tier"></div>
<noscript><p style="position:absolute;inset:auto 0 45% 0;text-align:center;color:#fff">The simulator needs JavaScript.</p></noscript></div>
<div class="sf-controls"><button type="button" class="btn primary" id="sf-start">▶ Start static fire</button>
<button type="button" class="btn sf-tog" id="sf-sound" aria-pressed="true">🔊 Sound on</button><button type="button" class="btn sf-tog" id="sf-readtog" aria-pressed="true" aria-controls="sf-read">Hide readouts</button></div>
<p class="sf-status dim small" id="sf-status" aria-live="polite">Tap Start to run the simulated static fire, with sound. It takes about a minute.</p>
<div class="sf-read" id="sf-read" aria-label="Simulated readouts"></div></div></section>
<section aria-labelledby="sf-what-h"><h2 id="sf-what-h">What you're watching</h2><ul>
<li><b>Terminal count:</b> a made-up countdown from T−20 s. The water deluge comes on at T−8 s.</li>
<li><b>Ignition:</b> the center 3 engines light first, then the inner 10, then the outer 20.</li>
<li><b>Mainstage:</b> about 8 seconds at full thrust while the vehicle stays clamped down. In some runs one engine shuts down early.</li>
<li><b>Safing:</b> cutoff, purge, deluge off and detanking.</li>
<li><b>Sound:</b> synthesized in your browser to follow the simulation (water deluge, ignition crackle, the roar and the steam). Use the 🔊 button to turn it off.</li></ul>
<p class="dim">Thrust, chamber pressure, tank, deluge and ambient weather readings are simulated ballpark values, not telemetry from any real test. The view picks a 3D quality level that suits your device, with a simple 2D view as a fallback.</p></section>
<section class="sf-cta" aria-labelledby="sf-cta-h"><span class="kicker">From the makers of this page</span><h2 id="sf-cta-h">{APP}</h2>
<p>Free rain ETA, live radar and weather alerts on Android.</p>
<div class="btns">{play_btn("static-fire", "primary glow", "sf-cta", f"Get {APP}")}{as_btn("", "sf-cta")}<a class="btn" href="../launches/">Next rocket launch &amp; pad weather</a></div></section>
<p class="owo-attr sf-fine"><b>Fan-made simulation. Not affiliated with SpaceX.</b> Everything shown here is simulated; it is not a real or scheduled event.
3D: three.js (MIT), postprocessing (zlib), SunCalc (BSD-2-Clause). Sky: Poly Haven HDRIs (CC0). <a href="../assets/static-fire/LICENSES.txt">Licenses</a>.</p>'''
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "Starship Static Fire · Simulator", "url": SITE + "static-fire/",
           "description": "A free, fan-made simulated Starship static fire in your browser. Not real data.", "isPartOf": {"@type": "WebSite", "name": APP, "url": SITE}}]
    page("static-fire/index.html", "Starship Static Fire · Simulator",
         "A free, fan-made Starship static fire simulator in your browser: water deluge, 33 engines, steam and a test-stand readout. Simulated, not real.",
         b, h, "0.5", scripts=("static-fire/sf.js",), jsonld=ld, head_extra=f'<link rel="stylesheet" href="../assets/{V("static-fire/sf.css")}">')


# ---------- /flight: free flight tracker (live; in main nav + Trip Planner/home promos; indexed + in the sitemap).
# App Links claim /flight/open only (same idea as /plan vs /alert-planner/); bare /flight stays in the browser. ----------
FLIGHT_API = os.environ.get("FLIGHT_API", "https://yw-flight.yourworldapps.workers.dev").strip()   # our relay in _src/worker/flight-proxy.mjs; FLIGHT_API="" = relay-free mode
# Gate the "Open on the radar in the app" button until a supporting build is on Production.
FLIGHT_APP_OPEN = os.environ.get("FLIGHT_APP_OPEN", "").strip() in ("1", "true", "yes")
def flight_ref(sec):
    return PLAY + "&referrer=" + enc(f"utm_source=flight_page&utm_medium=web&utm_campaign={sec}")
def flight_cta(sec):
    return (f'<div class="fl-cta"><div><b>Get storm alerts in the app</b><span>{APP} shows live planes on the radar map (tap any plane for its route), plus storms and weather alerts where you are.</span></div>'
            f'<a class="btn primary glow" data-ev="play_store" data-prov="google_play" data-sec="{sec}" href="{E(flight_ref(sec))}" target="_blank" rel="noopener">{PLAY_SVG}Get it on Google Play</a>{as_btn("", sec)}</div>')
def flight_page():
    h = f'''<section class="hero fl-hero"><div class="wrap"><span class="kicker">✈️ Free flight tracker</span><h1>Track my flight</h1>
<p class="lead">Where your plane is, the weather and FAA delays at both airports, storms on the route, and what to do if you're stuck.</p>
<form id="fform" class="fl-form" novalidate autocomplete="off">
<label class="fl-f fl-fn"><span>Flight number</span><input id="f-fn" type="text" inputmode="text" placeholder="DL1234" required autocapitalize="characters" spellcheck="false"></label>
<button class="btn primary fl-go">Track</button>
<details class="fl-more"><summary>Add your times (optional, for ETA and delay checks)</summary><div class="fl-grid">
<label class="fl-f"><span>Date</span><input id="f-d" type="date"></label>
<label class="fl-f"><span>Scheduled departure</span><input id="f-dep" type="datetime-local"></label>
<label class="fl-f"><span>Scheduled arrival</span><input id="f-arr" type="datetime-local"></label>
<label class="fl-f"><span>Updated departure <small>(if your airline changed it)</small></span><input id="f-ndep" type="datetime-local"></label>
<label class="fl-f"><span>From <small>(airport code)</small></span><input id="f-from" type="text" placeholder="ATL" maxlength="4"></label>
<label class="fl-f"><span>To <small>(airport code)</small></span><input id="f-to" type="text" placeholder="SJC" maxlength="4"></label>
<p class="dim small fl-wide" id="f-tz"></p></div></details>
<p class="err" id="ferr" role="alert"></p></form></div></section>
<div class="fl-track-mini" id="fl-track-mini" hidden><span>Tracking <b data-fn></b></span><button type="button" class="fl-chip" id="fl-change">Change flight</button></div>'''
    b = f'''<div id="fl" data-api="{E(FLIGHT_API)}" data-app-open="{1 if FLIGHT_APP_OPEN else 0}">
<div id="fl-out" hidden>
<div class="fl-alerts" id="fl-alerts" aria-live="assertive"></div>
<div class="fl-layout">
<div class="fl-col-main">
<section class="card fl-status" id="fl-status" aria-live="polite"></section>
<section class="fl-mapw" aria-label="Map"><div id="fl-map" class="fl-map"></div></section>
<section class="card fl-ai-host" id="fl-ai-host" aria-label="AI delay read"></section>
<div class="fl-acts-bar" id="fl-acts-bar"></div>
</div>
<div class="fl-col-side">
<nav class="fl-seg" id="fl-seg" role="tablist" aria-label="Flight panels">
<button type="button" role="tab" id="fl-seg-overview" aria-controls="fl-panel-overview" aria-selected="true" data-seg="overview">Overview</button>
<button type="button" role="tab" id="fl-seg-weather" aria-controls="fl-panel-weather" aria-selected="false" data-seg="weather">Weather</button>
<button type="button" role="tab" id="fl-seg-plans" aria-controls="fl-panel-plans" aria-selected="false" data-seg="plans">If plans change</button>
<button type="button" role="tab" id="fl-seg-nearby" aria-controls="fl-panel-nearby" aria-selected="false" data-seg="nearby">Nearby</button>
</nav>
<div class="fl-panels">
<div class="fl-panel" id="fl-panel-overview" role="tabpanel" aria-labelledby="fl-seg-overview">
<div id="fl-overview-extra"></div>
<details class="fl-alert-note-box"><summary>About Alert me</summary>
<p class="dim small fl-alert-note">🔔 <b>Alert me</b> chimes and shows a banner when the delay risk changes, the FAA posts a ground stop, storms show up near your route or airports, or the plane takes off, starts its descent or lands. It only works while this page is open in your browser. For alerts when the page is closed, use your airline's app.</p>
</details>
{flight_cta("after_estimate")}
<details class="fl-how card"><summary><b>How we estimate</b><em>Sources, smooth plane and share links</em></summary>
<ul>
<li><b>Live position</b> comes from volunteer ADS-B receivers (adsb.lol). Planes outside receiver range won't show.</li>
<li><b>Delay risk</b> is a simple set of rules: FAA ground stops and delay programs, storms, low visibility and strong winds at your airports, hazards on the route, and the plane's own progress. It's an estimate, not airline information.</li>
<li><b>Smooth plane:</b> between live updates (every 20 seconds) we move the plane forward at its last reported speed and heading, for up to 90 seconds. The freshness line says how old the last real position is.</li>
<li><b>Share my flight</b> makes a link that opens this flight with your times filled in, so family can watch it come in.</li>
</ul></details>
</div>
<div class="fl-panel" id="fl-panel-weather" role="tabpanel" aria-labelledby="fl-seg-weather" hidden>
<section aria-label="Airports"><div id="fl-apts" class="fl-apts"></div></section>
<section id="fl-haz" class="fl-haz"></section>
</div>
<div class="fl-panel" id="fl-panel-plans" role="tabpanel" aria-labelledby="fl-seg-plans" hidden>
<div class="fl-plans-grid">
<details class="card fl-stuck" id="fl-stuck" data-sec="stuck"><summary class="fl-stuck-sum">
<span class="fl-stuck-sum-hot"><b>Delayed</b><em>Countdown, nearby options and overnight stays</em></span>
<span class="fl-stuck-sum-idle"><b>Expecting a delay?</b><em>Options near the airport, or try a what-if delay</em>
<span class="fl-whatif" role="group" aria-label="What if delay"><button type="button" data-whatif="60">1 h</button><button type="button" data-whatif="120">2 h</button><button type="button" data-whatif="180">3 h</button></span></span>
</summary>
<div class="fl-stuck-body">
<div class="fl-set"><label class="fl-set-lab">Boarding starts <select id="s-board"><option value="30">30</option><option value="35">35</option><option value="40" selected>40</option></select> <span>min before departure</span></label>
<label class="fl-set-lab">Getting back through security <select id="s-sec"><option value="30">30</option><option value="45" selected>45</option><option value="60">60</option><option value="90">90</option></select> <span>min</span></label>
<span class="fl-whatif fl-whatif-in" role="group" aria-label="What if delay"><span class="dim">What if</span><button type="button" data-whatif="60">1 h</button><button type="button" data-whatif="120">2 h</button><button type="button" data-whatif="180">3 h</button><button type="button" data-whatif="0" class="fl-whatif-clear">Clear</button></span>
</div>
<div id="fl-stuck-b"></div></div></details>
<details class="card fl-canceled" id="fl-canceled" data-sec="canceled">
<summary class="fl-canceled-sum"><span class="fl-canceled-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22"><path fill="currentColor" d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm4.7 13.3a1 1 0 0 1-1.4 1.4L12 13.4l-3.3 3.3a1 1 0 0 1-1.4-1.4l3.3-3.3-3.3-3.3a1 1 0 0 1 1.4-1.4l3.3 3.3 3.3-3.3a1 1 0 0 1 1.4 1.4L13.4 12z"/></svg></span><span class="fl-canceled-txt"><b>Flight canceled?</b><em>Rebooking options, alternate flights and overnight plans</em></span></summary>
<div class="fl-canceled-body" id="fl-canceled-b"><p class="dim">Track a flight to see rebooking options for this route.</p></div>
</details>
</div>
</div>
<div class="fl-panel" id="fl-panel-nearby" role="tabpanel" aria-labelledby="fl-seg-nearby" hidden>
<p class="dim small fl-nearby-hint">Food, rides and things to do near the airport — same picks as under <button type="button" class="fl-linkish" data-jump-seg="plans">If plans change → Delayed</button>.</p>
<div id="fl-nearby" class="fl-nearby"></div>
{flight_cta("bottom")}
</div>
</div>
</div>
</div>
</div>
<div class="fl-toast" id="fl-toast" role="status" aria-live="polite"></div>
<p class="owo-attr">Live aircraft: <a href="https://adsb.lol" target="_blank" rel="noopener">adsb.lol</a> (<a href="https://opendatacommons.org/licenses/odbl/" target="_blank" rel="noopener">ODbL</a>). Routes: adsb.lol / Virtual Radar Server standing data (CC0); routes are typical for the flight number and can differ on the day.
Weather: <a href="https://aviationweather.gov" target="_blank" rel="noopener">aviationweather.gov</a> and the <a href="https://www.weather.gov/" target="_blank" rel="noopener">National Weather Service</a>. Airport status: <a href="https://nasstatus.faa.gov" target="_blank" rel="noopener">FAA NAS Status</a>.
Places: © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a> (ODbL). Map imagery: NASA GIBS / Blue Marble. Not affiliated with any airline or the FAA.</p></div>'''
    page("flight/index.html", "Track my flight · Free flight tracker",
         "Free flight tracker: live position, weather and FAA delays at both airports, storms on the route and a plain-English delay estimate.",
         b, h, "0.5", scripts=("codec-core.js", "flightcore.js", "flight.js"),
         head_extra=f'<link rel="stylesheet" href="../assets/{V("flight.css")}">')

# App Links claim exactly /flight/open (and /flight/open/), not bare /flight — so Track my flight
# stays in the browser. Shared / open-in-app links use /flight/open#v1.…; this tiny page keeps
# those links working when the app is not installed (redirect to /flight/ + hash).
def flight_open_redirect():
    d = ROOT / "flight" / "open"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>Open flight | {APP}</title>"
        f"<link rel=\"canonical\" href=\"{SITE}flight/\">"
        "<meta name=\"robots\" content=\"noindex\">"
        "<script>location.replace(\"/flight/\" + location.search + location.hash);</script></head>"
        f"<body style=\"font-family:system-ui;padding:24px\"><p>Opening your flight: "
        f"<a href=\"/flight/\">{SITE}flight/</a></p></body></html>"
    )



if __name__ == "__main__":
    OUTLOOK.build(); build_og(); home(); watch_page(); outlook_page(); features(); pricing(); privacy(); support(); disclosure(); guides(); gear(); ask(); planner("alert-planner/index.html", "plan"); planner("trip-planner/index.html", "trip"); legacy_planners(); go_page(); get_page(); launches_page(); static_fire_page(); flight_page(); flight_open_redirect(); misc()
    print(f"Built {len(PAGES)} pages")
