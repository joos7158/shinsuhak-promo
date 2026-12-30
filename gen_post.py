# -*- coding: utf-8 -*-
"""블로그 초안(.md) → 홈페이지 글 페이지 생성 + 목록/사이트맵 갱신 (2026-09-29, 원장 "홈페이지 글은 자동으로 올려도 돼").

사용:  venv python gen_post.py <초안.md> [--date YYYY-MM-DD] [--no-push]
  - 초안 형식: 첫 줄(또는 '제목:' 줄 / 첫 '#' 헤딩) = 제목, '태그' 로 시작하는 줄 이후 = 태그, 나머지 = 본문
  - 산출: docs/posts/<date>-<slug>.html, docs/posts/index.html(목록), docs/sitemap.xml 갱신, git add/commit/push
  - 레드라인은 초안 단계에서 지켜져 있어야 한다(실명·학교+학년+반·성적 사례·도구명). 여기서는 금칙어만 한 번 더 막는다.
"""
import re, sys, json, html, subprocess, datetime
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
POSTS = DOCS / "posts"
SITE = "https://shinsuhak.kr"
FORBIDDEN = ["최고의", "1등 학원", "100점으로", "→ 100점", "점 상승", "등급 상승 보장", "MathDNA", "클로드", "Claude", "GPT"]

def parse(md: str):
    """주간 초안 형식: `# 제목` / `# 본문` / `# 태그 (N개)` / 그 밖의 `# 그림`·`# 출처…` 절은 버린다.
    절 헤더가 없는 옛 형식(첫 줄=제목, '태그:' 줄 이후=태그)도 받는다."""
    lines = md.splitlines()
    sections, cur = {}, None
    # 10-04 절 헤더 = '# 낱말'(# 뒤 띄어쓰기) 또는 띄어쓰기 없는 '#제목/본문/태그/그림/출처'만.
    #   예전 r"^#\s*" 는 태그 줄 '#일산수학학원 #후곡…' 까지 새 절로 잡아 태그가 0개가 됐다.
    def header(s):
        if s.startswith("##"): return None
        m = re.match(r"^#\s+([^\s(（]+)", s) or re.match(r"^#((?:제목|본문|태그|그림|출처)[^\s(（#]*)(?=$|[\s(（])", s)
        return m.group(1) if m else None
    has_headers = any(header(ln.strip()) in ("제목", "본문") for ln in lines)
    if has_headers:
        for ln in lines:
            h = header(ln.strip())
            if h:
                cur = h; sections.setdefault(cur, []); continue
            if cur: sections[cur].append(ln)
        title = next((s.strip().lstrip("#").strip() for s in sections.get("제목", []) if s.strip() and s.strip() != "---"), None)
        body = "\n".join(l for l in sections.get("본문", []) if l.strip() != "---").strip()
        tag_src = " ".join(l for l in sections.get("태그", []) if not l.strip().startswith(">"))
        tags = [t for t in re.findall(r"#([^\s#,]+)", tag_src)]
        return title, body, tags
    title, body, tags, mode = None, [], [], "body"
    for ln in lines:
        s = ln.strip()
        if title is None:
            if not s: continue
            title = re.sub(r"^(제목\s*[:：]\s*|#+\s*)", "", s).strip(); continue
        if re.match(r"^(태그|#태그|해시태그)\s*[:：]?", s):
            mode = "tags"; s = re.sub(r"^(태그|#태그|해시태그)\s*[:：]?", "", s).strip()
        if mode == "tags":
            tags += [t.strip("#, ") for t in re.split(r"[,\s]+", s) if t.strip("#, ")]
        else:
            body.append(ln)
    return title, "\n".join(body).strip(), [t for t in tags if t]

def md_to_html(md: str) -> str:
    out, para, in_list, table = [], [], False, []
    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + "<br>".join(inline(x) for x in para) + "</p>"); para = []
    def flush_table():
        nonlocal table
        if table:
            rows = [r for r in table if not re.match(r"^\|?\s*:?-{2,}", r)]
            cells = [[inline(c.strip()) for c in r.strip().strip("|").split("|")] for r in rows]
            if cells:
                h = "".join(f"<th>{c}</th>" for c in cells[0])
                b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in cells[1:])
                out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>")
            table = []
    def inline(s):
        s = html.escape(s, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', s)
        return s
    for ln in md.splitlines():
        s = ln.rstrip()
        if s.startswith("|"):
            flush_para(); table.append(s); continue
        else:
            flush_table()
        m = re.match(r"^(#{1,4})\s+(.*)", s)
        if m:
            flush_para()
            if in_list: out.append("</ul>"); in_list = False
            lvl = min(len(m.group(1)) + 1, 4)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>"); continue
        if re.match(r"^\s*[-*•]\s+", s):
            flush_para()
            if not in_list: out.append("<ul>"); in_list = True
            out.append("<li>" + inline(re.sub(r"^\s*[-*•]\s+", "", s)) + "</li>"); continue
        if in_list and s.strip() == "":
            out.append("</ul>"); in_list = False; continue
        if s.strip() == "":
            flush_para(); continue
        para.append(s.strip())
    flush_para(); flush_table()
    if in_list: out.append("</ul>")
    return "\n".join(out)

def slugify(title: str) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", title).strip("-")
    return s[:40] or "post"

def screen_title(title: str) -> str:
    """화면의 큰 제목(h1) — 제목 끝의 검색용 꼬리말(' | 후곡 신수학' 등)을 뗀다(12-07 원장 "떼 줘").
    <title>·공유 정보(og)·검색용 정보(JSON-LD)에는 꼬리말이 붙은 제목을 그대로 둔다."""
    return title.split(" | ")[0].strip() or title

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | 신수학학원 후곡캠퍼스</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:type" content="article"><meta property="og:url" content="{url}">
<script type="application/ld+json">{ld}</script>
<meta name="theme-color" content="#fffefa">
{header}
<div class="wrap j-wrap"><div class="j-reader">
  <a class="j-back" href="/posts/"><span aria-hidden="true">←</span> 글 목록</a>
  <article class="j-article">
    <div class="j-byline"><a href="/posts/?topic={topic_url}">{topic}</a>
    <time datetime="{date}">{day}</time></div>
    <h1>{h1}</h1>
    <div class="j-body">{body}</div>
  </article>
  <aside class="j-visit" aria-label="입학 상담">
    <a href="/#visit">처음 오시는 날 · 상담 안내 <span aria-hidden="true">→</span></a>
    <a href="https://booking.naver.com/booking/12/bizes/1596630">입학 상담 예약 <span aria-hidden="true">↗</span></a>
  </aside>
  <section class="j-related"><h2>함께 읽을 글</h2><ul>{related}</ul>
    <a class="j-back" href="/posts/"><span aria-hidden="true">←</span> 글 목록</a>
  </section>
</div></div>{footer}"""

def choose_topic(title, tags):
    for text in [title, " ".join(tags)]:
        for pattern, category in [
            (r"수행\s*평가|탐구\s*보고서", "수행평가"),
            (r"시험\s*일정|학사\s*일정|중간고사\s*일정|기말고사\s*일정|시험\s*기간", "시험 일정"),
            (r"진학|입시|과목\s*선택|선택\s*과목|대입|수시|정시", "진학·과목"),
            (r"기출|출제|내신\s*분석|중간고사|기말고사|시험\s*분석", "내신 분석"),
        ]:
            if re.search(pattern, text):
                return category
    return "수업 기록"

def extract(pattern, source):
    match = re.search(pattern, source, flags=re.S)
    if not match:
        raise ValueError(f"홈페이지 틀에서 필요한 부분을 찾지 못했습니다. {pattern}")
    return match[1]

def read_posts():
    # 기존 글은 파일명·제목·분류·본문을 읽기만 한다.
    entries = {}
    for path in sorted(POSTS.glob("20*.html"), reverse=True):
        src = path.read_text(encoding="utf-8")
        entries[path.name] = (
            extract(r"<h1>(.*?)</h1>", src),
            extract(r'<div class="j-byline"><a [^>]+>(.*?)</a>', src),
            extract(r'<div class="j-body">(.*?)</div>\s*</article>', src),
        )
    return entries

def build_index(entries=None):
    # 목록과 홈의 해당 부분만 교체한다. 공유 정보, 인증, 학교별 자료와 로고는 그대로 둔다.
    if entries is None:
        entries = read_posts()
    index = POSTS / "index.html"
    home = DOCS / "index.html"
    listing = index.read_text(encoding="utf-8")
    front = home.read_text(encoding="utf-8")
    rows = extract(r'<ul class="j-list">(.*?)</ul>', listing)
    count = extract(r'<span role="status"[^>]*>(전체 \d+편)</span>', listing)
    news = extract(r'<section [^>]*id="journal"[^>]*>.*?<ul class="news">(.*?)</ul>', front)
    arrow = extract(r'(<svg\b.*?</svg>)', news)
    items, recent = [], []
    for name in sorted(entries, reverse=True):
        title, topic, body = entries[name]
        date = name[:10]
        searchable = html.unescape(re.sub(r"<[^>]*>", " ", body))
        query = html.escape(" ".join(re.sub(r"https?://\S+", "", searchable).split()))
        items.append(f'''<li data-topic="{topic}" data-text="{query}">
        <a href="/posts/{name}">
          <span class="j-type">{topic}</span>
          <span class="j-title">{title}</span>
          <time datetime="{date}">{date.replace('-', '. ')}</time>
          <span class="j-arrow" aria-hidden="true">→</span>
        </a></li>''')
        if len(recent) < 3:
            recent.append(f'<li><a href="/posts/{name}"><time datetime="{date}">{date[2:].replace("-", ".")}</time><span>{title}</span>{arrow}</a></li>')
    listing = listing.replace(f'>{count}</span>', f'>전체 {len(items)}편</span>', 1).replace(rows, "\n".join(items), 1)
    index.write_text(listing, encoding="utf-8")
    start = front.index(news, front.index('id="journal"'))
    home.write_text(front[:start] + "".join(recent) + front[start + len(news):], encoding="utf-8")
    return len(items)

def build_sitemap():
    today = datetime.date.today().isoformat()
    urls = [f"<url><loc>{SITE}/</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq></url>",
            f"<url><loc>{SITE}/posts/</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq></url>"]
    for p in sorted(POSTS.glob("*.html")):
        if p.name != "index.html":
            urls.append(f"<url><loc>{SITE}/posts/{urllib.parse.quote(p.name)}</loc><lastmod>{p.name[:10]}</lastmod></url>")  # 09-29 한글 주소 퍼센트 인코딩(사이트맵 규격)
    DOCS.joinpath("sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n", encoding="utf-8")

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    date = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--date"), datetime.date.today().isoformat())
    push = "--no-push" not in sys.argv
    src = Path(args[0]); md = src.read_text(encoding="utf-8-sig")
    title, body_md, tags = parse(md)
    if not title or len(body_md) < 200:
        raise SystemExit("제목 또는 본문(200자 미만) 부족 — 생성 중단")
    bad = [w for w in FORBIDDEN if w in title + body_md]
    if bad:
        raise SystemExit(f"금칙어 발견 {bad} — 초안을 고친 뒤 다시")
    POSTS.mkdir(parents=True, exist_ok=True)
    fname = f"{date}-{slugify(title)}.html"; url = f"{SITE}/posts/{fname}"
    desc = re.sub(r"\s+", " ", re.sub(r"[#*|>\-]", " ", body_md))[:150].strip()
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "datePublished": date, "inLanguage": "ko",
                     "author": {"@type": "Organization", "name": "신수학학원 후곡캠퍼스"}, "publisher": {"@type": "Organization", "name": "신수학학원 후곡캠퍼스"},
                     "mainEntityOfPage": url, "about": tags[:10]}, ensure_ascii=False)
    posts = read_posts()
    topic = posts[fname][1] if fname in posts else choose_topic(title, tags)
    h1 = html.escape(screen_title(title))
    body = md_to_html(body_md).replace("<h3>", "<h2>").replace("</h3>", "</h2>")
    body = re.sub(r"<p>■\s*(.*?)</p>", r"<h2>\1</h2>", body)
    body = body.replace("<p>▶", '<p class="j-points">▶').replace("<p>※", '<p class="j-source">※')
    # 같은 주제의 최근 글부터 두 편을 연결한다. 수정 발행 때 자신은 제외한다.
    candidates = sorted((n for n in posts if n != fname), key=lambda n: posts[n][1] != topic)
    related = "".join(f'<li><a href="/posts/{n}">{posts[n][0]}<span aria-hidden="true">→</span></a></li>' for n in candidates[:2])
    listing = (POSTS / "index.html").read_text(encoding="utf-8")
    header = extract(r'(<link rel="icon".*?<main id="main">)', listing)
    footer = extract(r'(</main>.*?</html>)', listing)
    page = PAGE.format(title=html.escape(title), h1=h1, desc=html.escape(desc), url=url, ld=ld.replace("<", r"\u003c"),
                       date=date, day=date.replace("-", ". "), body=body, header=header, footer=footer,
                       topic=topic, topic_url=urllib.parse.quote(topic), related=related)
    posts[fname] = (h1, topic, body)
    n = build_index(posts)
    POSTS.joinpath(fname).write_text(page, encoding="utf-8")
    build_sitemap()
    print(f"생성 {fname} · 목록 {n}편 · sitemap 갱신")
    if push:
        subprocess.run(["git", "add", "docs"], cwd=ROOT, check=True)
        subprocess.run(["git", "commit", "-q", "-m", f"post: {title} ({date})\n\nCo-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"], cwd=ROOT, check=True)
        subprocess.run(["git", "push", "-q", "origin", "HEAD"], cwd=ROOT, check=True)
        print("push 완료 →", url)

if __name__ == "__main__":
    main()
