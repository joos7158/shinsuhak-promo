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
# 12-07 글 쪽 꾸밈 = docs/posts/post.css 한 장(홈 화면과 같은 색·글꼴). 글마다 꾸밈을 박아 넣지 않고 이 묶음만 넣는다.
#   글 쪽(PAGE)과 글 목록 쪽(build_index)이 함께 쓴다. 중괄호를 넣지 말 것(PAGE 는 str.format 틀).
HEAD_LINKS = (
    '<meta name="theme-color" content="#fbf6ec">\n'
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link href="https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=Gaegu:wght@400;700&display=swap" rel="stylesheet">\n'
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">\n'
    '<link rel="stylesheet" href="post.css">\n'
)
FOOTER = "신수학학원 후곡캠퍼스 · 경기도 고양시 일산서구 일산로 574, 301호 · 010-5392-3917"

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
    글 목록(build_index)이 <title> 에서 제목을 꺼내는 규칙(첫 ' | ' 앞)과 같다.
    <title>·공유 정보(og)·검색용 정보(JSON-LD)에는 꼬리말이 붙은 제목을 그대로 둔다."""
    return title.split(" | ")[0].strip() or title

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | 신수학학원 후곡캠퍼스</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:type" content="article"><meta property="og:url" content="{url}">
<script type="application/ld+json">{ld}</script>
""" + HEAD_LINKS + """</head><body>
<header><a href="../">신수학학원 후곡캠퍼스</a> · <a href="./">학교별 시험 정보</a></header>
<main>
<h1>{h1}</h1>
<div class="meta">{date} · 신수학학원 후곡캠퍼스 (일산 후곡 학원가)</div>
{body}
<div class="tags">{tags}</div>
<div class="cta"><strong>우리 아이 지금 어디서 막혀 있을까요?</strong><br>일산 후곡 학원가 신수학학원 — 20년 경력 원장이 남은 풀이를 보고 멈춘 자리를 찾습니다. 한 반 5~6명.<br>
<a href="https://booking.naver.com/booking/12/bizes/1596630">입학 상담 예약 (40분, 무료)</a><a class="s" href="https://m.place.naver.com/place/1096140891/home">네이버 지도</a><a class="s" href="../">학원 소개</a></div>
</main>
<footer>""" + FOOTER + """</footer>
</body></html>"""

def build_index():
    items = []; recent = []
    for p in sorted(POSTS.glob("*.html"), reverse=True):
        if p.name == "index.html": continue
        t = re.search(r"<title>(.*?) \| ", p.read_text(encoding="utf-8"))
        d = p.name[:10]
        title = html.escape(html.unescape(t.group(1))) if t else p.stem  # 09-30 이중 이스케이프(&amp;quot;) 수리
        items.append(f'<li><a href="{p.name}"><span class="d">{d}</span><span class="t">{title}</span></a></li>')
        recent.append((p.name, d, title))
    POSTS.joinpath("index.html").write_text(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>학교별 시험 정보 | 신수학학원 후곡캠퍼스</title><meta name="description" content="일산 지역 고등학교·중학교 시험 일정, 출제 경향, 내신 대비 글 모음. 신수학학원 후곡캠퍼스."><link rel="canonical" href="{SITE}/posts/">
{HEAD_LINKS}</head>
<body class="list"><header><a href="../">신수학학원 후곡캠퍼스</a></header><main><h1>학교별 시험 정보</h1><p>일산 지역 학교의 시험 일정·출제 경향·내신 대비 글입니다. 매주 한 편씩 올립니다.</p><ul class="posts">{''.join(items)}</ul></main>
<footer>{FOOTER}</footer></body></html>""", encoding="utf-8")
    # 09-30 홈 화면 <!--POSTS--> 칸에 최근 3편 반영 (표식 밖은 건드리지 않음 — 네이버 소유확인 태그 보존)
    home = DOCS / "index.html"; src = home.read_text(encoding="utf-8")
    if src.count("<!--POSTS-->") == 1 and src.count("<!--/POSTS-->") == 1:
        lis = "".join(f'\n    <li><a href="posts/{n}"><span class="d">{d}</span><span class="t">{t}</span></a></li>' for n, d, t in recent[:3])
        a = src.index("<!--POSTS-->") + len("<!--POSTS-->"); b = src.index("<!--/POSTS-->")
        home.write_text(src[:a] + f'\n  <ul class="posts">{lis}\n  </ul>\n  ' + src[b:], encoding="utf-8")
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
    page = PAGE.format(title=html.escape(title), h1=html.escape(screen_title(title)), desc=html.escape(desc), url=url, ld=ld, date=date, body=md_to_html(body_md),
                       tags=" ".join("#" + t for t in tags[:30]))
    POSTS.joinpath(fname).write_text(page, encoding="utf-8")
    n = build_index(); build_sitemap()
    print(f"생성 {fname} · 목록 {n}편 · sitemap 갱신")
    if push:
        subprocess.run(["git", "add", "docs"], cwd=ROOT, check=True)
        subprocess.run(["git", "commit", "-q", "-m", f"post: {title} ({date})\n\nCo-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>"], cwd=ROOT, check=True)
        subprocess.run(["git", "push", "-q", "origin", "HEAD"], cwd=ROOT, check=True)
        print("push 완료 →", url)

if __name__ == "__main__":
    main()
