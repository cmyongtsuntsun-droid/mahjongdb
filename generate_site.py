from __future__ import annotations

import argparse
import html
import json
import os
import re
import sqlite3
import shutil
from pathlib import Path
from urllib.parse import quote


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "mahjong_youtube_channels.sqlite"
SITE_DIR = ROOT / "site"
DEFAULT_SITE_URL = os.environ.get("SITE_URL", "https://mahjong-youtube-db.example.com")
SITE_NAME = "麻雀YouTubeチャンネルDB"
SITE_DESCRIPTION = "更新頻度の高い麻雀YouTubeチャンネル300件を検索・比較できるデータベース。初心者向け、Mリーグ、雀魂、VTuber、切り抜き、麻雀講座を分類して掲載。"


def parse_note(note: str | None) -> dict[str, int]:
    values: dict[str, int] = {}
    if not note:
        return values
    for key, value in re.findall(r"([a-zA-Z0-9_]+)=([0-9]+)", note):
        values[key] = int(value)
    return values


def split_csvish(value: str | None) -> list[str]:
    if not value:
        return []
    parts = re.split(r"[,、/]+", value)
    cleaned: list[str] = []
    for part in parts:
        item = re.sub(r"\s+", " ", part).strip()
        if item and item not in cleaned:
            cleaned.append(item)
    return cleaned


def h(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def slug_path(value: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z_-]+", "-", value).strip("-").lower()
    return slug or quote(value, safe="")


def clean_site_url(value: str) -> str:
    return value.rstrip("/")


def absolute_url(site_url: str, path: str) -> str:
    return f"{clean_site_url(site_url)}/{path.lstrip('/')}"


def json_ld(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def page_head(
    *,
    title: str,
    description: str,
    canonical: str,
    image_url: str,
    css_path: str,
    structured_data: list[dict],
    noindex: bool = False,
) -> str:
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large"
    schema = "\n".join(
        f'  <script type="application/ld+json">{json_ld(item)}</script>' for item in structured_data
    )
    return f"""<meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{h(title)}</title>
  <meta name="description" content="{h(description)}">
  <meta name="robots" content="{robots}">
  <link rel="canonical" href="{h(canonical)}">
  <link rel="icon" href="{css_path}favicon.ico" sizes="any">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{h(SITE_NAME)}">
  <meta property="og:title" content="{h(title)}">
  <meta property="og:description" content="{h(description)}">
  <meta property="og:url" content="{h(canonical)}">
  <meta property="og:image" content="{h(image_url)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{h(title)}">
  <meta name="twitter:description" content="{h(description)}">
  <meta name="twitter:image" content="{h(image_url)}">
{schema}
  <link rel="stylesheet" href="{css_path}styles.css">"""


def fetch_channels(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT
            v.*,
            c.description,
            c.thumbnail_url,
            c.banner_url,
            c.language,
            c.region,
            c.audience,
            seo.meta_title,
            seo.meta_description,
            seo.pros,
            seo.cons,
            seo.recommended_points,
            cf.has_beginner_lessons,
            cf.has_advanced_lessons,
            cf.has_live_play,
            cf.has_game_commentary,
            cf.has_tournament_stream,
            cf.has_collaboration,
            cf.has_shorts,
            cf.has_highlight_videos,
            cf.has_cutout_content,
            cf.has_score_review,
            cf.has_what_to_discard,
            cf.has_point_calculation,
            op.editor_note,
            op.data_source,
            op.source_url
        FROM channel_overview v
        JOIN channels c ON c.id = v.id
        LEFT JOIN seo ON seo.channel_id = v.id
        LEFT JOIN content_features cf ON cf.channel_id = v.id
        LEFT JOIN operations op ON op.channel_id = v.id
        ORDER BY
            COALESCE(v.is_featured, 0) DESC,
            COALESCE(v.latest_video_date, '') DESC,
            v.channel_name ASC
        """
    ).fetchall()

    channels: list[dict] = []
    for row in rows:
        data = dict(row)
        note_values = parse_note(data.get("editor_note"))
        recent_rows = conn.execute(
            """
            SELECT video_id, title, video_url, published_at
            FROM channel_recent_videos
            WHERE channel_id = ?
            ORDER BY published_at DESC
            LIMIT 5
            """,
            (data["id"],),
        ).fetchall()
        features = [
            ("初心者講座", data.get("has_beginner_lessons")),
            ("上級講座", data.get("has_advanced_lessons")),
            ("生配信", data.get("has_live_play")),
            ("実況解説", data.get("has_game_commentary")),
            ("大会配信", data.get("has_tournament_stream")),
            ("コラボ", data.get("has_collaboration")),
            ("Shorts", data.get("has_shorts")),
            ("ハイライト", data.get("has_highlight_videos")),
            ("切り抜き", data.get("has_cutout_content")),
            ("牌譜検討", data.get("has_score_review")),
            ("何切る", data.get("has_what_to_discard")),
            ("点数計算", data.get("has_point_calculation")),
        ]
        channels.append(
            {
                "id": data["id"],
                "name": data["channel_name"],
                "slug": data["slug"],
                "url": data["channel_url"],
                "channelId": data["youtube_channel_id"],
                "handle": data["handle"],
                "thumbnailUrl": data["thumbnail_url"],
                "shortDescription": data["short_description"],
                "description": data["description"],
                "category": data["main_category"],
                "subCategory": data["sub_category"],
                "type": data["channel_type"],
                "targetLevel": data["target_level"],
                "contentStyle": data["content_style"],
                "mahjongType": data["mahjong_type"],
                "platforms": split_csvish(data["game_platforms"]),
                "hostName": data["host_name"],
                "professionalStatus": data["professional_status"],
                "association": data["mahjong_association"],
                "mLeagueTeam": data["m_league_team"],
                "videoCount": data["video_count"],
                "averageViews": data["average_views"],
                "latestVideoDate": data["latest_video_date"],
                "uploadFrequency": data["upload_frequency"],
                "beginnerFriendly": bool(data["beginner_friendly"]),
                "learningScore": data["learning_score"],
                "recommendedLevel": data["recommended_level"],
                "tags": split_csvish(data["tags"]),
                "language": data["language"],
                "region": data["region"],
                "audience": data["audience"],
                "metaTitle": data["meta_title"],
                "metaDescription": data["meta_description"],
                "pros": data["pros"],
                "cons": data["cons"],
                "recommendedPoints": data["recommended_points"],
                "features": [label for label, enabled in features if enabled],
                "mahjongRecent30d": note_values.get("mahjong_recent_30d", 0),
                "mahjongRecent90d": note_values.get("mahjong_recent_90d", 0),
                "totalRecent30d": note_values.get("total_recent_30d", 0),
                "totalRecent90d": note_values.get("total_recent_90d", 0),
                "searchHits": note_values.get("search_hits", 0),
                "lastCheckedAt": data["last_checked_at"],
                "dataSource": data["data_source"],
                "sourceUrl": data["source_url"],
                "recentVideos": [
                    {
                        "id": video["video_id"],
                        "title": video["title"],
                        "url": video["video_url"],
                        "publishedAt": video["published_at"],
                    }
                    for video in recent_rows
                ],
            }
        )
    return channels


def build_payload(channels: list[dict]) -> dict:
    categories = sorted({channel["category"] for channel in channels})
    frequencies = ["週3回以上", "週2回程度", "週1回程度", "月1回以上", "不定期"]
    updated = max((channel["lastCheckedAt"] for channel in channels if channel["lastCheckedAt"]), default="")
    return {
        "generatedAt": updated,
        "stats": {
            "channelCount": len(channels),
            "weeklyOrMore": sum(1 for channel in channels if channel["uploadFrequency"] in {"週3回以上", "週2回程度", "週1回程度"}),
            "highFrequency": sum(1 for channel in channels if channel["uploadFrequency"] == "週3回以上"),
            "beginnerFriendly": sum(1 for channel in channels if channel["beginnerFriendly"]),
            "recentVideoCount": sum(len(channel["recentVideos"]) for channel in channels),
        },
        "filters": {
            "categories": categories,
            "frequencies": [frequency for frequency in frequencies if any(channel["uploadFrequency"] == frequency for channel in channels)],
        },
        "channels": channels,
    }


def enrich_paths(channels: list[dict]) -> None:
    for channel in channels:
        channel["pagePath"] = f"channel/{slug_path(channel['slug'])}/"
        channel["categorySlug"] = slug_path(channel["category"])
        channel["categoryPath"] = f"category/{channel['categorySlug']}/"


def analytics_tag() -> str:
    return """<!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-GJSHB09934"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());

    gtag('config', 'G-GJSHB09934');
  </script>"""


def static_header(prefix: str = "") -> str:
    return f"""<header class="app-header compact-header">
    <div class="header-inner">
      <div class="brand-block">
        <p class="kicker">Mahjong YouTube Channel Database</p>
        <p class="site-title"><a href="{prefix}index.html">{h(SITE_NAME)}</a></p>
      </div>
      <nav class="static-nav" aria-label="主要ページ">
        <a href="{prefix}index.html">検索</a>
        <a href="{prefix}sitemap.xml">サイトマップ</a>
      </nav>
    </div>
  </header>"""


def page_shell(head: str, body: str, prefix: str = "") -> str:
    return f"""<!doctype html>
<html lang="ja">
<head>
  {head}
  {analytics_tag()}
</head>
<body>
  {static_header(prefix)}
  {body}
</body>
</html>
"""


def channel_card_static(channel: dict, prefix: str = "") -> str:
    tags = "".join(f'<span class="tag">{h(tag)}</span>' for tag in channel["tags"][:4])
    return f"""<article class="seo-list-card">
      <h3><a href="{h(prefix + channel['pagePath'])}">{h(channel['name'])}</a></h3>
      <p>{h(channel['shortDescription'])}</p>
      <dl>
        <div><dt>更新頻度</dt><dd>{h(channel['uploadFrequency'])}</dd></div>
        <div><dt>30日投稿</dt><dd>{h(channel['mahjongRecent30d'])}本</dd></div>
        <div><dt>分類</dt><dd>{h(channel['category'])}</dd></div>
      </dl>
      <div class="tag-row">{tags}</div>
    </article>"""


def render_category_pages(channels: list[dict], site_url: str) -> list[str]:
    written: list[str] = []
    image_url = absolute_url(site_url, "ogp.png")
    groups: dict[str, list[dict]] = {}
    for channel in channels:
        groups.setdefault(channel["category"], []).append(channel)

    for category, rows in groups.items():
        rows.sort(key=lambda item: (item["mahjongRecent30d"], item["mahjongRecent90d"], item["latestVideoDate"] or ""), reverse=True)
        slug = slug_path(category)
        url_path = f"category/{slug}/"
        path = SITE_DIR / url_path / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        title = f"{category}の麻雀YouTubeチャンネル一覧 | {SITE_NAME}"
        description = f"{category}に分類される麻雀YouTubeチャンネル{len(rows)}件を、更新頻度・直近投稿日・麻雀関連投稿本数で比較できます。"
        canonical = absolute_url(site_url, url_path)
        item_list = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": title,
            "numberOfItems": len(rows),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": index,
                    "url": absolute_url(site_url, row["pagePath"]),
                    "name": row["name"],
                }
                for index, row in enumerate(rows[:50], start=1)
            ],
        }
        breadcrumb = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": absolute_url(site_url, "")},
                {"@type": "ListItem", "position": 2, "name": category, "item": canonical},
            ],
        }
        head = page_head(
            title=title,
            description=description,
            canonical=canonical,
            image_url=image_url,
            css_path="../../",
            structured_data=[item_list, breadcrumb],
        )
        cards = "\n".join(channel_card_static(row, prefix="../../") for row in rows)
        body = f"""<main class="seo-page">
    <nav class="breadcrumbs"><a href="../../index.html">トップ</a><span>{h(category)}</span></nav>
    <h1>{h(category)}の麻雀YouTubeチャンネル一覧</h1>
    <p class="lead">{h(description)}</p>
    <section class="seo-summary-grid">
      <div><strong>{len(rows)}</strong><span>掲載チャンネル</span></div>
      <div><strong>{sum(1 for row in rows if row['uploadFrequency'] == '週3回以上')}</strong><span>週3回以上</span></div>
      <div><strong>{sum(row['mahjongRecent30d'] for row in rows)}</strong><span>30日投稿合計</span></div>
    </section>
    <section class="seo-list">{cards}</section>
  </main>"""
        path.write_text(page_shell(head, body, prefix="../../"), encoding="utf-8")
        written.append(url_path)
    return written


def render_channel_pages(channels: list[dict], site_url: str) -> list[str]:
    written: list[str] = []
    image_url = absolute_url(site_url, "ogp.png")
    for channel in channels:
        path = SITE_DIR / channel["pagePath"] / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        title = f"{channel['name']}とは？麻雀YouTubeチャンネル情報 | {SITE_NAME}"
        description = (
            f"{channel['name']}の麻雀YouTubeチャンネル情報。"
            f"{channel['category']}、更新頻度{channel['uploadFrequency']}、直近30日麻雀関連投稿{channel['mahjongRecent30d']}本。"
        )
        canonical = absolute_url(site_url, channel["pagePath"])
        breadcrumb = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": absolute_url(site_url, "")},
                {"@type": "ListItem", "position": 2, "name": channel["category"], "item": absolute_url(site_url, channel["categoryPath"])},
                {"@type": "ListItem", "position": 3, "name": channel["name"], "item": canonical},
            ],
        }
        web_page = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title,
            "description": description,
            "url": canonical,
            "about": {
                "@type": "WebSite",
                "name": channel["name"],
                "url": channel["url"],
            },
            "dateModified": channel["lastCheckedAt"],
        }
        videos = "\n".join(
            f'<li><a href="{h(video["url"])}" target="_blank" rel="noopener">{h(video["title"])}</a><time>{h(video["publishedAt"][:10])}</time></li>'
            for video in channel["recentVideos"]
        )
        tags = "".join(f'<span class="tag">{h(tag)}</span>' for tag in channel["tags"])
        features = "".join(f'<span class="tag">{h(feature)}</span>' for feature in channel["features"]) or '<span class="tag">未分類</span>'
        head = page_head(
            title=title,
            description=description,
            canonical=canonical,
            image_url=image_url,
            css_path="../../",
            structured_data=[web_page, breadcrumb],
        )
        body = f"""<main class="seo-page channel-seo-page">
    <nav class="breadcrumbs"><a href="../../index.html">トップ</a><a href="../../{h(channel['categoryPath'])}">{h(channel['category'])}</a><span>{h(channel['name'])}</span></nav>
    <h1>{h(channel['name'])}</h1>
    <p class="lead">{h(description)}</p>
    <section class="seo-summary-grid">
      <div><strong>{h(channel['uploadFrequency'])}</strong><span>更新頻度</span></div>
      <div><strong>{h(channel['mahjongRecent30d'])}</strong><span>30日投稿</span></div>
      <div><strong>{h(channel['latestVideoDate'])}</strong><span>最新投稿日</span></div>
      <div><strong>{h(channel['averageViews'] or '-')}</strong><span>平均再生</span></div>
    </section>
    <section class="seo-detail">
      <h2>チャンネル概要</h2>
      <p>{h(channel['shortDescription'])}</p>
      <dl class="seo-dl">
        <div><dt>分類</dt><dd>{h(channel['category'])} / {h(channel['subCategory'])}</dd></div>
        <div><dt>対象レベル</dt><dd>{h(channel['targetLevel'])}</dd></div>
        <div><dt>コンテンツ傾向</dt><dd>{h(channel['contentStyle'])}</dd></div>
        <div><dt>麻雀種別</dt><dd>{h(channel['mahjongType'])}</dd></div>
        <div><dt>ハンドル</dt><dd>{h(channel['handle'])}</dd></div>
      </dl>
      <div class="tag-row">{tags}</div>
      <div class="tag-row">{features}</div>
      <p><a class="primary-button" href="{h(channel['url'])}" target="_blank" rel="noopener">YouTubeチャンネルを開く</a></p>
    </section>
    <section class="seo-detail">
      <h2>直近動画</h2>
      <ul class="seo-video-list">{videos}</ul>
    </section>
  </main>"""
        path.write_text(page_shell(head, body, prefix="../../"), encoding="utf-8")
        written.append(channel["pagePath"])
    return written


def render_sitemap(paths: list[str], site_url: str, lastmod: str) -> None:
    urls = [""] + paths
    entries = []
    for path in urls:
        priority = "1.0" if path == "" else ("0.8" if path.startswith("category/") else "0.6")
        entries.append(
            f"""  <url>
    <loc>{h(absolute_url(site_url, path))}</loc>
    <lastmod>{h(lastmod)}</lastmod>
    <changefreq>daily</changefreq>
    <priority>{priority}</priority>
  </url>"""
        )
    sitemap = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
""" + "\n".join(entries) + "\n</urlset>\n"
    (SITE_DIR / "sitemap.xml").write_text(sitemap, encoding="utf-8")


def render_robots(site_url: str) -> None:
    robots = f"""User-agent: *
Allow: /

Sitemap: {absolute_url(site_url, "sitemap.xml")}
"""
    (SITE_DIR / "robots.txt").write_text(robots, encoding="utf-8")


def render_index_seo_content(channels: list[dict], payload: dict, site_url: str) -> None:
    """Add crawlable stats, representative channel links, and clean category links."""
    path = SITE_DIR / "index.html"
    document = path.read_text(encoding="utf-8")
    stats = payload["stats"]
    replacements = {
        'id="statChannels">0': f'id="statChannels">{stats["channelCount"]}',
        'id="statWeekly">0': f'id="statWeekly">{stats["weeklyOrMore"]}',
        'id="statHigh">0': f'id="statHigh">{stats["highFrequency"]}',
        'id="statVideos">0': f'id="statVideos">{stats["recentVideoCount"]}',
        'id="resultCount">0': f'id="resultCount">{stats["channelCount"]}',
    }
    for old, new in replacements.items():
        document = document.replace(old, new)

    for category in payload["filters"]["categories"]:
        encoded = quote(category, safe="")
        slug = slug_path(category)
        document = document.replace(
            f'./index.html?category={encoded}',
            f'./category/{slug}/',
        )

    representative = sorted(
        channels,
        key=lambda item: (item["mahjongRecent30d"], item["mahjongRecent90d"], item["latestVideoDate"] or ""),
        reverse=True,
    )[:24]
    cards = "\n".join(channel_card_static(channel) for channel in representative)
    static_section = f"""<section class="seo-static-results" aria-label="掲載チャンネル一覧">
      <h2>掲載チャンネルから探す</h2>
      <p>直近90日以内に麻雀関連動画が確認できたチャンネルを、更新頻度と投稿実績の新しい順に掲載しています。</p>
      <div class="seo-list">{cards}</div>
    </section>
"""
    marker = '    <section class="seo-index-content"'
    if 'class="seo-static-results"' not in document:
        document = document.replace(marker, static_section + marker, 1)
    path.write_text(document, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the static Mahjong YouTube channel site.")
    parser.add_argument("--site-url", default=DEFAULT_SITE_URL, help="Production site URL for canonical URLs and sitemap.")
    args = parser.parse_args()

    site_url = clean_site_url(args.site_url)
    SITE_DIR.mkdir(exist_ok=True)
    for generated_dir in [SITE_DIR / "channels", SITE_DIR / "categories"]:
        if generated_dir.exists():
            shutil.rmtree(generated_dir)
    for generated_dir in [SITE_DIR / "channel", SITE_DIR / "category"]:
        if generated_dir.exists():
            shutil.rmtree(generated_dir)

    with sqlite3.connect(DB_PATH) as conn:
        channels = fetch_channels(conn)
    enrich_paths(channels)
    payload = build_payload(channels)
    data_js = "window.MAHJONG_CHANNEL_DB = "
    data_js += json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data_js += ";\n"
    (SITE_DIR / "data.js").write_text(data_js, encoding="utf-8")

    render_index_seo_content(channels, payload, site_url)
    category_paths = render_category_pages(channels, site_url)
    channel_paths = render_channel_pages(channels, site_url)
    render_sitemap(category_paths + channel_paths, site_url, payload["generatedAt"])
    render_robots(site_url)
    print(SITE_DIR / "data.js")
    print(f"generated_pages={1 + len(category_paths) + len(channel_paths)}")


if __name__ == "__main__":
    main()
