"""notes/keep.md 「B. 페이지 유형별 화면」 31–64줄 (홈 · 일반 · 빵 · 블로그 · 매장 · 갤러리)."""
import datetime as dt

from django.urls import reverse

from bakerydemo.base.models import GalleryPage
from bakerydemo.breads.models import BreadIngredient
from bakerydemo.locations.models import LocationPage

from . import data
from . import views as vw
from . import visible as v
from .base import BakeryTestCase, frozen_time, logged_in_client


def _home_parts(out):
    """홈 본문을 화면 순서로 나눈다: 히어로(처음 ~ 첫 링크=CTA), 프로모(그 뒤 ~ 첫 h2), h2마다 추천 섹션."""
    items = vw.main_outline(out)
    first_link = next((i for i, item in enumerate(items) if item[0] == 'link'), len(items) - 1)
    first_h2 = next((i for i, item in enumerate(items) if item[0] == 'h2'), len(items))
    sections = []
    for item in items[first_h2:]:
        if item[0] == 'h2':
            sections.append([item])
        else:
            sections[-1].append(item)
    return {
        'hero': items[:first_link + 1],
        'promo': items[first_link + 1:first_h2],
        'sections': sections,
        'all': items,
    }


class HomePageTests(BakeryTestCase):

    def test_L031_home_hero(self):
        """keep.md:31 히어로: 이미지, 문구, CTA 버튼, CTA가 선택한 페이지로 연결."""
        hero = self.same_view('home', '/', lambda o: _home_parts(o)['hero'])
        self.original_has(['link', '/about/', 'Learn more about Wagtail'] in hero, 'CTA가 About으로')
        self.original_has(any(i[0] == 'img' and i[1].endswith('|fill-1920x600') for i in hero), '히어로 그림')

    def test_L032_home_promo(self):
        """keep.md:32 프로모: 이미지, 제목, 리치텍스트."""
        promo = self.same_view('home', '/', lambda o: _home_parts(o)['promo'])
        self.original_has(['h3', 'Our most excellent bread'] in promo, '프로모 제목')
        self.original_has(any(i[0] == 'img' and i[1].endswith('|fill-200x200-c100') for i in promo), '프로모 그림')
        self.original_has(any(i[0] == 'text' and 'Python' in i[1] for i in promo), '프로모 리치텍스트')

    def test_L033_home_body_streamfield(self):
        """keep.md:33 본문 StreamField 렌더링 — 홈 본문 전체가 원본과 같은 순서 · 글로 나온다."""
        items = self.same_view('home', '/', lambda o: _home_parts(o)['all'])
        self.original_has(len(items) > 20, '홈 본문')

    def test_L034_home_featured_sections(self):
        """keep.md:34 추천 섹션 3개: 제목과 선택한 인덱스 페이지의 children() (섹션 1·2 최대 3개, 섹션 3 최대 6개).

        데이터: 섹션 3(블로그)의 글이 6개(예제 그대로)일 때와 하나 더해 7개일 때.
        [keep.md와 다름] 원본 템플릿은 섹션 1에 `slice:"4"`를 써서 빵을 4개까지 보인다.
        """
        def titles(out):
            """섹션마다 [제목, 그 섹션의 항목 링크(주소 · 글) 순서대로]. 섹션 1 뒤에 오는 홈 본문의 외부 링크는 뺀다."""
            return [[s[0][1], [i[1:] for i in s if i[0] == 'link' and i[1].startswith('/')]]
                    for s in _home_parts(out)['sections']]

        six = self.same_view('blog_has_6', '/', titles)
        data.add_blog_post('Seventh post', dt.date(2022, 4, 1))
        seven = self.same_view('blog_has_7', '/', titles)
        counts = lambda sections: {name: len({href for href, _ in links}) for name, links in sections}
        self.original_has(counts(six)['Blog'] == 6 and counts(seven)['Blog'] == 6, '섹션 3은 7개 중 6개')
        self.original_has(counts(six)['Locations'] == 3, '섹션 2는 6개 중 3개')
        self.original_has(counts(six)['Breads'] == 4, '[원본] 섹션 1은 11개 중 4개 (keep.md는 3개)')


class StandardPageTests(BakeryTestCase):

    def test_L037_standard_page(self):
        """keep.md:37 일반 페이지: 히어로 이미지, 소개문, 본문 StreamField (About).

        [keep.md와 다름] 원본 템플릿(standard_page.html)은 소개문(introduction)을 출력하지 않는다.
        """
        got = self.same_view('about', '/about/', vw.page_view)
        self.original_has(any(i[0] == 'img' for i in got['main']), '이미지')
        self.original_has(not any('Things to know about this demo site' in str(i) for i in got['main']),
                          '[원본] 소개문은 화면에 없음')


class BreadTests(BakeryTestCase):

    def test_L040_bread_detail_origin_and_type(self):
        """keep.md:40 ★ 빵 상세에 원산지(Country)와 종류(BreadType)가 보인다."""
        pair = lambda out: [[label, vw.text_after(vw.main_text(out), label)] for label in ('Origin', 'Type')]
        for slug in ('anadama-bread', 'bolani'):
            got = self.same_view(slug, '/breads/%s/' % slug, pair)
            self.original_has(all(value for _, value in got), '원산지 · 종류 값')

    def test_L041_bread_detail_intro_image_body_ingredients(self):
        """keep.md:41 상세: 소개, 이미지, 본문, 재료(M2M).

        데이터: 예제의 빵은 재료와 본문이 비어 있어 Anpan에 재료 3개와 본문 한 단락을 넣는다.
        """
        before = self.same_view('anpan_as_is', '/breads/anpan/', vw.main_outline)
        bread = data.page('/home/breads/anpan/')
        bread.ingredients.set(BreadIngredient.objects.order_by('pk')[:3])
        bread.body = data.stream(type(bread), 'body', [
            {'type': 'paragraph_block', 'value': '<p>Filled with sweet red bean paste.</p>'}])
        bread.save()
        after = self.same_view('anpan_with_ingredients', '/breads/anpan/', vw.main_outline)
        self.original_has(['h4', 'Ingredients'] in after and ['text', 'Flour'] in after and
                          ['text', 'Filled with sweet red bean paste.'] in after, '재료와 본문')
        self.original_has(any(i[0] == 'img' for i in before), '이미지')

    def test_L042_bread_list_order_live_only(self):
        """keep.md:42 목록: first_published_at 내림차순, live인 하위 페이지만. 데이터: draft 빵 1, 새 빵 1."""
        data.add_breads(1, title='Draft loaf', live=False)
        data.add_breads(1, title='Newest loaf', start=dt.datetime(2022, 4, 10, 9, 0))
        got = self.same_view('breads', '/breads/', lambda o: vw.links_under(o, '/breads/'))
        names = [t for _, t in got]
        self.original_has(names[0].startswith('Newest loaf') and not any('Draft' in n for n in names),
                          '최근 발행이 먼저, draft 없음')

    def test_L043_bread_pagination_12(self):
        """keep.md:43 12개씩 페이지네이션: ?page=가 숫자가 아니면 1페이지, 범위 초과면 마지막 페이지.

        데이터: 빵을 1개 더해 12개(경계), 또 1개 더해 13개(한 칸 넘음).
        """
        view = lambda o: {'breads': vw.links_under(o, '/breads/'), 'pagination': vw.pagination_view(o)}
        data.add_breads(1)
        twelve = self.same_view('count_12', '/breads/', view)
        twelve_p2 = self.same_view('count_12_page_2', '/breads/?page=2', view)
        data.add_breads(1, title='Thirteenth loaf', start=dt.datetime(2022, 4, 2, 9, 0))
        got = {case: self.same_view(case, path, view) for case, path in [
            ('count_13', '/breads/'), ('count_13_page_2', '/breads/?page=2'),
            ('count_13_page_abc', '/breads/?page=abc'), ('count_13_page_99', '/breads/?page=99'),
            ('count_13_page_0', '/breads/?page=0')]}
        self.original_has(len(twelve['breads']) == 12 and twelve_p2 == twelve, '12개는 한 쪽')
        self.original_has(len(got['count_13']['breads']) == 12 and len(got['count_13_page_2']['breads']) == 1,
                          '13개는 12 + 1')
        self.original_has(got['count_13_page_abc'] == got['count_13'], '숫자 아님 → 1쪽')
        self.original_has(got['count_13_page_99'] == got['count_13_page_2'], '범위 초과 → 마지막 쪽')


class BlogTests(BakeryTestCase):

    def test_L046_blog_order_live_only(self):
        """keep.md:46 ★ 목록 순서: date_published 내림차순, live인 글만. 데이터: draft 글 1, 새 글 1."""
        data.add_blog_post('Draft post', dt.date(2022, 4, 5), live=False)
        data.add_blog_post('Spring post', dt.date(2022, 3, 1))
        got = self.same_view('blog', '/blog/', lambda o: [l for l in vw.links_under(o, '/blog/') if '/tags/' not in l[0]])
        self.original_has(got[0][0] == '/blog/spring-post/' and not any('draft' in h for h, _ in got),
                          '최근 날짜가 먼저, draft 없음')

    def test_L047_tag_archive_only_tagged_posts(self):
        """keep.md:47 ★ 태그 아카이브 <목록URL>/tags/<slug>/가 그 태그의 글만 보여 준다."""
        posts = lambda o: [l for l in vw.links_under(o, '/blog/') if '/tags/' not in l[0]]
        yeast = self.same_view('yeast', '/blog/tags/yeast/', posts)
        fire = self.same_view('fire', '/blog/tags/fire/', posts)
        self.original_has(len(yeast) == 3 and len(fire) == 1, 'yeast 3개 · fire 1개')

    def test_L048_blog_tag_list(self):
        """keep.md:48 태그 목록(get_child_tags) 표시 — 목록과 태그 화면 모두."""
        tags = lambda o: [l for l in vw.main_links(o) if '/tags/' in l[0]]
        got = self.same_view('blog', '/blog/', tags)
        self.same_view('tag_page', '/blog/tags/yeast/', tags)
        self.original_has([t for _, t in got] == sorted(t for _, t in got) and len(got) == 8, '정렬된 태그 8개')

    def test_L049_tag_redirects_and_notice(self):
        """keep.md:49 /tags/이거나 없는 slug는 목록으로 리다이렉트, 없는 slug면 안내 메시지."""
        bare = self.same_view('tags_root', '/blog/tags/', lambda o: o.status)
        unknown = self.same_view('unknown', '/blog/tags/no-such-tag/', lambda o: o.status)
        notice = self.same_view('unknown_followed', '/blog/tags/no-such-tag/', vw.alerts, follow=True)
        root_notice = self.same_view('tags_root_followed', '/blog/tags/', vw.alerts, follow=True)
        self.original_has(bare in (301, 302) and unknown in (301, 302), '리다이렉트')
        self.original_has(notice and not root_notice, '없는 slug에만 안내')

    def test_L050_no_posts_message(self):
        """keep.md:50 글이 없으면 "Oh, snap…" — 글이 없는 태그(pie)와, 글이 없는 새 블로그 목록."""
        pie = self.same_view('tag_without_posts', '/blog/tags/pie/', vw.main_text)
        data.add_page(data.HOME, data.BlogIndexPage(title='Empty blog', slug='empty-blog'))
        empty = self.same_view('empty_blog', '/empty-blog/', vw.main_text)
        self.original_has(any(b.startswith('Oh, snap') for b in pie) and any(b.startswith('Oh, snap') for b in empty),
                          'Oh, snap 안내문')

    def test_L051_blog_index_preview(self):
        """keep.md:51 관리자 미리보기(serve_preview) — 블로그 목록의 view_draft 화면."""
        url = reverse('wagtailadmin_pages:view_draft', args=[data.page(data.BLOG).pk])
        got = self.same_view('preview', url, vw.main_outline, client=logged_in_client())
        self.original_has(len([i for i in got if i[0] == 'link' and i[2]]) >= 6, '미리보기에 글 목록')

    def test_L052_blog_post_detail(self):
        """keep.md:52 상세: 부제, 소개, 이미지, 본문, 발행일, 저자(People, 순서 유지), 태그 링크.

        데이터: 부제 · 저자 2명 · 태그가 있는 새 글. 예제의 저자 2명 글 두 개(순서가 서로 반대)도 본다.
        """
        people = data.people()
        data.add_blog_post('Detail post', dt.date(2022, 3, 2), tags=['yeast', 'baking'],
                           authors=[people[3], people[0]])
        for slug in ('joy-baking-soda', 'sliced-bread', 'detail-post'):
            got = self.same_view(slug, '/blog/%s/' % slug, vw.main_outline)
            self.original_has(any(i[0] == 'link' and '/tags/' in i[1] for i in got), '태그 링크')
        self.original_has(['text', 'Subtitle of Detail post'] in got, '부제')


class LocationTests(BakeryTestCase):

    BOUNDARIES = [  # New York 매장(월 08:00–18:00, 토 · 일 closed)
        ('mon_1200', dt.datetime(2022, 4, 11, 12, 0, 0)),
        ('mon_0800_opening', dt.datetime(2022, 4, 11, 8, 0, 0)),
        ('mon_075959_before_opening', dt.datetime(2022, 4, 11, 7, 59, 59)),
        ('mon_1800_closing', dt.datetime(2022, 4, 11, 18, 0, 0)),
        ('mon_180001_after_closing', dt.datetime(2022, 4, 11, 18, 0, 1)),
        ('tue_1200', dt.datetime(2022, 4, 12, 12, 0, 0)),
        ('wed_1200', dt.datetime(2022, 4, 13, 12, 0, 0)),
        ('thu_1200', dt.datetime(2022, 4, 14, 12, 0, 0)),
        ('fri_1200', dt.datetime(2022, 4, 15, 12, 0, 0)),
        ('sat_1200_closed_day', dt.datetime(2022, 4, 16, 12, 0, 0)),
        ('sun_1200_closed_day', dt.datetime(2022, 4, 17, 12, 0, 0)),
    ]

    def test_L055_open_closed_status_boundaries(self):
        """keep.md:55 ★ 영업 상태 문구: 영업 중이면 "currently open", 아니면 "currently closed".

        is_open은 시간대 없는 지금 시각(datetime.now())과 영문 요일 약어(MON 등)를 쓴다. 시각을 고정해 경계 양쪽을 본다.
        [원본 버그 유지] 요일 약어가 TUE · THU인데 저장값은 TUES · THUR라서 화 · 목요일은 영업시간 안이어도 closed.
        """
        got = {}
        for case, when in self.BOUNDARIES:
            with frozen_time(when):
                got[case] = self.same_view(case, '/locations/new-york/', vw.location_status)
        is_open = {case: 'currently open' in status for case, status in got.items()}
        self.original_has(is_open['mon_1200'] and is_open['mon_0800_opening'] and is_open['mon_1800_closing'],
                          '영업시간 안 · 경계 시각은 open')
        self.original_has(not is_open['mon_075959_before_opening'] and not is_open['mon_180001_after_closing'],
                          '경계 한 칸 밖은 closed')
        self.original_has(not is_open['tue_1200'] and not is_open['thu_1200'] and is_open['wed_1200'],
                          '[원본 버그] 화 · 목은 closed')

    def test_L056_opening_hours_in_order_closed(self):
        """keep.md:56 ★ 요일별 영업시간 목록이 순서대로 나오고, closed이면 "Closed"."""
        for slug in ('new-york', 'wellington'):
            got = self.same_view(slug, '/locations/%s/' % slug, vw.opening_hours)
            self.original_has(got and any('Closed' in line for line in got), '%s의 Closed' % slug)

    def test_L057_location_list_title_order_live_only(self):
        """keep.md:57 목록: 제목 오름차순, live인 매장만. 데이터: draft 매장 1, live 매장 1."""
        data.add_location('Aardvark draft', live=False)
        data.add_location('Zzz bakery')
        got = self.same_view('locations', '/locations/', vw.main_outline)
        titles = [i[2] for i in got if i[0] == 'link' and i[1].startswith('/locations/') and i[2]]
        self.original_has(titles == sorted(titles) and 'Zzz bakery' in titles and 'Aardvark draft' not in titles,
                          '제목순, draft 없음')

    def test_L058_address_line_breaks(self):
        """keep.md:58 주소가 줄바꿈과 함께 표시."""
        got = self.same_view('reykjavik', '/locations/reykjavik/', vw.address_lines)
        self.original_has(got and len(got) >= 3, '주소 여러 줄')

    def test_L059_google_map_lat_long_marker(self):
        """keep.md:59 위도/경도(lat_long)로 Google Maps 렌더링 (Maps JS 로드, 마커, 제목)."""
        for slug in ('reykjavik', 'hofn'):
            got = self.same_view(slug, '/locations/%s/' % slug, vw.map_view)
            self.original_has(got['maps_scripts'] and got['lat'] and got['marker_title'], '지도 · 마커')

    def test_L060_lat_long_validation(self):
        """keep.md:60 lat_long 정규식 검증 유지 — 값마다 통과/오류 메시지."""
        from django.core.exceptions import ValidationError
        field = LocationPage._meta.get_field('lat_long')
        results = []
        for value in ['64.144367, -21.939182', '64.144367,-21.939182', '-1,2', '64,-21', '64.144367',
                      'abc, def', '64.1, -21.9, 3', ' 64.1,-21.9', '64.1 ,-21.9']:
            try:
                field.run_validators(value)
                results.append([value, 'ok'])
            except ValidationError as error:
                results.append([value, [e.code for e in error.error_list], error.messages])
        got, original = self.observe('validation', results)
        self.same(got, original)
        self.original_has(original[0][1] == 'ok' and original[5][1] != 'ok', '맞는 값 통과, 틀린 값 오류')


class GalleryTests(BakeryTestCase):

    def test_L063_gallery_collection_images(self):
        """keep.md:63 선택한 Collection의 이미지가 나열 ({% gallery %})."""
        got = self.same_view('gallery', '/gallery/', vw.main_outline)
        self.original_has(len([i for i in got if i[0] == 'img']) > 3, '컬렉션 그림들')

    def test_L064_gallery_no_subpages(self):
        """keep.md:64 갤러리 아래에는 하위 페이지를 만들 수 없다."""
        gallery = data.page(data.GALLERY)
        value = {
            'subpage_types': list(GalleryPage.subpage_types),
            'allowed_subpage_models': [m.__name__ for m in GalleryPage.allowed_subpage_models()],
            'creatable_subpage_models': [m.__name__ for m in GalleryPage.creatable_subpage_models()],
            'can_create_standard_page_here': data.StandardPage.can_create_at(gallery),
        }
        got, original = self.observe('rules', value)
        self.same(got, original)
        self.original_has(original['allowed_subpage_models'] == [], '하위 페이지 유형 없음')
