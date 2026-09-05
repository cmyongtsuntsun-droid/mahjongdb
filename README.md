# YouTube麻雀チャンネルDB

`麻雀db.txt` の設計メモを元にしたSQLiteデータベースです。

## 生成

```powershell
python .\build_database.py --overwrite
```

生成されるDB:

```text
mahjong_youtube_channels.sqlite
```

## 主なテーブル

- `channels`: チャンネル基本情報、分類、リンク
- `youtube_metrics`: 登録者数、動画数、再生数などの時系列スナップショット
- `mahjong_profiles`: 麻雀種別、ゲーム、ルール、出演者、所属
- `content_features`: 講座、対局配信、切り抜き、点数計算などの有無
- `beginner_evaluations`: 初心者向け評価とおすすめ対象
- `seo`: SEOタイトル、説明文、タグ、関連記事
- `monetization`: アフィリエイト、商品、メンバーシップ等
- `operations`: 公開状態、確認日、リンク切れ、管理メモ
- `reference_values`: 分類・種別・団体などのマスタ値

## CSV投入

`麻雀db.txt` の「CSVで作る場合のおすすめカラム」に近いCSVを投入できます。

```powershell
python .\import_channels_csv.py .\channels.csv
```

投入後は `channel_overview` ビューで一覧向けの結合済みデータを確認できます。

```sql
SELECT channel_name, main_category, subscriber_count, tags
FROM channel_overview
ORDER BY subscriber_count DESC;
```

## YouTube実データ取得

APIキーなしで、`yt-dlp` のYouTube検索結果とYouTube公式RSSから実チャンネルを取得できます。

```powershell
python .\fetch_active_channels.py --target 300 --limit-per-query 150 --sleep 0.1 --replace
```

この取得では、候補チャンネルのRSSを確認し、直近90日に麻雀関連動画があるチャンネルだけを対象にします。その上で、直近30日・90日の麻雀関連投稿本数が多い順に上位チャンネルを登録します。登録者数はYouTube Data APIを使っていないため未取得です。

直近動画は `channel_recent_videos` に保存されます。

## サイト生成

SQLiteの内容から静的サイト用データを生成します。

```powershell
python .\generate_site.py
```

生成後は以下をブラウザで開けます。

```text
site\index.html
```

本番公開時はcanonical、OGP URL、sitemapのURLを実ドメインに合わせます。

```powershell
python .\generate_site.py --site-url https://example.com
```

SEO用に以下も生成されます。

- `site\sitemap.xml`
- `site\robots.txt`

サイトは静的なカテゴリページ（`category/{slug}/`）とチャンネル個別ページ（`channel/{slug}/`）を生成します。検索・絞り込みUIのクエリURL（`?q=...` など）はアプリ側で `noindex,follow` とし、検索対象は正規の静的URLへ集約します。

生成時には、カテゴリページ、全チャンネル個別ページ、初期HTMLの代表チャンネル一覧、全ページを含む `sitemap.xml`、`robots.txt` を更新します。
