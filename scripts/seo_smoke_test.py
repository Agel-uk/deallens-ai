#!/usr/bin/env python3
"""Static SEO smoke checks for the production sitemap and buying guides."""
from html.parser import HTMLParser
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("guide-power-banks.html", "guide-air-fryers.html", "guide-running-shoes.html", "decision-lab.html", "shopping-hub.html", "amazon.html", "ar.html", "us-shopping.html", "ownership-cost.html")

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.links = []
        self.ids = set()
        self.canonical = []
        self.robots = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h1": self.h1 += 1
        if "id" in attrs: self.ids.add(attrs["id"])
        if tag in ("a", "script", "link") and (tag == "a" or attrs.get("rel") == "stylesheet" or tag == "script"):
            url = attrs.get("href") or attrs.get("src")
            if url: self.links.append(url)
        if tag == "link" and attrs.get("rel") == "canonical": self.canonical.append(attrs.get("href", ""))
        if tag == "meta" and attrs.get("name", "").lower() == "robots": self.robots.append(attrs.get("content", ""))

errors = []
for filename in PAGES:
    content = (ROOT / filename).read_text(encoding="utf-8")
    p = PageParser()
    p.feed(content)
    if not re.search(r"<html\b", content, re.I): errors.append(f"{filename}: missing html element")
    if p.h1 != 1: errors.append(f"{filename}: expected one h1, found {p.h1}")
    expected = f"https://agel-uk.github.io/{filename}"
    if p.canonical != [expected]: errors.append(f"{filename}: canonical incorrect")
    if not any("index" in x and "noindex" not in x for x in p.robots): errors.append(f"{filename}: indexing meta missing")
    for url in p.links:
        if url.startswith(("http:", "https:", "mailto:", "#", "tel:", "data:")): continue
        target = url.split("?", 1)[0].split("#", 1)[0]
        if target and not (ROOT / target).is_file(): errors.append(f"{filename}: missing local reference {url}")

# Protect the production domain and US affiliate tracking from regressions.
robots_text = (ROOT / "robots.txt").read_text(encoding="utf-8")
if "Sitemap: https://agel-uk.github.io/sitemap.xml" not in robots_text:
    errors.append("robots.txt: production sitemap reference missing")
config = (ROOT / "affiliate-config.js").read_text(encoding="utf-8")
if 'US: "deallensai-20"' not in config or "US: true" not in config:
    errors.append("affiliate-config.js: US affiliate ID or activation missing")
home = (ROOT / "index.html").read_text(encoding="utf-8")
if "As an Amazon Associate" not in home:
    errors.append("index.html: affiliate disclosure missing")
home_page = PageParser()
home_page.feed(home)
if not {"search-form", "search-input", "guides", "guide-grid"}.issubset(home_page.ids):
    errors.append("index.html: guide discovery controls missing")

# Validate the sitemap's canonical root URLs and duplicate-free entries.
import xml.etree.ElementTree as ET
sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
locations = [node.text for node in sitemap.findall(".//sm:loc", namespace)]
if not locations: errors.append("sitemap.xml: no URLs found")
if len(locations) != len(set(locations)): errors.append("sitemap.xml: duplicate URLs")
for location in locations:
    if not location or not location.startswith("https://agel-uk.github.io/"):
        errors.append(f"sitemap.xml: unexpected location {location}")
        continue
    suffix = location.removeprefix("https://agel-uk.github.io/")
    target = ROOT / (suffix or "index.html")
    if not target.is_file(): errors.append(f"sitemap.xml: missing local page {location}")
# Ensure every sitemap page has a self-referencing production canonical.
# This prevents accidental mixing of root and /deallens-ai/ URLs.
for location in locations:
    if not location or not location.startswith("https://agel-uk.github.io/"):
        continue
    suffix = location.removeprefix("https://agel-uk.github.io/")
    filename = suffix or "index.html"
    target = ROOT / filename
    if not target.is_file() or not filename.endswith(".html"):
        continue
    parser = PageParser()
    parser.feed(target.read_text(encoding="utf-8"))
    if parser.h1 != 1:
        errors.append(f"{filename}: expected one h1, found {parser.h1}")
    if not any("index" in value and "noindex" not in value for value in parser.robots):
        errors.append(f"{filename}: indexing meta missing")
    if parser.canonical != [location]:
        errors.append(f"{filename}: sitemap/canonical mismatch: {parser.canonical!r} != {location}")

guide_paths = []
for guide_path in sorted(ROOT.glob("guide-*.html")):
    guide_page = PageParser()
    guide_page.feed(guide_path.read_text(encoding="utf-8"))
    if any("noindex" in value.lower() for value in guide_page.robots):
        if f"https://agel-uk.github.io/{guide_path.name}" in locations:
            errors.append(f"sitemap.xml: includes noindex guide {guide_path.name}")
        continue
    guide_paths.append(guide_path)
    expected = f"https://agel-uk.github.io/{guide_path.name}"
    if expected not in locations: errors.append(f"sitemap.xml: guide missing {guide_path.name}")

lab = PageParser()
lab.feed((ROOT / "decision-lab.html").read_text(encoding="utf-8"))
js = (ROOT / "decision-lab.js").read_text(encoding="utf-8")
for element_id in set(re.findall(r"\$\('([^']+)'\)", js)):
    if element_id not in lab.ids: errors.append(f"decision-lab.html: missing JS element {element_id}")
# Every published buying guide should offer a clear research-to-comparison path.
for guide_path in guide_paths:
    guide_content = guide_path.read_text(encoding="utf-8")
    if "dl-next-step" not in guide_content:
        errors.append(f"{guide_path.name}: missing comparison call to action")
    for destination in ("decision-lab.html?category=", "ownership-cost.html", "us-shopping.html"):
        if destination not in guide_content:
            errors.append(f"{guide_path.name}: missing conversion path {destination}")
# Guard against accidentally removing or de-tagging Amazon US affiliate links.
# HTMLParser decodes &amp; in href attributes, so validate the decoded query string.
for guide_path in guide_paths:
    parser = PageParser()
    parser.feed(guide_path.read_text(encoding="utf-8"))
    amazon_links = [url for url in parser.links if url.startswith("https://www.amazon.com/")]
    if not amazon_links:
        errors.append(f"{guide_path.name}: missing direct Amazon US research link")
    for url in amazon_links:
        if not re.search(r"[?&]tag=deallensai-20(?:&|$)", url):
            errors.append(f"{guide_path.name}: Amazon US link missing correct affiliate tag: {url}")

if len(guide_paths) != 16:
    errors.append(f"Expected 16 buying guides, found {len(guide_paths)}")
# Ensure measured buyer paths have instrumentation without hard-coded GA IDs.
for measured in ("index.html", "amazon.html", "us-shopping.html", "decision-lab.html", "ownership-cost.html", "shopping-hub.html"):
    if 'src="analytics.js"' not in (ROOT / measured).read_text(encoding="utf-8"):
        errors.append(f"{measured}: analytics instrumentation missing")
for guide_path in guide_paths:
    if 'src="analytics.js"' not in guide_path.read_text(encoding="utf-8"):
        errors.append(f"{guide_path.name}: analytics instrumentation missing")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("PASS: nine core pages, 16 guide funnels, local links, canonicals and Decision Lab element IDs")
