"""notes/keep.md 「F. 현재 버그로 보이는 것」 114–116줄.

[원본 버그 유지] 고치지 않고 지금 동작을 지킨다. 고치기로 정하면 이 테스트와 기대값을 사람이 함께 바꾼다.
"""
import datetime as dt

from django.test import override_settings

from bakerydemo.base.models import FormPage

from . import data
from . import views as vw
from .base import BakeryTestCase

FAKE_ES = {'default': {'BACKEND': 'tests.fake_elasticsearch_backend', 'INDEX': 'bakerydemo'}}


class KnownBugTests(BakeryTestCase):

    def test_L114_bug_pagination_links(self):
        """keep.md:114 [원본 버그 유지] 페이지네이션 번호 링크가 ?page=…&page=N 모양으로 깨져 있다.

        데이터: 빵 13개(2쪽이 생기게).
        """
        data.add_breads(2, start=dt.datetime(2022, 4, 2, 9, 0))
        first = self.same_view('page_1', '/breads/', vw.pagination_view)
        second = self.same_view('page_2', '/breads/?page=2', vw.pagination_view)
        hrefs = [h for h, _ in first['links'] + second['links']]
        self.original_has(any(h.startswith('?page=&') for h in hrefs), '깨진 번호 링크')

    def test_L115_bug_search_label_bread(self):
        """keep.md:115 [원본 버그 유지] 검색 결과 라벨이 Blog · Location 외에는 모두 "Bread".

        Elasticsearch 갈래(테스트용 백엔드)에서 일반 페이지(About)가 "Bread"로 나온다.
        """
        with override_settings(WAGTAILSEARCH_BACKENDS=FAKE_ES):
            got = self.same_view('es_about', '/search/?q=about', vw.search_results_unordered)
        self.original_has(['Bread About'] == [t for t in got['text'] if t.endswith('About')], 'About이 Bread 라벨')

    def test_L116_bug_form_page_intro(self):
        """keep.md:116 [원본 버그 유지] FormPage 템플릿이 page.intro를 쓰지만 모델에 intro가 없어 아무것도 안 나온다."""
        got = self.same_view('contact', '/contact-us/', vw.main_outline)
        value = {'FormPage_has_intro': hasattr(FormPage, 'intro'),
                 'blocks_before_form': [i for i in got if i[0] in ('h1', 'text')][:3]}
        current, original = self.observe('intro', value)
        self.same(current, original)
        self.original_has(original['FormPage_has_intro'] is False, 'intro 필드 없음')
