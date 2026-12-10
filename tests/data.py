"""keep.md 줄 끝에 적은 값을 드러내려고 예제 데이터 위에 더하는 데이터.

예제 데이터(load_initial_data)는 원본 서버와 같다. 여기 것은 각 테스트 안에서만 더하고 끝나면 지운다.
기대값을 기록할 때(원본)와 비교할 때(지금 코드)가 같은 함수로 같은 데이터를 만든다.
"""
import datetime as _dt

from django.core.files.base import ContentFile

try:  # Wagtail 3.0+
    from wagtail.models import Collection, Locale, Page, Site
except ImportError:  # Wagtail 2.x (원본)
    from wagtail.core.models import Collection, Locale, Page, Site  # noqa: F401

try:  # Wagtail 5.0+
    from wagtail.contrib.search_promotions.models import Query
except ImportError:  # Wagtail 2.x (원본)
    from wagtail.search.models import Query  # noqa: F401

from wagtail.documents import get_document_model
from wagtail.images import get_image_model

from bakerydemo.base.models import FooterText, People, StandardPage
from bakerydemo.blog.models import BlogIndexPage, BlogPage, BlogPeopleRelationship
from bakerydemo.breads.models import BreadPage
from bakerydemo.locations.models import LocationPage

Image = get_image_model()
Document = get_document_model()

# 예제 데이터의 페이지 (fixture의 url_path)
HOME = '/home/'
BREADS = '/home/breads/'
BLOG = '/home/blog/'
LOCATIONS = '/home/locations/'
ABOUT = '/home/about/'
CONTACT = '/home/contact-us/'
GALLERY = '/home/gallery/'


def aware(naive):
    return naive.replace(tzinfo=_dt.timezone.utc)


def page(url_path):
    return Page.objects.get(url_path=url_path).specific


def add_page(parent_path, new_page, live=True, published=None):
    """parent 아래에 페이지를 더한다. live이면 발행 시각을 정해 준다(목록 순서가 이것으로 정해진다)."""
    parent = Page.objects.get(url_path=parent_path)
    new_page.live = live
    if live:
        when = aware(published or _dt.datetime(2022, 4, 1, 9, 0))
        new_page.first_published_at = when
        new_page.last_published_at = when
    parent.add_child(instance=new_page)
    return new_page


def stream(model, field, raw_blocks):
    return model._meta.get_field(field).stream_block.to_python(raw_blocks)


# ---- 메뉴 (keep.md:18 — in_menu · live · 드롭다운) -----------------------------------------

def add_menu_extras():
    add_page(HOME, StandardPage(title='Menu draft', slug='menu-draft', show_in_menus=True), live=False)
    add_page(HOME, StandardPage(title='Not in menu', slug='not-in-menu', show_in_menus=False))
    add_page(ABOUT, StandardPage(title='Our team', slug='our-team', show_in_menus=True))
    add_page(ABOUT, StandardPage(title='Team draft', slug='team-draft', show_in_menus=True), live=False)
    add_page(ABOUT, StandardPage(title='Team hidden', slug='team-hidden', show_in_menus=False))


# ---- 빵 (keep.md:42 · 43 — 발행 순서, live만, 12개씩) ------------------------------------

def add_breads(count, title='Extra bread', start=_dt.datetime(2022, 4, 1, 9, 0), body_word=None, live=True):
    made = []
    for i in range(1, count + 1):
        bread = BreadPage(title='%s %02d' % (title, i), slug='%s-%02d' % (title.lower().replace(' ', '-'), i),
                          introduction='Added for test: %s %02d' % (title, i))
        if body_word:
            bread.body = stream(BreadPage, 'body', [
                {'type': 'paragraph_block', 'value': '<p>Baked with %s every morning.</p>' % body_word}])
        made.append(add_page(BREADS, bread, live=live, published=start + _dt.timedelta(minutes=i)))
    return made


# ---- 블로그 (keep.md:34 · 46 — 섹션 3 최대 6개, date_published 내림차순, live만) ---------------

def add_blog_post(title, date, live=True, tags=(), authors=(), published=None):
    post = BlogPage(title=title, slug=title.lower().replace(' ', '-'), date_published=date,
                    introduction='Introduction of %s.' % title, subtitle='Subtitle of %s' % title)
    add_page(BLOG, post, live=live, published=published)
    for tag in tags:
        post.tags.add(tag)
    if tags:
        post.save()
    for order, person in enumerate(authors):
        BlogPeopleRelationship.objects.create(page=post, people=person, sort_order=order)
    return post


# ---- 매장 (keep.md:57 — 제목 오름차순, live만) -------------------------------------------

def add_location(title, live=True):
    location = LocationPage(title=title, slug=title.lower().replace(' ', '-'),
                            address='Test street 1\nTest town', lat_long='64.144367, -21.939182')
    return add_page(LOCATIONS, location, live=live)


# ---- 사이트 · 다국어 (keep.md:22 · 26) -------------------------------------------------

def add_second_site():
    return Site.objects.create(hostname='other.example', port=80, root_page=Page.objects.get(url_path=BLOG),
                               is_default_site=False, site_name='Other bakery')


def add_german_home():
    de, _ = Locale.objects.get_or_create(language_code='de')
    home = page(HOME)
    translated = home.copy_for_translation(de)
    revision = translated.save_revision()
    revision.publish()
    return Page.objects.get(pk=translated.pk).specific


# ---- 문서 (keep.md:88 · 94) ------------------------------------------------------------

def add_document(file_name):
    """파일 이름은 테스트마다 다르게 준다(같은 이름이면 저장소가 임의 꼬리를 붙여 주소가 바뀐다)."""
    return Document.objects.create(
        title='Bakery price list',
        file=ContentFile(b'Rye 3.50\nSourdough 4.20\n', name=file_name),
    )


# ---- 본문 블록 (keep.md:81 · 82 · 99) ----------------------------------------------------

YOUTUBE_WATCH = 'https://www.youtube.com/watch?v=SGJFWirQ3ks'
YOUTUBE_EMBED_HELP = 'https://www.youtube.com/embed/SGJFWirQ3ks'  # 편집 화면 도움말에 적힌 형식

BLOCK_DEMO_RAW = [
    {'type': 'heading_block', 'id': '11111111-0000-0000-0000-000000000001',
     'value': {'heading_text': 'Heading two', 'size': 'h2'}},
    {'type': 'heading_block', 'id': '11111111-0000-0000-0000-000000000002',
     'value': {'heading_text': 'Heading three', 'size': 'h3'}},
    {'type': 'heading_block', 'id': '11111111-0000-0000-0000-000000000003',
     'value': {'heading_text': 'Heading four', 'size': 'h4'}},
    {'type': 'heading_block', 'id': '11111111-0000-0000-0000-000000000004',
     'value': {'heading_text': 'Heading without size', 'size': ''}},
    {'type': 'paragraph_block', 'id': '11111111-0000-0000-0000-000000000005',
     'value': ('<p>Rich <b>bold</b> text with an <a linktype="page" id="61">internal link to the blog</a> '
               'and an <a href="https://wagtail.org/">external link</a>.</p>'
               '<embed alt="Embedded bread" embedtype="image" format="left" id="9"/>'
               '<p>Second paragraph.</p>')},
    {'type': 'image_block', 'id': '11111111-0000-0000-0000-000000000006',
     'value': {'image': 9, 'caption': 'Fresh loaves', 'attribution': 'Bakery photographer'}},
    {'type': 'block_quote', 'id': '11111111-0000-0000-0000-000000000007',
     'value': {'text': 'Bread is the warmest, kindest of all words.', 'attribute_name': 'Mary Berry'}},
    {'type': 'embed_block', 'id': '11111111-0000-0000-0000-000000000008', 'value': YOUTUBE_WATCH},
    {'type': 'embed_block', 'id': '11111111-0000-0000-0000-000000000009', 'value': YOUTUBE_EMBED_HELP},
]


def add_block_demo_page():
    demo = StandardPage(title='Block demo', slug='block-demo', introduction='Every block type.',
                        body=stream(StandardPage, 'body', BLOCK_DEMO_RAW))
    return add_page(HOME, demo)


def set_footer(body):
    FooterText.objects.all().delete()
    if body is not None:
        FooterText.objects.create(body=body)


def people():
    return list(People.objects.order_by('pk'))


__all__ = [
    'BlogIndexPage', 'BlogPage', 'BreadPage', 'Collection', 'Document', 'FooterText', 'Image', 'Locale',
    'LocationPage', 'Page', 'People', 'Query', 'Site', 'StandardPage',
]
