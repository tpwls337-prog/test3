"""notes/keep.md 「A. 사이트 공통」 18–27줄."""
from django.conf import settings
from django.test import Client, override_settings

from . import data
from . import views as vw
from . import visible as v
from .base import BakeryTestCase


class SiteWideTests(BakeryTestCase):

    def test_L018_top_menu_live_in_menu_dropdown_active(self):
        """keep.md:18 ★ 상단 메뉴: 홈의 자식 중 in_menu · live만, 하위가 있으면 드롭다운, 현재 메뉴는 active.

        데이터: 홈 아래 메뉴용 draft · 메뉴에 안 넣은 live 페이지, About 아래 메뉴용 자식(live · draft · 메뉴 밖).
        """
        data.add_menu_extras()
        pages = {'home': '/', 'breads': '/breads/', 'bread': '/breads/anpan/', 'about': '/about/',
                 'about_child': '/about/our-team/', 'tag_page': '/blog/tags/yeast/'}
        got = {case: self.same_view(case, path, vw.menu_view) for case, path in pages.items()}
        titles = [item['text'] for item in got['home']]
        self.original_has('Menu draft' not in titles and 'Not in menu' not in titles, 'draft · 메뉴 밖 페이지 빠짐')
        about = next(item for item in got['home'] if item['text'] == 'About')
        self.original_has([t for _, t in about['children']] == ['Our team'], 'About 드롭다운에 live · in_menu 자식만')
        self.original_has([i['text'] for i in got['bread'] if i['active']] == ['Breads'], '빵 상세에서 Breads가 active')
        self.original_has(not any(i['active'] for i in got['home']), '홈에서는 active 없음')

    def test_L019_hamburger_button_toggles_menu(self):
        """keep.md:19 ★ 좁은 화면 ☰ 단추로 메뉴가 열리고 닫힌다 (정적 JS/CSS까지).

        단추 · 단추가 여는 메뉴 영역 · 열고 닫는 일을 하는 bootstrap JS/CSS의 내용(sha256)이 원본과 같은지 본다.
        눌렀을 때 실제로 열리고 닫히는지는 브라우저가 있어야 해서 확인하지 못한다(추측).
        """
        for case, path in [('home', '/'), ('bread', '/breads/anpan/')]:
            current, original = self.fetch(case, path)
            got = self.same(vw.hamburger(current.doc), vw.hamburger(original.doc))
            self.original_has(got and got['opens_links'], '☰ 단추가 메뉴 링크 영역을 연다')
            self.same(vw.menu_asset_urls(current.doc), vw.menu_asset_urls(original.doc))
        files = vw.menu_asset_urls(original.doc)
        got, expected = self.observe('menu_assets', vw.fetch_assets(self.client, files))
        self.same(vw.without_content_type(got), vw.without_content_type(expected))
        js = vw.asset_bytes(self.client, '/static/js/bootstrap.min.js').decode('utf-8')
        css = vw.asset_bytes(self.client, '/static/css/bootstrap.min.css').decode('utf-8')
        self.original_has('collapse' in js and '.navbar-collapse' in css, 'JS의 collapse, CSS의 navbar-collapse')

    def test_L020_breadcrumbs_hidden_at_depth_2(self):
        """keep.md:20 브레드크럼: 깊이 2 이하에서는 숨기고, 그 이상에서는 조상 경로를 표시."""
        pages = {'home_depth2': '/', 'breads_depth3': '/breads/', 'bread_depth4': '/breads/anpan/',
                 'blog_post_depth4': '/blog/wild-yeast/', 'search': '/search/?q=bread'}
        got = {case: self.same_view(case, path, vw.breadcrumb_view) for case, path in pages.items()}
        self.original_has(got['home_depth2']['text'] == [], '홈에는 브레드크럼 없음')
        self.original_has(got['bread_depth4']['text'] == ['Home', 'Breads', 'Anpan'], '깊이 4의 조상 경로')

    def test_L021_footer_text_first_snippet(self):
        """keep.md:21 푸터: FooterText 스니펫의 첫 항목을 리치텍스트로 표시 (없으면 빈 값)."""
        first = self.same_view('one_snippet', '/', vw.footer_view)
        data.FooterText.objects.create(body='<p>Second footer snippet</p>')
        two = self.same_view('two_snippets', '/', vw.footer_view)
        data.set_footer(None)
        none = self.same_view('no_snippet', '/', vw.footer_view)
        self.original_has(any('Copyright' in t for t in first['text']), '첫 스니펫 글')
        self.original_has(two == first, '두 개면 첫 항목만')
        self.original_has(not any('Copyright' in t for t in none['text']), '없으면 빈 값')

    def test_L022_site_root_by_request_host(self):
        """keep.md:22 사이트 루트를 Site.find_for_request로 찾는다 (도메인과 요청 기준).

        데이터: 두 번째 Site other.example(루트 = 블로그 목록).
        """
        data.add_second_site()
        view = lambda out: {'title': v.page_title(out.doc), 'menu': vw.menu_view(out),
                            'h1': [t for tag, t in v.headings(v.main(out.doc)) if tag == 'h1']}
        got = {}
        for case, host in [('host_default', None), ('host_original_site', '127.0.0.1:8000'),
                           ('host_other_site', 'other.example'), ('host_unknown', 'unknown.example')]:
            got[case] = self.same_view(case, '/', view, host=host)
        self.original_has(got['host_other_site'] != got['host_original_site'], '도메인마다 다른 루트')

    def test_L023_header_search_box_goes_to_search(self):
        """keep.md:23 헤더 검색 박스가 /search/?q=로 이동.

        [원본 버그 유지] 원본 폼의 action은 '/search'(끝 슬래시 없음)라서 먼저 301로 /search/?q=…에 옮겨 간다.
        """
        def search_form(doc):
            for form in v.find_all(doc, v.tag_is('form')):
                if v.main(doc) is not None and v.main(doc) in form.ancestors():
                    continue
                box = v.first(form, lambda n: n.tag == 'input' and n.get('type', 'text') in ('text', 'search'))
                if box is not None:
                    return {'action': form.get('action'), 'method': form.get('method').lower(),
                            'field': box.get('name'), 'placeholder': box.get('placeholder')}
            return None

        home, home_original = self.fetch('home', '/')
        form = self.same(search_form(home.doc), search_form(home_original.doc))
        url = '%s?%s=%s' % (form['action'], form['field'], 'bread')
        current, original = self.fetch('submit', url, follow=True)
        self.same(current.redirects, original.redirects)
        self.same(vw.search_results(current), vw.without_index_leak(vw.search_results(original), 'bread'))
        self.original_has(original.redirects == [['/search/?q=bread', 301]], '/search → /search/ 301')

    def test_L024_message_area_shows_tag_notice(self):
        """keep.md:24 메시지 영역 표시 (블로그 태그 오류 안내가 여기에 뜬다)."""
        got = self.same_view('unknown_tag', '/blog/tags/no-such-tag/', vw.alerts, follow=True)
        self.original_has(got == ['There are no blog posts tagged with "no-such-tag"'], '안내 메시지')
        self.same_view('next_page_clears', '/blog/', vw.alerts)

    def test_L025_custom_404_and_500_pages(self):
        """keep.md:25 404 / 500 커스텀 템플릿 (DEBUG=off). 500은 테스트 전용 주소로 일부러 오류를 낸다."""
        view = lambda out: {'title': v.page_title(out.doc), 'text': v.blocks(v.main(out.doc) or out.doc)}
        got404 = self.same_view('not_found', '/no-such-page/', view)
        with override_settings(DEBUG=False, ROOT_URLCONF='tests.error_urls'):
            client = Client(raise_request_exception=False)
            got500 = self.same_view('server_error', '/__test-500__/', view, client=client)
        self.original_has('Page not found' in got404['text'], '404 문구')
        self.original_has('Internal server error' in got500['text'], '500 문구')

    def test_L026_i18n_locale_trees(self):
        """keep.md:26 다국어: WAGTAIL_I18N_ENABLED=True, WAGTAIL_CONTENT_LANGUAGES로 언어별 페이지 트리 유지.

        데이터: de 로캘과 홈의 독일어 번역본(발행).
        """
        self.same(*self.observe('settings', {'WAGTAIL_I18N_ENABLED': settings.WAGTAIL_I18N_ENABLED,
                                             'WAGTAIL_CONTENT_LANGUAGES': settings.WAGTAIL_CONTENT_LANGUAGES}))
        german = data.add_german_home()
        tree = [[p.url_path, p.locale.language_code, p.title, p.live]
                for p in data.Page.objects.filter(depth__lte=2).order_by('path')]
        self.same(*self.observe('trees', tree))
        for case, path in [('api_de', '/api/v2/pages/?locale=de'), ('api_en_count', '/api/v2/pages/?locale=en&limit=1')]:
            current, original = self.fetch(case, path)
            self.same(current.status, original.status)
            self.same(current.json(), original.json())
        self.same_view('english_home_unchanged', '/', vw.main_outline)
        self.original_has(german.locale.language_code == 'de', '독일어 트리')

    def test_L027_static_and_media_served(self):
        """keep.md:27 정적 파일과 미디어(/media/) 서빙 — 개발 서버 구성(DEBUG=True)으로 받는다.

        WhiteNoise(운영 설정)는 원본 .venv에 설치돼 있지 않아 원본 출력이 없다. 그 부분은 확인하지 못한다.
        """
        home, home_original = self.fetch('home', '/')
        static = vw.asset_urls(home.doc)
        self.same(static, vw.asset_urls(home_original.doc))
        got_static, expected_static = self.observe('static', vw.fetch_assets(self.client, static))
        self.same(vw.without_content_type(got_static), vw.without_content_type(expected_static))
        media = []
        with override_settings(ROOT_URLCONF='tests.dev_urls', DEBUG=True):
            for url in v.raw_image_urls(home.doc):
                got = self.client.get(url)
                body = b''.join(got.streaming_content) if got.streaming else got.content
                got.close()
                media.append([v.image_key(url), got.status_code, got.get('Content-Type'), len(body) > 0])
            original_file = data.Image.objects.get(pk=9).file.url
            got = self.client.get(original_file)
            body = b''.join(got.streaming_content) if got.streaming else got.content
            got.close()
            import hashlib
            media.append([original_file, got.status_code, got.get('Content-Type'), hashlib.sha256(body).hexdigest()])
        got, expected = self.observe('media', media)
        self.same(got, expected)
        self.original_has(expected and all(m[1] == 200 for m in expected), '미디어 200')
