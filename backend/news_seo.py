"""SEO delle notizie: metadati, JSON-LD e prerender HTML per i crawler."""
import html
import json
import re

SITE_NAME = "Artes&Tramas 3D"
ARTICLE_CATEGORIES = {"guide", "guida", "tutorial"}
_STRIP_HEAD = [
    r"<title[^>]*>.*?</title>",
    r"<meta[^>]*\sname=\"description\"[^>]*>",
    r"<meta[^>]*\sname=\"robots\"[^>]*>",
    r"<meta[^>]*\sproperty=\"og:[^\"]*\"[^>]*>",
    r"<meta[^>]*\sname=\"twitter:[^\"]*\"[^>]*>",
    r"<link[^>]*\srel=\"canonical\"[^>]*>",
]


def plain_text(content_html: str) -> str:
    txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", content_html or "", flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _clip(text: str, n: int) -> str:
    text = (text or "").strip()
    if len(text) <= n:
        return text
    cut = text[:n - 1].rsplit(" ", 1)[0]
    return cut + "…"


def schema_type(doc: dict) -> str:
    st = doc.get("schema_type") or "auto"
    if st in ("Article", "NewsArticle"):
        return st
    return "Article" if (doc.get("category") or "").strip().lower() in ARTICLE_CATEGORIES else "NewsArticle"


def cover_url(doc: dict, calc_url: str) -> str:
    img = doc.get("cover_image") or ""
    if not img:
        return ""
    if img.startswith("data:"):
        return f"{calc_url}/api/public/news-cover/{doc['_id']}"
    if img.startswith("/"):
        return calc_url + img
    return img


def build_seo(doc: dict, calc_url: str) -> dict:
    slug = doc.get("slug", "")
    canonical = (doc.get("canonical_url") or "").strip() or f"{calc_url}/news/{slug}"
    title = (doc.get("meta_title") or "").strip() or doc.get("title", "")
    desc = (doc.get("meta_description") or "").strip() or (doc.get("excerpt") or "").strip() \
        or _clip(plain_text(doc.get("content_html", "")), 160) or doc.get("title", "")
    image = cover_url(doc, calc_url)
    alt = (doc.get("cover_image_alt") or "").strip() or doc.get("title", "")
    published = doc.get("published_at") or doc.get("created_at") or ""
    modified = doc.get("updated_at") or published
    author = doc.get("author_name") or SITE_NAME
    author_ld = {"@type": "Person", "name": doc["author_name"]} if doc.get("author_name") else {"@type": "Organization", "name": SITE_NAME, "url": calc_url}
    ld = {
        "@context": "https://schema.org",
        "@type": schema_type(doc),
        "headline": _clip(doc.get("title", ""), 110),
        "description": desc,
        "datePublished": published,
        "dateModified": modified,
        "author": author_ld,
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": calc_url},
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "url": canonical,
        "inLanguage": "it-IT",
        "articleSection": doc.get("category", ""),
    }
    if image:
        ld["image"] = {"@type": "ImageObject", "url": image, "caption": doc.get("cover_image_caption") or alt}
    if doc.get("focus_keyword"):
        ld["keywords"] = doc["focus_keyword"]
    return {
        "title": title,
        "full_title": f"{title} · {SITE_NAME}",
        "description": desc,
        "canonical": canonical,
        "image": image,
        "image_alt": alt,
        "type": "article",
        "published_time": published,
        "modified_time": modified,
        "author": author,
        "section": doc.get("category", ""),
        "keyword": doc.get("focus_keyword", ""),
        "json_ld": ld,
    }


def head_tags(seo: dict, noindex: bool = False) -> str:
    e = lambda v: html.escape(str(v or ""), quote=True)
    t = [f'<title data-rh="true">{e(seo["full_title"])}</title>',
         f'<meta data-rh="true" name="description" content="{e(seo["description"])}">',
         f'<meta data-rh="true" name="robots" content="{"noindex, nofollow" if noindex else "index, follow, max-image-preview:large"}">']
    if noindex:
        return "\n".join(t)
    t += [f'<link data-rh="true" rel="canonical" href="{e(seo["canonical"])}">',
          f'<meta data-rh="true" property="og:type" content="{e(seo["type"])}">',
          f'<meta data-rh="true" property="og:title" content="{e(seo["title"])}">',
          f'<meta data-rh="true" property="og:description" content="{e(seo["description"])}">',
          f'<meta data-rh="true" property="og:url" content="{e(seo["canonical"])}">',
          f'<meta data-rh="true" property="og:site_name" content="{SITE_NAME}">',
          '<meta data-rh="true" property="og:locale" content="it_IT">',
          f'<meta data-rh="true" name="twitter:card" content="{"summary_large_image" if seo.get("image") else "summary"}">',
          f'<meta data-rh="true" name="twitter:title" content="{e(seo["title"])}">',
          f'<meta data-rh="true" name="twitter:description" content="{e(seo["description"])}">']
    if seo.get("image"):
        t += [f'<meta data-rh="true" property="og:image" content="{e(seo["image"])}">',
              f'<meta data-rh="true" property="og:image:alt" content="{e(seo["image_alt"])}">',
              f'<meta data-rh="true" name="twitter:image" content="{e(seo["image"])}">',
              f'<meta data-rh="true" name="twitter:image:alt" content="{e(seo["image_alt"])}">']
    if seo.get("type") == "article":
        t += [f'<meta data-rh="true" property="article:published_time" content="{e(seo["published_time"])}">',
              f'<meta data-rh="true" property="article:modified_time" content="{e(seo["modified_time"])}">',
              f'<meta data-rh="true" property="article:author" content="{e(seo["author"])}">',
              f'<meta data-rh="true" property="article:section" content="{e(seo["section"])}">']
    if seo.get("json_ld"):
        ld = json.dumps(seo["json_ld"], ensure_ascii=False).replace("</", "<\\/")
        t.append(f'<script data-rh="true" type="application/ld+json">{ld}</script>')
    return "\n".join(t)


def article_body(doc: dict, seo: dict, content_html: str, related: list = ()) -> str:
    e = lambda v: html.escape(str(v or ""), quote=True)
    img = ""
    if seo.get("image"):
        cap = doc.get("cover_image_caption") or ""
        img = (f'<figure><img src="{e(seo["image"])}" alt="{e(seo["image_alt"])}" title="{e(doc.get("cover_image_title") or doc.get("title"))}">'
               + (f"<figcaption>{e(cap)}</figcaption>" if cap else "") + "</figure>")
    date = (seo.get("published_time") or "")[:10]
    return (f'<article style="max-width:760px;margin:0 auto;padding:24px;font-family:sans-serif">'
            f'<nav><a href="/">Home</a> / <a href="/news">Notizie</a></nav>{img}'
            f'<h1>{e(doc.get("title"))}</h1><p><time datetime="{e(seo.get("published_time"))}">{e(date)}</time> · {e(seo.get("author"))}</p>'
            f'{content_html}{related_links(related)}</article>')


def related_links(items) -> str:
    if not items:
        return ""
    e = lambda v: html.escape(str(v or ""), quote=True)
    lis = "".join(f'<li><a href="/news/{e(n.get("slug"))}">{e(n.get("title"))}</a></li>' for n in items)
    return f"<aside><h2>Potrebbe interessarti anche</h2><ul>{lis}</ul></aside>"


def news_list_body(items: list) -> str:
    e = lambda v: html.escape(str(v or ""), quote=True)
    lis = "".join(f'<li><a href="/news/{e(n.get("slug"))}">{e(n.get("title"))}</a> <p>{e(n.get("excerpt"))}</p></li>' for n in items)
    return f'<main style="max-width:760px;margin:0 auto;padding:24px;font-family:sans-serif"><h1>Notizie</h1><ul>{lis}</ul></main>'


def inject(index_html: str, head: str, body: str) -> str:
    out = index_html
    for pat in _STRIP_HEAD:
        out = re.sub(pat, "", out, flags=re.S | re.I)
    out = out.replace("</head>", head + "\n</head>", 1)
    return re.sub(r'<div id="root">\s*</div>', lambda _m: f'<div id="root">{body}</div>', out, count=1)
