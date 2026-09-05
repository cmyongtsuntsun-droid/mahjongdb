const db = window.MAHJONG_CHANNEL_DB;
const params = new URLSearchParams(window.location.search);
if (params.toString()) {
  const robots = document.querySelector('meta[name="robots"]') || document.createElement("meta");
  robots.name = "robots";
  robots.content = "noindex,follow";
  if (!robots.parentNode) document.head.appendChild(robots);
}
const state = {
  query: params.get("q")?.trim().toLowerCase() || "",
  category: params.get("category") || "",
  frequency: "",
  level: "",
  sort: "recent30",
  view: "cards",
};

const els = {
  statChannels: document.querySelector("#statChannels"),
  statWeekly: document.querySelector("#statWeekly"),
  statHigh: document.querySelector("#statHigh"),
  statVideos: document.querySelector("#statVideos"),
  searchInput: document.querySelector("#searchInput"),
  categorySelect: document.querySelector("#categorySelect"),
  frequencySelect: document.querySelector("#frequencySelect"),
  levelSelect: document.querySelector("#levelSelect"),
  sortSelect: document.querySelector("#sortSelect"),
  cardViewButton: document.querySelector("#cardViewButton"),
  tableViewButton: document.querySelector("#tableViewButton"),
  resetButton: document.querySelector("#resetButton"),
  categoryBreakdown: document.querySelector("#categoryBreakdown"),
  frequencyBreakdown: document.querySelector("#frequencyBreakdown"),
  resultCount: document.querySelector("#resultCount"),
  cardsView: document.querySelector("#cardsView"),
  tableView: document.querySelector("#tableView"),
  detailOverlay: document.querySelector("#detailOverlay"),
  detailPanel: document.querySelector("#detailPanel"),
  detailContent: document.querySelector("#detailContent"),
  closeDetailButton: document.querySelector("#closeDetailButton"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return new Intl.NumberFormat("ja-JP").format(value);
}

function compactDate(value) {
  if (!value) return "-";
  return value.slice(0, 10);
}

function initials(name) {
  return [...String(name || "麻")].slice(0, 2).join("");
}

function frequencyWeight(value) {
  return {
    "週3回以上": 5,
    "週2回程度": 4,
    "週1回程度": 3,
    "月1回以上": 2,
    "不定期": 1,
  }[value] || 0;
}

function setup() {
  els.statChannels.textContent = formatNumber(db.stats.channelCount);
  els.statWeekly.textContent = formatNumber(db.stats.weeklyOrMore);
  els.statHigh.textContent = formatNumber(db.stats.highFrequency);
  els.statVideos.textContent = formatNumber(db.stats.recentVideoCount);
  els.searchInput.value = state.query;

  fillSelect(els.categorySelect, "すべて", db.filters.categories);
  fillSelect(els.frequencySelect, "すべて", db.filters.frequencies);
  els.categorySelect.value = state.category;
  bindEvents();
  render();
  openInitialChannel();
}

function fillSelect(select, firstLabel, values) {
  select.innerHTML = `<option value="">${escapeHtml(firstLabel)}</option>`;
  values.forEach((value) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    select.appendChild(option);
  });
}

function bindEvents() {
  els.searchInput.addEventListener("input", (event) => {
    state.query = event.target.value.trim().toLowerCase();
    render();
  });
  els.categorySelect.addEventListener("change", (event) => {
    state.category = event.target.value;
    render();
  });
  els.frequencySelect.addEventListener("change", (event) => {
    state.frequency = event.target.value;
    render();
  });
  els.levelSelect.addEventListener("change", (event) => {
    state.level = event.target.value;
    render();
  });
  els.sortSelect.addEventListener("change", (event) => {
    state.sort = event.target.value;
    render();
  });
  els.cardViewButton.addEventListener("click", () => setView("cards"));
  els.tableViewButton.addEventListener("click", () => setView("table"));
  els.resetButton.addEventListener("click", resetFilters);
  els.closeDetailButton.addEventListener("click", closeDetail);
  els.detailOverlay.addEventListener("click", closeDetail);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeDetail();
  });
}

function setView(view) {
  state.view = view;
  els.cardViewButton.classList.toggle("active", view === "cards");
  els.tableViewButton.classList.toggle("active", view === "table");
  render();
}

function resetFilters() {
  state.query = "";
  state.category = "";
  state.frequency = "";
  state.level = "";
  state.sort = "recent30";
  els.searchInput.value = "";
  els.categorySelect.value = "";
  els.frequencySelect.value = "";
  els.levelSelect.value = "";
  els.sortSelect.value = "recent30";
  render();
}

function matchesLevel(channel) {
  if (!state.level) return true;
  const level = `${channel.targetLevel} ${channel.recommendedLevel}`.toLowerCase();
  if (state.level === "beginner") return channel.beginnerFriendly || level.includes("初心者");
  if (state.level === "viewer") return level.includes("観戦者");
  if (state.level === "advanced") return level.includes("中級") || level.includes("上級");
  return true;
}

function matchesQuery(channel) {
  if (!state.query) return true;
  const haystack = [
    channel.name,
    channel.handle,
    channel.category,
    channel.subCategory,
    channel.type,
    channel.targetLevel,
    channel.contentStyle,
    channel.mahjongType,
    channel.shortDescription,
    channel.tags.join(" "),
    channel.features.join(" "),
    channel.recentVideos.map((video) => video.title).join(" "),
  ].join(" ").toLowerCase();
  return haystack.includes(state.query);
}

function filteredChannels() {
  const rows = db.channels.filter((channel) => {
    if (state.category && channel.category !== state.category) return false;
    if (state.frequency && channel.uploadFrequency !== state.frequency) return false;
    if (!matchesLevel(channel)) return false;
    return matchesQuery(channel);
  });

  rows.sort((a, b) => {
    if (state.sort === "latest") {
      return String(b.latestVideoDate || "").localeCompare(String(a.latestVideoDate || ""));
    }
    if (state.sort === "views") {
      return (b.averageViews || 0) - (a.averageViews || 0);
    }
    if (state.sort === "name") {
      return a.name.localeCompare(b.name, "ja");
    }
    return (
      (b.mahjongRecent30d || 0) - (a.mahjongRecent30d || 0) ||
      (b.mahjongRecent90d || 0) - (a.mahjongRecent90d || 0) ||
      frequencyWeight(b.uploadFrequency) - frequencyWeight(a.uploadFrequency) ||
      String(b.latestVideoDate || "").localeCompare(String(a.latestVideoDate || ""))
    );
  });
  return rows;
}

function render() {
  const channels = filteredChannels();
  els.resultCount.textContent = formatNumber(channels.length);
  renderBreakdown(els.categoryBreakdown, channels, "category");
  renderBreakdown(els.frequencyBreakdown, channels, "uploadFrequency");
  renderCards(channels);
  renderTable(channels);
  els.cardsView.classList.toggle("hidden", state.view !== "cards");
  els.tableView.classList.toggle("hidden", state.view !== "table");
}

function openInitialChannel() {
  const slug = params.get("channel");
  if (!slug) return;
  const channel = db.channels.find((item) => item.slug === slug);
  if (channel) openDetail(channel.id);
}

function renderBreakdown(container, channels, key) {
  const counts = new Map();
  channels.forEach((channel) => counts.set(channel[key], (counts.get(channel[key]) || 0) + 1));
  const max = Math.max(...counts.values(), 1);
  container.innerHTML = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "ja"))
    .slice(0, 8)
    .map(([label, count]) => {
      const width = Math.max(4, Math.round((count / max) * 100));
      return `
        <div class="breakdown-row">
          <span>${escapeHtml(label)}</span>
          <strong>${formatNumber(count)}</strong>
          <div class="bar"><span style="width:${width}%"></span></div>
        </div>
      `;
    })
    .join("");
}

function renderCards(channels) {
  els.cardsView.innerHTML = channels.map(cardTemplate).join("");
  els.cardsView.querySelectorAll("[data-detail]").forEach((button) => {
    button.addEventListener("click", () => openDetail(button.dataset.detail));
  });
}

function cardTemplate(channel) {
  const image = channel.thumbnailUrl
    ? `<img src="${escapeHtml(channel.thumbnailUrl)}" alt="" loading="lazy" onerror="this.classList.add('hidden');this.nextElementSibling.classList.remove('hidden')"><div class="thumb-fallback hidden">${escapeHtml(initials(channel.name))}</div>`
    : `<div class="thumb-fallback">${escapeHtml(initials(channel.name))}</div>`;
  const tags = channel.tags.slice(0, 4).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("");
  return `
    <article class="channel-card">
      <div class="thumb">
        ${image}
        <span class="frequency-badge">${escapeHtml(channel.uploadFrequency)}</span>
      </div>
      <div class="card-body">
        <div class="card-title-row">
          <h3>${escapeHtml(channel.name)}</h3>
          <span class="category-pill">${escapeHtml(channel.category)}</span>
        </div>
        <p class="description">${escapeHtml(channel.shortDescription)}</p>
        <div class="metric-row">
          <div class="metric"><strong>${formatNumber(channel.mahjongRecent30d)}</strong><span>30日投稿</span></div>
          <div class="metric"><strong>${formatNumber(channel.averageViews)}</strong><span>平均再生</span></div>
          <div class="metric"><strong>${compactDate(channel.latestVideoDate)}</strong><span>最新投稿日</span></div>
        </div>
        <div class="tag-row">${tags}</div>
        <div class="card-actions">
          <button class="ghost-button" type="button" data-detail="${escapeHtml(channel.id)}">詳細</button>
          <a class="ghost-button" href="./${escapeHtml(channel.pagePath)}">ページ</a>
          <a class="primary-button" href="${escapeHtml(channel.url)}" target="_blank" rel="noopener">YouTube</a>
        </div>
      </div>
    </article>
  `;
}

function renderTable(channels) {
  els.tableView.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>チャンネル</th>
          <th>分類</th>
          <th>更新頻度</th>
          <th>30日投稿</th>
          <th>最新投稿日</th>
          <th>平均再生</th>
          <th>対象</th>
        </tr>
      </thead>
      <tbody>
        ${channels.map(tableRowTemplate).join("")}
      </tbody>
    </table>
  `;
  els.tableView.querySelectorAll("[data-detail]").forEach((button) => {
    button.addEventListener("click", () => openDetail(button.dataset.detail));
  });
}

function tableRowTemplate(channel) {
  return `
    <tr>
      <td><button class="table-name" type="button" data-detail="${escapeHtml(channel.id)}">${escapeHtml(channel.name)}</button><br>${escapeHtml(channel.handle || "")}</td>
      <td>${escapeHtml(channel.category)}<br>${escapeHtml(channel.subCategory)}</td>
      <td>${escapeHtml(channel.uploadFrequency)}</td>
      <td>${formatNumber(channel.mahjongRecent30d)}</td>
      <td>${compactDate(channel.latestVideoDate)}</td>
      <td>${formatNumber(channel.averageViews)}</td>
      <td>${escapeHtml(channel.targetLevel)}</td>
    </tr>
  `;
}

function openDetail(id) {
  const channel = db.channels.find((item) => item.id === id);
  if (!channel) return;
  els.detailContent.innerHTML = detailTemplate(channel);
  els.detailOverlay.classList.remove("hidden");
  els.detailPanel.classList.remove("hidden");
  els.detailOverlay.setAttribute("aria-hidden", "false");
}

function closeDetail() {
  els.detailOverlay.classList.add("hidden");
  els.detailPanel.classList.add("hidden");
  els.detailOverlay.setAttribute("aria-hidden", "true");
}

function detailTemplate(channel) {
  const image = channel.thumbnailUrl
    ? `<img src="${escapeHtml(channel.thumbnailUrl)}" alt="" loading="lazy" onerror="this.classList.add('hidden');this.nextElementSibling.classList.remove('hidden')"><div class="thumb-fallback hidden">${escapeHtml(initials(channel.name))}</div>`
    : `<div class="thumb-fallback">${escapeHtml(initials(channel.name))}</div>`;
  const tags = channel.tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("");
  const features = channel.features.length
    ? channel.features.map((feature) => `<span class="tag">${escapeHtml(feature)}</span>`).join("")
    : `<span class="tag">未分類</span>`;
  const videos = channel.recentVideos.length
    ? channel.recentVideos.map((video) => `<a href="${escapeHtml(video.url)}" target="_blank" rel="noopener">${escapeHtml(compactDate(video.publishedAt))} ${escapeHtml(video.title)}</a>`).join("")
    : "";
  return `
    <div class="detail-hero">
      <div class="thumb">${image}</div>
      <h2>${escapeHtml(channel.name)}</h2>
      <div class="detail-meta">
        <span>${escapeHtml(channel.handle || "")}</span>
        <span>${escapeHtml(channel.category)}</span>
        <span>${escapeHtml(channel.uploadFrequency)}</span>
      </div>
    </div>
    <div class="detail-section">
      <p class="description">${escapeHtml(channel.metaDescription || channel.shortDescription)}</p>
    </div>
    <div class="detail-section">
      <h3>指標</h3>
      <div class="kv-grid">
        <div class="kv"><span>30日麻雀関連投稿</span><strong>${formatNumber(channel.mahjongRecent30d)}</strong></div>
        <div class="kv"><span>90日麻雀関連投稿</span><strong>${formatNumber(channel.mahjongRecent90d)}</strong></div>
        <div class="kv"><span>最新投稿日</span><strong>${compactDate(channel.latestVideoDate)}</strong></div>
        <div class="kv"><span>平均再生</span><strong>${formatNumber(channel.averageViews)}</strong></div>
      </div>
    </div>
    <div class="detail-section">
      <h3>分類</h3>
      <div class="kv-grid">
        <div class="kv"><span>サブ分類</span><strong>${escapeHtml(channel.subCategory)}</strong></div>
        <div class="kv"><span>タイプ</span><strong>${escapeHtml(channel.type)}</strong></div>
        <div class="kv"><span>対象</span><strong>${escapeHtml(channel.targetLevel)}</strong></div>
        <div class="kv"><span>麻雀種別</span><strong>${escapeHtml(channel.mahjongType)}</strong></div>
      </div>
    </div>
    <div class="detail-section">
      <h3>タグ</h3>
      <div class="tag-row">${tags}</div>
    </div>
    <div class="detail-section">
      <h3>内容</h3>
      <div class="tag-row">${features}</div>
    </div>
    <div class="detail-section">
      <h3>直近動画</h3>
      <div class="video-list">${videos}</div>
    </div>
    <div class="detail-section">
      <a class="ghost-button" href="./${escapeHtml(channel.pagePath)}">個別ページ</a>
      <a class="primary-button" href="${escapeHtml(channel.url)}" target="_blank" rel="noopener">YouTubeを開く</a>
    </div>
  `;
}

setup();
