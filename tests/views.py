"""응답에서 유저가 보는 것을 꺼내는 「보기」 함수들. 테스트는 이 결과를 원본 것과 비교한다."""
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from django.test import override_settings

from . import visible as v
from .base import Output


def main_outline(out):
    """본문(<main>)의 제목 · 글 · 링크 · 그림을 화면 순서대로."""
    return v.outline(v.main(out.doc))


def main_text(out):
    return v.blocks(v.main(out.doc))


def main_links(out):
    return v.links(v.main(out.doc))


def page_view(out):
    return {'title': v.page_title(out.doc), 'main': main_outline(out)}


def text_after(blocks, label):
    """'Origin' 같은 이름표 바로 다음 덩어리."""
    for i, block in enumerate(blocks):
        if block == label and i + 1 < len(blocks):
            return blocks[i + 1]
    return None


def links_under(out, prefix):
    """본문 링크 중 주소가 prefix로 시작하고 글이 있는 것 (목록 화면의 항목들)."""
    return [link for link in main_links(out) if link[0].startswith(prefix) and link[1]]


def menu_view(out):
    return v.menu_items(out.doc)


def breadcrumb_view(out):
    node = v.breadcrumb(out.doc)
    return {'text': v.blocks(node), 'links': v.links(node)}


def footer_view(out):
    node = v.site_footer(out.doc)
    return {'text': v.blocks(node), 'links': v.links(node)}


def alerts(out):
    return [v.text(n) for n in v.find_all(out.doc, lambda n: n.get('role') in ('alert', 'status'))]


def pagination_view(out):
    nav = v.first(out.doc, lambda n: 'pagination' in (n.get('aria-label') + ' ' + n.get('role')).lower())
    return {'text': v.blocks(nav), 'links': v.links(nav)} if nav is not None else None


def location_status(out):
    """매장 상세에서 이름(h1) 바로 다음 문장 — 영업 상태 문구."""
    return text_after(main_text(out), v.headings(v.main(out.doc))[0][1])


def opening_hours(out):
    blocks = main_text(out)
    if 'Opening hours' not in blocks:
        return None
    start = blocks.index('Opening hours')
    stop = blocks.index('Address') if 'Address' in blocks else len(blocks)
    return blocks[start:stop]


def address_lines(out):
    node = v.first(v.main(out.doc), v.tag_is('address'))
    return v.blocks(node) if node is not None else None


def search_results(out):
    return {'text': main_text(out), 'links': main_links(out)}


def search_results_unordered(out):
    """결과 순서를 보지 않는 검색 결과. 테스트용 ES 갈래(실제 검색은 DB)는 점수 순서가 백엔드마다 달라 무엇이 나오는지만 본다."""
    view = search_results(out)
    return {'text': sorted(view['text']), 'links': sorted(view['links'])}


# 원본(Wagtail 2.16 SQLite 검색)의 버그: 그림 39 'Rye Bread'의 색인 줄이 id가 같은 Bagel 페이지(39)에 붙어
# 'bread'로 검색하면 Bagel이 나왔다. Wagtail 8.1(modelsearch)에서 고쳐져 나오지 않는다.
# 이 결과만 원본 출력에서 빼고 비교한다 (기대값 파일은 그대로다).
INDEX_LEAK_QUERIES = ('bread',)
INDEX_LEAK_LINK = ('/breads/bagel/', 'Bagel')
INDEX_LEAK_TEXT = 'Bread Bagel'
INDEX_LEAK_PAGE_ID = 39


def without_index_leak(view, query):
    if query.lower() not in INDEX_LEAK_QUERIES:
        return view
    return {'text': [t for t in view['text'] if t != INDEX_LEAK_TEXT],
            'links': [l for l in view['links'] if tuple(l) != INDEX_LEAK_LINK]}


def api_without_index_leak(data):
    items = [i for i in data['items'] if i['id'] != INDEX_LEAK_PAGE_ID]
    removed = len(data['items']) - len(items)
    return dict(data, items=items, meta=dict(data['meta'], total_count=data['meta']['total_count'] - removed))


def api_items_unordered(data):
    """API 목록의 항목을 id 순으로 늘어놓는다 (검색 점수 순서를 보지 않을 때)."""
    return dict(data, items=sorted(data['items'], key=lambda item: item['id']))


def without_content_type(rows):
    """정적 파일의 Content-Type은 Python 판의 mimetypes에 따라 바뀐다(.js: application/javascript → text/javascript).
    화면 뒤 부품이라 비교에서 빼고, 주소 · 상태 · 내용(sha256)만 본다."""
    return [{k: v for k, v in row.items() if k != 'type'} for row in rows]


def hamburger(doc):
    """좁은 화면의 ☰ 단추: 단추 글 · 이름표, 그리고 단추가 여는 영역에 든 메뉴 링크."""
    button = None
    for b in v.find_all(doc, v.tag_is('button')):
        if 'toggle navigation' in v.text(b).lower() or 'menu' in b.get('aria-label').lower():
            button = b
            break
    if button is None:
        return None
    target = button.get('data-target') or button.get('data-bs-target')
    if not target and button.get('aria-controls'):
        target = '#' + button.get('aria-controls')
    opened = v.first(doc, lambda n: n.get('id') and '#' + n.get('id') == target)
    return {
        'button_text': v.text(button),
        'button_label': button.get('aria-label'),
        'expanded_at_start': button.get('aria-expanded'),
        'opens_links': v.links(opened) if opened is not None else None,
    }


def asset_urls(doc):
    """화면이 불러오는 정적 파일(스크립트 · 스타일)."""
    urls = [u for u in v.script_sources(doc) + v.stylesheets(doc) if u.startswith('/')]
    return urls


def menu_asset_urls(doc):
    """☰ 메뉴를 열고 닫는 데 쓰이는 파일(Bootstrap collapse와 그것이 기대는 jQuery)."""
    return [u for u in asset_urls(doc) if 'bootstrap' in u or 'jquery' in u]


def fetch_assets(client, urls):
    """개발 서버 URL 구성으로 파일을 받아 (주소, 상태, 종류, sha256, 크기)."""
    out = []
    with override_settings(ROOT_URLCONF='tests.dev_urls', DEBUG=True):
        for url in urls:
            response = client.get(url)
            got = Output.from_response(response)
            out.append({'url': url, 'status': got.status,
                        'type': got.headers.get('Content-Type', '').split(';')[0],
                        'sha256': got.sha256})
    return out


def asset_bytes(client, url):
    with override_settings(ROOT_URLCONF='tests.dev_urls', DEBUG=True):
        response = client.get(url)
        body = b''.join(response.streaming_content) if response.streaming else response.content
        response.close()
    return body


SKIP_PREFIXES = ('/admin', '/django-admin', '/search', '/api/', '/documents/', '/media/', '/static/',
                 '/__debug__', '/sitemap.xml')


def _internal(base, href):
    if not href or href.startswith(('#', 'mailto:', 'javascript:', 'tel:')):
        return None
    parts = urlsplit(urljoin(base, href))
    if parts.scheme or parts.netloc:
        return None
    path = parts.path + ('?' + parts.query if parts.query else '')
    if path.startswith(SKIP_PREFIXES):
        return None
    return path


def crawl(client, start='/', limit=300):
    """첫 화면에서 링크만 따라가며 닿는 모든 화면: {주소: 상태 · 제목 · h1 · 메뉴}."""
    seen, queue = {}, [start]
    while queue and len(seen) < limit:
        path = queue.pop(0)
        if path in seen:
            continue
        out = Output.from_response(client.get(path))
        entry = {'status': out.status}
        nexts = []
        if out.status in (301, 302):
            entry['location'] = out.location
            nexts.append(out.location)
        elif out.status == 200 and out.text:
            doc = out.doc
            entry['title'] = v.page_title(doc)
            entry['h1'] = [t for tag, t in v.headings(v.main(doc)) if tag == 'h1'] if v.main(doc) else []
            entry['menu'] = [[i['text'], i['href']] for i in (v.menu_items(doc) or [])]
            nexts.extend(href for href, _ in v.links(doc))
        for href in nexts:
            nxt = _internal(path, href)
            if nxt and nxt not in seen and nxt not in queue:
                queue.append(nxt)
        seen[path] = entry
    return dict(sorted(seen.items()))


def sitemap_entries(out):
    xml = out.text or ''
    entries = []
    for block in re.findall(r'<url>(.*?)</url>', xml, re.S):
        loc = re.search(r'<loc>(.*?)</loc>', block, re.S)
        lastmod = re.search(r'<lastmod>(.*?)</lastmod>', block, re.S)
        entries.append([v.local_url(loc.group(1).strip()) if loc else None,
                        lastmod.group(1).strip() if lastmod else None])
    return entries


def json_shape(value):
    """JSON의 모양: 항목 이름과 값의 종류만."""
    if isinstance(value, dict):
        return {k: json_shape(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        shapes = []
        for item in value:
            s = json_shape(item)
            if s not in shapes:
                shapes.append(s)
        return shapes
    return type(value).__name__


def map_view(out):
    """지도: Maps 스크립트 주소, 지도 중심 · 마커의 위도/경도와 제목."""
    scripts = '\n'.join(v.inline_scripts(out.doc))
    return {
        'maps_scripts': [s for s in v.script_sources(out.doc) if 'maps.googleapis.com' in s],
        'lat': re.findall(r'lat:\s*([-\d.]+)', scripts),
        'lng': re.findall(r'lng:\s*([-\d.]+)', scripts),
        'marker_title': re.findall(r"title:\s*'([^']*)'", scripts),
    }


def oembed_calls(urls):
    out = []
    for url in urls:
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        out.append({'endpoint': '%s://%s%s' % (parts.scheme, parts.netloc, parts.path),
                    'url': query.get('url'), 'format': query.get('format')})
    return out
