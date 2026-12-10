"""HTML에서 유저가 보는 것만 꺼낸다: 보이는 글(순서대로), 링크(주소와 글), 그림, 폼 입력칸.

태그 이름 · 클래스 · 들여쓰기 같은 HTML 세부는 비교하지 않는다. 표준 라이브러리 html.parser만 쓴다
(판을 올려도 이 파일은 그대로 돈다). 브라우저처럼 <a> 안에 <a>가 열리면 앞의 <a>를 닫는다.
"""
import os
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

VOID = {
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
    'param', 'source', 'track', 'wbr',
}
# 줄이 바뀌는 요소. 이 경계에서 글을 끊어 「덩어리」로 만든다.
BLOCK = {
    'address', 'article', 'aside', 'blockquote', 'body', 'dd', 'div', 'dl', 'dt',
    'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4',
    'h5', 'h6', 'header', 'hr', 'li', 'main', 'nav', 'ol', 'option', 'p', 'section',
    'select', 'table', 'td', 'textarea', 'th', 'title', 'tr', 'ul', 'button',
}
# 화면에 글로 나오지 않는 요소
HIDDEN = {'script', 'style', 'template', 'noscript', 'head', 'iframe'}

# 이 사이트를 가리키는 주소의 호스트 (테스트 클라이언트, 원본 Site 설정)
LOCAL_HOSTS = {'testserver', '127.0.0.1:8000', 'localhost', 'localhost:8000'}


class Node:
    __slots__ = ('tag', 'attrs', 'children', 'parent')

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = []
        self.parent = parent

    def get(self, name, default=''):
        value = self.attrs.get(name)
        return default if value is None else value

    def classes(self):
        return self.get('class').split()

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent

    def __repr__(self):
        return '<%s %r>' % (self.tag, self.attrs)


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('#document')
        self.stack = [self.root]

    def _close(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return True
        return False

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self._close('a')  # 브라우저처럼 <a> 안의 <a>는 앞의 <a>를 닫는다
        if tag in BLOCK and self.stack[-1].tag == 'p':
            self._close('p')
        node = Node(tag, {k: (v if v is not None else '') for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k: (v if v is not None else '') for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        if tag not in VOID:
            self._close(tag)

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse(html):
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


def norm(text):
    return re.sub(r'\s+', ' ', text).strip()


def iter_nodes(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from iter_nodes(child)


def find_all(node, pred):
    return [n for n in iter_nodes(node) if pred(n)]


def first(node, pred):
    for n in iter_nodes(node):
        if pred(n):
            return n
    return None


def tag_is(*tags):
    return lambda n: n.tag in tags


def text(node):
    """한 요소의 보이는 글 (한 줄로)."""
    parts = []

    def walk(n):
        if isinstance(n, str):
            parts.append(n)
            return
        if n.tag in HIDDEN:
            return
        if n.tag == 'br':
            parts.append(' ')
        for c in n.children:
            walk(c)

    walk(node)
    return norm(''.join(parts))


def blocks(node):
    """보이는 글을 화면 순서대로, 줄이 바뀌는 곳에서 끊은 덩어리 목록."""
    out, cur = [], []

    def flush():
        s = norm(''.join(cur))
        cur.clear()
        if s:
            out.append(s)

    def walk(n):
        if isinstance(n, str):
            cur.append(n)
            return
        if n.tag in HIDDEN:
            return
        if n.tag == 'br':
            flush()
            return
        if n.tag in BLOCK:
            flush()
        for c in n.children:
            walk(c)
        if n.tag in BLOCK:
            flush()

    if node is not None:
        walk(node)
    flush()
    return out


def local_url(href):
    """이 사이트를 가리키는 절대 주소는 경로만 남긴다."""
    href = (href or '').strip()
    parts = urlsplit(href)
    if parts.scheme in ('http', 'https') and parts.netloc in LOCAL_HOSTS:
        return parts.path + ('?' + parts.query if parts.query else '') + (
            '#' + parts.fragment if parts.fragment else '')
    return href


def links(node):
    """[(주소, 링크 글)] — 화면 순서대로."""
    if node is None:
        return []
    return [(local_url(a.get('href')), text(a))
            for a in find_all(node, lambda n: n.tag == 'a' and 'href' in n.attrs)]


# 저장소가 같은 이름을 피하려고 붙이는 임의 꼬리(_XXXXXXX)는 Django 4.0에서는 확장자 앞에,
# Django 5.1+에서는 첫 점 앞(원본 그림 이름 바로 뒤)에 붙는다. 둘 다 버린다.
# 첫 점 앞의 꼬리는 진짜 이름(roberta_johnson)과 모양이 같아서, 예제 데이터의 원본 그림 이름과 대조해 가른다.
_ORIGINAL_IMAGES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    'bakerydemo', 'base', 'fixtures', 'media', 'original_images')
try:
    _KNOWN_STEMS = {os.path.splitext(f)[0].lower() for f in os.listdir(_ORIGINAL_IMAGES_DIR)}
except OSError:  # pragma: no cover
    _KNOWN_STEMS = set()


def _is_known_stem(stem):
    stem = stem.lower()
    return any(known.startswith(stem) for known in _KNOWN_STEMS)  # 렌디션 이름은 잘릴 수 있다


def _without_storage_suffix(stem):
    m = re.match(r'^(?P<base>.+)_[A-Za-z0-9]{7}$', stem)
    if m and not _is_known_stem(stem) and _is_known_stem(m.group('base')):
        return m.group('base')
    return stem


_RENDITION = re.compile(
    r'^(?P<stem>.+?)\.(?:[0-9a-f]{8}\.)?'
    r'(?P<spec>(?:fill|width|height|max|min|scale|original)-?[^._]*(?:\.(?:format|jpegquality|webpquality|bgcolor)-[^._]*)*)'
    r'(?:_[A-Za-z0-9]{7})?\.(?P<ext>[A-Za-z0-9]+)$')


def image_key(url):
    """그림 주소를 「원본 그림 이름 앞부분 | 렌디션 규격」으로 줄인다.

    렌디션 파일 이름의 해시 · 저장소가 붙이는 임의 꼬리 · 호스트처럼 판과 실행마다 바뀌는 부분은 버린다.
    """
    path = urlsplit(local_url(url)).path
    name = path.rsplit('/', 1)[-1]
    if '/media/images/' in path:
        m = _RENDITION.match(name)
        if m:
            # 형식 · 화질 꼬리(.format-webp 등)는 버리고 자르기 · 크기 규격만 남긴다
            stem = _without_storage_suffix(m.group('stem'))
            return '%s|%s' % (stem[:12].lower(), m.group('spec').split('.')[0])
        return 'rendition?|' + name
    if '/media/original_images/' in path:
        return 'original|' + name.lower()
    return local_url(url)


def images(node):
    """[(그림 키, 대체 글)] — <img>와 style의 background-image 둘 다."""
    out = []
    if node is None:
        return out
    for n in iter_nodes(node):
        if n.tag == 'img':
            out.append((image_key(n.get('src')), n.get('alt')))
        style = n.get('style')
        for url in re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style):
            out.append((image_key(url), ''))
    return out


def raw_image_urls(node):
    out = []
    for n in iter_nodes(node):
        if n.tag == 'img':
            out.append(n.get('src'))
        for url in re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", n.get('style')):
            out.append(url)
    return out


def headings(node):
    return [(n.tag, text(n)) for n in find_all(node, tag_is('h1', 'h2', 'h3', 'h4', 'h5', 'h6'))]


def form_controls(node):
    """폼 입력칸: (종류, 이름, 보이는 값). CSRF 토큰 값처럼 매번 바뀌는 값은 '<값>'으로 바꾼다."""
    out = []
    for n in find_all(node, tag_is('input', 'select', 'textarea')):
        kind = n.get('type', 'text') if n.tag == 'input' else n.tag
        name = n.get('name')
        if n.tag == 'select':
            value = [text(o) for o in find_all(n, tag_is('option'))]
        elif kind == 'hidden' and 'csrf' in name:
            value = '<값>' if n.get('value') else ''
        elif n.tag == 'textarea':
            value = text(n)
        else:
            value = n.get('value')
        out.append((kind, name, value, 'required' in n.attrs))
    return out


# ---- 화면의 영역 (랜드마크로 찾는다) -------------------------------------------------

def page_title(doc):
    node = first(doc, tag_is('title'))
    return norm(''.join(c for c in node.children if isinstance(c, str))) if node else None


def main(doc):
    return first(doc, lambda n: n.tag == 'main' or n.get('role') == 'main')


def _outside_main(n):
    return not any(a.tag == 'main' for a in n.ancestors())


def site_menu(doc):
    """주 메뉴: 'Primary' 라벨이 붙은 nav, 없으면 main 밖의 첫 nav(브레드크럼 제외)."""
    navs = find_all(doc, lambda n: (n.tag == 'nav' or n.get('role') == 'navigation') and _outside_main(n))
    for n in navs:
        if 'primary' in n.get('aria-label').lower():
            return n
    for n in navs:
        if 'breadcrumb' not in n.get('aria-label').lower():
            return n
    return None


def breadcrumb(doc):
    return first(doc, lambda n: 'breadcrumb' in n.get('aria-label').lower())


def site_footer(doc):
    footers = find_all(doc, lambda n: (n.tag == 'footer' or n.get('role') == 'contentinfo') and _outside_main(n))
    # 바깥쪽 footer 하나 (안쪽 contentinfo는 그 안에 있다)
    outer = [f for f in footers if not any(a in footers for a in f.ancestors())]
    return outer[-1] if outer else None


def menu_items(doc):
    """주 메뉴의 항목: [{글, 주소, 현재 메뉴인지, 펼쳐지는 하위 항목}] — 순서대로."""
    nav = site_menu(doc)
    if nav is None:
        return None
    items = []
    tops = [li for li in find_all(nav, tag_is('li'))
            if not any(a.tag == 'li' for a in _between(li, nav))]
    for li in tops:
        own = [a for a in find_all(li, lambda n: n.tag == 'a' and 'href' in n.attrs)
               if not any(x.tag in ('li', 'ul', 'ol') for x in _between(a, li))]
        main_link = own[0] if own else None
        children = [links(sub) for sub in find_all(li, tag_is('ul', 'ol'))]
        items.append({
            'text': text(main_link) if main_link is not None else text(li),
            'href': local_url(main_link.get('href')) if main_link is not None else None,
            'active': 'active' in li.classes(),
            'children': [l for group in children for l in group],
        })
    return items


def _between(node, top):
    """node와 top 사이의 조상들 (top 제외)."""
    out = []
    for a in node.ancestors():
        if a is top:
            break
        out.append(a)
    return out


def elements_with_text(doc, needle):
    return [n for n in iter_nodes(doc) if needle in text(n)]


def outline(node):
    """화면 순서대로 늘어놓은 것: ('h2', 제목) · ('text', 글) · ('link', 주소, 글) · ('img', 그림 키, 대체 글) · ('iframe', 주소).

    링크 안의 글은 링크 항목에만 들어간다. 태그 구조가 바뀌어도 이 순서와 내용이 같으면 유저가 보는 것이 같다.
    """
    out, cur = [], []

    def flush():
        s = norm(''.join(cur))
        cur.clear()
        if s:
            out.append(('text', s))

    def walk(n, in_link):
        if isinstance(n, str):
            if not in_link:
                cur.append(n)
            return
        if n.tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6') and not in_link:
            flush()
            out.append((n.tag, text(n)))
            for inner in find_all(n, lambda x: x.tag == 'img' or (x.tag == 'a' and 'href' in x.attrs)):
                if inner.tag == 'img':
                    out.append(('img', image_key(inner.get('src')), inner.get('alt')))
                else:
                    out.append(('link', local_url(inner.get('href')), text(inner)))
            return
        if n.tag == 'iframe':
            flush()
            out.append(('iframe', n.get('src')))
            return
        if n.tag in HIDDEN:
            return
        style = n.get('style')
        for url in re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style):
            flush()
            out.append(('img', image_key(url), ''))
        if n.tag == 'img':
            flush()
            out.append(('img', image_key(n.get('src')), n.get('alt')))
            return
        if n.tag == 'br' and not in_link:
            flush()
            return
        if n.tag == 'a' and 'href' in n.attrs and not in_link:
            flush()
            out.append(('link', local_url(n.get('href')), text(n)))
            for c in n.children:
                walk(c, True)
            return
        if n.tag in BLOCK and not in_link:
            flush()
        for c in n.children:
            walk(c, in_link)
        if n.tag in BLOCK and not in_link:
            flush()

    if node is not None:
        walk(node, False)
    flush()
    return [list(item) for item in out]


def segment(items, start, stop=None):
    """outline에서 start 항목부터 stop 항목 앞까지. start · stop은 항목을 받아 참/거짓을 내는 함수."""
    out, on = [], False
    for item in items:
        if not on and start(item):
            on = True
        elif on and stop is not None and stop(item):
            break
        if on:
            out.append(item)
    return out


def is_heading(*levels):
    return lambda item: item[0] in levels


def iframes(node):
    return [n.get('src') for n in find_all(node, tag_is('iframe'))]


def script_sources(doc):
    return [n.get('src') for n in find_all(doc, lambda n: n.tag == 'script' and n.get('src'))]


def inline_scripts(doc):
    return [''.join(c for c in n.children if isinstance(c, str))
            for n in find_all(doc, lambda n: n.tag == 'script' and not n.get('src'))]


def stylesheets(doc):
    return [n.get('href') for n in find_all(doc, lambda n: n.tag == 'link' and 'stylesheet' in n.get('rel'))]
