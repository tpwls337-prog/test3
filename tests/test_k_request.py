"""notes/request.md 「유지할 기능」 = notes/keep.md 8–15줄 (★, harness/CONTRACT.md의 K1–K8)."""
import datetime as dt
import hashlib
import os

from django.core.files.storage import default_storage

from . import data
from . import views as vw
from .base import BakeryTestCase, frozen_time


class RequestedFeatureTests(BakeryTestCase):

    def test_L008_K1_menu_reaches_every_screen(self):
        """keep.md:8 ★ 메뉴: 홈과 위 메뉴로 모든 화면에 간다. 좁은 화면에서는 ☰ 단추로 메뉴가 열린다.

        첫 화면에서 링크만 따라가 닿는 화면 목록(상태 · 제목 · h1 · 메뉴)이 원본과 같다.
        ☰ 단추는 단추 · 단추가 여는 메뉴 · 그 동작을 맡은 JS/CSS 파일이 원본과 같은지까지 본다.
        실제로 눌러 열리는지는 브라우저가 있어야 하므로 여기서는 보지 않는다(추측의 영역).
        """
        reached, original = self.observe('crawl_from_home', vw.crawl(self.client))
        self.same(reached, original)
        sitemap, sitemap_original = self.fetch('sitemap', '/sitemap.xml')
        pages = [loc for loc, _ in vw.sitemap_entries(sitemap_original)]
        self.original_has(pages and all(p in original for p in pages), '사이트맵의 모든 화면에 링크로 닿음')
        self.original_has(all(e['menu'] == original['/']['menu'] for e in original.values() if 'menu' in e),
                          '모든 화면에 같은 위 메뉴')

        home, home_original = self.fetch('home', '/')
        self.same(vw.hamburger(home.doc), vw.hamburger(home_original.doc))
        self.original_has(vw.hamburger(home_original.doc)['opens_links'], '☰ 단추가 메뉴 링크를 연다')
        assets = vw.menu_asset_urls(home.doc)
        self.same(assets, vw.menu_asset_urls(home_original.doc))
        got, original_assets = self.observe('menu_assets', vw.fetch_assets(self.client, assets))
        self.same(vw.without_content_type(got), vw.without_content_type(original_assets))

    def test_L009_K2_blog_order_and_tag_filter(self):
        """keep.md:9 ★ 블로그: 글 목록의 순서가 그대로이고, 태그를 누르면 그 태그의 글만 남는다."""
        blog, original = self.fetch('blog', '/blog/')
        self.same(vw.links_under(blog, '/blog/'), vw.links_under(original, '/blog/'))
        all_posts = [l for l in vw.links_under(original, '/blog/') if '/tags/' not in l[0]]
        tag_links = [l for l in vw.links_under(original, '/blog/') if '/tags/' in l[0]]
        self.original_has(len(all_posts) == 6 and tag_links, '글 6개와 태그 링크')
        for href, name in tag_links:
            # 원본의 태그 링크는 끝 슬래시가 없어(/blog/tags/yeast) 한 번 301로 옮겨 간다. 누른 그대로 따라간다.
            tagged = self.same_view('tag_' + name, href, vw.main_outline, follow=True)
            posts = [i for i in tagged if i[0] == 'link' and i[1].startswith('/blog/') and '/tags/' not in i[1]
                     and i[2]]
            self.original_has(0 < len(posts) < len(all_posts), '태그 %s를 누르면 일부 글만 남음' % name)

    def test_L010_K3_every_bread_shows_origin_and_type(self):
        """keep.md:10 ★ 빵: 빵마다 원산지와 종류가 보인다 (목록과 상세 모두)."""
        listing, original = self.fetch('breads', '/breads/')
        self.same(vw.main_text(listing), vw.main_text(original))
        breads = vw.links_under(original, '/breads/')
        self.original_has(len(breads) == 11, '빵 11개')
        for href, _ in breads:
            detail, detail_original = self.fetch('bread_' + href.strip('/').split('/')[-1], href)
            pair = lambda out: {'origin': vw.text_after(vw.main_text(out), 'Origin'),
                                'type': vw.text_after(vw.main_text(out), 'Type')}
            self.same(pair(detail), pair(detail_original))
            self.original_has(all(pair(detail_original).values()), '%s 원산지 · 종류' % href)

    def test_L011_K4_location_hours_and_status(self):
        """keep.md:11 ★ 매장: 영업시간과 영업 상태 문구가 보인다.

        시각을 2022-04-11(월) 12:00과 2022-04-17(일) 12:00으로 고정해 매장 6곳을 모두 본다.
        """
        listing, original = self.fetch('locations', '/locations/')
        self.same(vw.main_text(listing), vw.main_text(original))
        locations = vw.links_under(original, '/locations/')
        self.original_has(len(locations) == 6, '매장 6곳')
        view = lambda out: {'status': vw.location_status(out), 'hours': vw.opening_hours(out)}
        statuses = []
        for day, when in [('mon', dt.datetime(2022, 4, 11, 12, 0)), ('sun', dt.datetime(2022, 4, 17, 12, 0))]:
            with frozen_time(when):
                for href, _ in locations:
                    got = self.same_view('%s_%s' % (day, href.strip('/').split('/')[-1]), href, view)
                    self.original_has(got['status'] and 'currently' in got['status'] and got['hours'],
                                      '%s 영업 상태 문구와 영업시간' % href)
                    statuses.append('currently open' in got['status'])
        self.original_has(any(statuses) and not all(statuses), '열린 매장과 닫힌 매장이 모두 나온다')

    def test_L012_K5_search_finds_post_bread_location(self):
        """keep.md:12 ★ 검색: 검색하면 맞는 글 · 빵 · 매장이 나온다."""
        labels = set()
        for q in ('bread', 'iceland'):
            got = self.same_view('search_' + q, '/search/?q=' + q, vw.search_results,
                                known_change=lambda view, q=q: vw.without_index_leak(view, q))
            labels.update(b.split(' ')[0] for b in got['text'])
        self.original_has({'Blog', 'Location:', 'Bread'} <= labels, '글 · 매장 · 빵 결과')

    def test_L013_K6_contact_submit_shows_thanks(self):
        """keep.md:13 ★ 문의: 문의를 보내면 감사 화면이 뜬다."""
        form = {'subject': 'Hello', 'your_name': 'Test User', 'your_email': 'test@example.com',
                'purpose': 'Question', 'body': 'Do you bake rye on Sundays?'}
        got = self.same_view('submit', '/contact-us/', vw.main_text, method='post', data=form)
        self.original_has(any('Thanks!' in b for b in got), '감사 문구')

    def test_L014_K7_api_pages_names_and_values(self):
        """keep.md:14 ★ 외부 연동 API: /api/v2/pages/ 응답의 항목 이름과 값이 그대로다 (JSON 전체가 같다)."""
        for case, path in [('list', '/api/v2/pages/'), ('list_offset_20', '/api/v2/pages/?offset=20'),
                           ('detail_home', '/api/v2/pages/60/'), ('detail_bread', '/api/v2/pages/34/'),
                           ('detail_blog', '/api/v2/pages/62/')]:
            current, original = self.fetch(case, path)
            self.same(current.status, original.status, case)
            self.same(current.json(), original.json(), case)
        self.original_has(original.status == 200, 'API 응답')

    def test_L015_K8_pages_and_images_unchanged(self):
        """keep.md:15 ★ 데이터: DB의 페이지와 이미지가 그대로다.

        건수는 problems.md 「0. 공통 준비」의 값(페이지 31 · 이미지 37 · 문의 1 · 태그 13 · 검색어 3).
        """
        from wagtail.contrib.forms.models import FormSubmission
        from taggit.models import Tag
        counts = {'pages': data.Page.objects.count(), 'images': data.Image.objects.count(),
                  'form_submissions': FormSubmission.objects.count(), 'tags': Tag.objects.count(),
                  'search_queries': data.Query.objects.count()}
        got, original = self.observe('counts', counts)
        self.same(got, original)
        self.original_has(original == {'pages': 31, 'images': 37, 'form_submissions': 1, 'tags': 13,
                                       'search_queries': 3}, 'problems.md의 건수')
        pages = [[p.pk, p.url_path, p.slug, p.title, p.live, p.depth, '%s.%s' % (
            p.specific_class._meta.app_label, p.specific_class.__name__)]
            for p in data.Page.objects.order_by('path')]
        self.same(*self.observe('pages', pages))
        images = []
        for image in data.Image.objects.order_by('pk'):
            with default_storage.open(image.file.name, 'rb') as f:
                digest = hashlib.sha256(f.read()).hexdigest()
            images.append([image.pk, image.title, os.path.basename(image.file.name), image.width, image.height,
                           image.collection.name, digest])
        self.same(*self.observe('images', images))
