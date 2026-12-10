#!/usr/bin/env python3
"""GUAU (guau.eus) saioen audio-RSS jarioak sortzen ditu.

Erabilera:
    python guau_rss.py                 # saioak.txt fitxategiko saio guztiak
    python guau_rss.py ekosfera faktoria   # saio jakin batzuk

Saio bakoitzeko <slug>.rss fitxategia sortzen da karpeta honetan.
Slug-a saioaren helbidean dago: https://guau.eus/s/ekosfera -> ekosfera
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

API = "https://guau.eus/api/v1/series/{}"
WEB = "https://guau.eus/s/{}"
KARPETA = Path(__file__).resolve().parent


def lortu(slug):
    req = urllib.request.Request(
        API.format(urllib.parse.quote(slug)),
        headers={"User-Agent": "guaurss/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def url_garbitu(url):
    # MP3 helbideek hutsuneak eta bestelako karaktereak dituzte: kodetu egin behar dira
    p = urllib.parse.urlsplit(url)
    bidea = urllib.parse.quote(urllib.parse.unquote(p.path))
    return urllib.parse.urlunsplit((p.scheme, p.netloc, bidea, p.query, p.fragment))


def iraupena(segundoak):
    s = int(segundoak or 0)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def data(testua):
    if not testua:
        return None
    try:
        return datetime.fromisoformat(testua.replace("Z", "+00:00"))
    except ValueError:
        return None


def irudia(obj):
    for i in obj.get("images") or []:
        if i.get("file"):
            return i["file"]
    return None


def atalak(saioa):
    ikusiak, emaitza = set(), []
    for denboraldia in saioa.get("seasons") or []:
        for e in denboraldia.get("episodes") or []:
            if e.get("id") in ikusiak:
                continue
            mp3 = None
            luzera = "0"
            for a in e.get("source_assets") or []:
                if a.get("mp323lufs"):
                    mp3 = a["mp323lufs"]
                    luzera = str(a.get("mp323lufs_length") or "0")
                    break
            if not mp3:
                continue
            ikusiak.add(e.get("id"))
            noiz = data(e.get("published_on")) or data(e.get("broadcasted_date")) or data(e.get("start_date"))
            emaitza.append((noiz, e, mp3, luzera))
    emaitza.sort(key=lambda x: x[0].timestamp() if x[0] else 0, reverse=True)
    return emaitza


def rss_sortu(slug, saioa):
    izenburua = saioa.get("title") or slug
    deskribapena = saioa.get("description") or izenburua
    katea = (saioa.get("station") or {}).get("name")
    if katea:
        izenburua_osoa = f"{izenburua} - {katea}"
    else:
        izenburua_osoa = izenburua
    esteka = WEB.format(slug)
    azala = irudia(saioa)

    l = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">',
        "<channel>",
        f"<title>{escape(izenburua_osoa)}</title>",
        f"<link>{escape(esteka)}</link>",
        f"<description>{escape(deskribapena)}</description>",
        "<language>eu</language>",
    ]
    if katea:
        l.append(f"<itunes:author>{escape(katea)}</itunes:author>")
    if azala:
        l.append(f'<itunes:image href="{escape(azala)}"/>')
        l.append(f"<image><url>{escape(azala)}</url><title>{escape(izenburua_osoa)}</title><link>{escape(esteka)}</link></image>")

    for noiz, e, mp3, luzera in atalak(saioa):
        titulua = e.get("title") or izenburua
        if noiz:
            titulua = f"{titulua} ({noiz:%Y/%m/%d})"
        atal_esteka = f"https://guau.eus/m/{e['slug']}" if e.get("slug") else esteka
        l.append("<item>")
        l.append(f"<title>{escape(titulua)}</title>")
        l.append(f"<link>{escape(atal_esteka)}</link>")
        l.append(f"<description>{escape(e.get('description') or titulua)}</description>")
        l.append(f'<enclosure url="{escape(url_garbitu(mp3))}" length="{escape(luzera)}" type="audio/mpeg"/>')
        l.append(f'<guid isPermaLink="false">guau-{e.get("id")}</guid>')
        if noiz:
            l.append(f"<pubDate>{format_datetime(noiz)}</pubDate>")
        if e.get("duration"):
            l.append(f"<itunes:duration>{iraupena(e['duration'])}</itunes:duration>")
        atal_irudia = irudia(e)
        if atal_irudia:
            l.append(f'<itunes:image href="{escape(atal_irudia)}"/>')
        l.append("</item>")

    l += ["</channel>", "</rss>", ""]
    return "\n".join(l)


def slugak_irakurri():
    if len(sys.argv) > 1:
        return sys.argv[1:]
    fitxategia = KARPETA / "saioak.txt"
    slugak = []
    for lerroa in fitxategia.read_text(encoding="utf-8").splitlines():
        lerroa = lerroa.split("#", 1)[0].strip()
        if not lerroa:
            continue
        # Helbide osoa ere onartzen da: https://guau.eus/s/ekosfera
        slugak.append(lerroa.rstrip("/").rsplit("/", 1)[-1])
    return slugak


def main():
    ondo = 0
    slugak = slugak_irakurri()
    for slug in slugak:
        try:
            saioa = lortu(slug)
            xml = rss_sortu(slug, saioa)
            (KARPETA / f"{slug}.rss").write_text(xml, encoding="utf-8")
            print(f"OK   {slug}: {xml.count('<item>')} atal")
            ondo += 1
        except Exception as err:
            print(f"HUTS {slug}: {err}", file=sys.stderr)
    if slugak and ondo == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
