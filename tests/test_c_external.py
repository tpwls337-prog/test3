"""notes/keep.md 「C. 외부 연동」 87–99줄 (Wagtail API v2 · 사이트맵 · 문서 · 지도 · 검색엔진 · 메일 · 저장소 · 임베드)."""
from django.core import mail
from django.urls import NoReverseMatch, reverse

from . import data
from . import views as vw
from .base import NETWORK_CALLS, BakeryTestCase

GOOD_FORM = {'subject': 'Hello', 'your_name': 'Test User', 'your_email': 'test@example.com',
             'purpose': 'Question', 'body': 'Do you bake rye on Sundays?'}


class ApiTests(BakeryTestCase):

    def _same_json(self, case, path, known_change=None, normalize=None):
        """known_change: 원본 출력에서만 뺄 「알고 받아들인 차이」. normalize: 양쪽에 똑같이 적용하는 비교 규칙."""
        current, original = self.fetch(case, path)
        self.same(current.status, original.status, case)
        got, expected = current.json(), original.json()
        if known_change is not None:
            expected = known_change(expected)
        if normalize is not None:
            got, expected = normalize(got), normalize(expected)
        self.same(got, expected, case)
        return original

    def test_L087_api_pages_filters_and_fields(self):
        """keep.md:87 ★ /api/v2/pages/ 응답의 항목 이름과 값이 그대로 (목록, 상세, 필터, fields 지정)."""
        cases = [
            ('type_bread', '/api/v2/pages/?type=breads.BreadPage'),
            ('type_blog_fields', '/api/v2/pages/?type=blog.BlogPage&fields=title,date_published'),
            ('child_of_blog', '/api/v2/pages/?child_of=61'),
            ('descendant_of_breads', '/api/v2/pages/?descendant_of=3&limit=5'),
            ('fields_star', '/api/v2/pages/?fields=*&limit=3'),
            ('fields_minus_title', '/api/v2/pages/?fields=-title&limit=3'),
            ('fields_unknown', '/api/v2/pages/?fields=no_such_field'),
            ('order_title', '/api/v2/pages/?order=title&limit=5'),
            ('order_minus_id', '/api/v2/pages/?order=-id&limit=5'),
            ('slug_filter', '/api/v2/pages/?slug=anpan'),
            ('search', '/api/v2/pages/?search=bread'),
            ('limit_20', '/api/v2/pages/?limit=20'),
            ('limit_21', '/api/v2/pages/?limit=21'),
            ('show_in_menus', '/api/v2/pages/?show_in_menus=true'),
            ('detail_location', '/api/v2/pages/64/'),
            ('detail_form', '/api/v2/pages/69/'),
            ('detail_missing', '/api/v2/pages/9999/'),
            ('find_by_path', '/api/v2/pages/find/?html_path=/breads/anpan/'),
        ]
        # ?search=bread: 원본 색인 버그로만 나온 Bagel(id 39)은 원본 출력에서 빼고(tests/views.py INDEX_LEAK_*),
        # 검색 점수 순서는 검색 백엔드(2.16 SQLite → modelsearch)마다 달라 항목 · 값 · 건수만 본다.
        statuses = {}
        for case, path in cases:
            if case == 'find_by_path':
                continue
            if case == 'search':
                statuses[case] = self._same_json(case, path, known_change=vw.api_without_index_leak,
                                                 normalize=vw.api_items_unordered).status
            else:
                statuses[case] = self._same_json(case, path).status
        current, original = self.fetch('find_by_path', '/api/v2/pages/find/?html_path=/breads/anpan/')
        self.same([current.status, current.location], [original.status, original.location])
        self.original_has(statuses['type_bread'] == 200 and statuses['detail_missing'] == 404, '필터 · 없는 상세')

    def test_L088_api_images_documents(self):
        """keep.md:88 /api/v2/images/, /api/v2/documents/ 목록과 상세. 데이터: 문서 1개(예제에는 문서가 없다)."""
        self._same_json('images', '/api/v2/images/')
        self._same_json('images_offset_20', '/api/v2/images/?offset=20')
        self._same_json('image_detail', '/api/v2/images/9/')
        self._same_json('image_fields_star', '/api/v2/images/?fields=*&limit=2')
        self._same_json('documents_empty', '/api/v2/documents/')
        document = data.add_document('price-list-api.txt')
        listing = self._same_json('documents_one', '/api/v2/documents/')
        self._same_json('document_detail', '/api/v2/documents/%d/' % document.pk)
        self.original_has(listing.json()['meta']['total_count'] == 1, '문서 1개')

    def test_L089_api_json_structure(self):
        """keep.md:89 응답 JSON 구조(meta, items, total_count, 이미지 download_url 등) — 항목 이름과 값의 종류."""
        data.add_document('price-list-shape.txt')
        shapes = {}
        for case, path in [('pages', '/api/v2/pages/'), ('page_detail', '/api/v2/pages/60/'),
                           ('images', '/api/v2/images/'), ('image_detail', '/api/v2/images/9/'),
                           ('documents', '/api/v2/documents/')]:
            current, original = self.fetch(case, path)
            shapes[case] = self.same(vw.json_shape(current.json()), vw.json_shape(original.json()), case)
        self.original_has('download_url' in shapes['image_detail']['meta'] and
                          'total_count' in shapes['pages']['meta'], 'download_url · total_count')

    def test_L090_api_namespace_urls(self):
        """keep.md:90 네임스페이스 wagtailapi와 URL 구성."""
        names = [('wagtailapi:pages:listing', []), ('wagtailapi:pages:detail', [60]),
                 ('wagtailapi:pages:find', []), ('wagtailapi:images:listing', []),
                 ('wagtailapi:images:detail', [9]), ('wagtailapi:documents:listing', []),
                 ('wagtailapi:documents:detail', [1])]
        result = []
        for name, args in names:
            try:
                result.append([name, reverse(name, args=args)])
            except NoReverseMatch as error:
                result.append([name, 'NoReverseMatch: %s' % error])
        got, original = self.observe('reverse', result)
        self.same(got, original)
        self.original_has(original[0][1] == '/api/v2/pages/', 'wagtailapi:pages:listing')


class OtherIntegrationTests(BakeryTestCase):

    def test_L093_sitemap(self):
        """keep.md:93 /sitemap.xml 생성 — 주소와 수정일, 순서."""
        got = self.same_view('sitemap', '/sitemap.xml', vw.sitemap_entries)
        self.original_has(len(got) == 30, '홈 아래 페이지 30개')

    def test_L094_document_download(self):
        """keep.md:94 /documents/<id>/<filename> 문서 다운로드. 데이터: 텍스트 문서 1개."""
        document = data.add_document('price-list-download.txt')
        current, original = self.fetch('download', document.url)
        self.same([current.status, current.headers.get('Content-Disposition'), current.sha256],
                  [original.status, original.headers.get('Content-Disposition'), original.sha256])
        self.original_has(original.status == 200, '다운로드')

    def test_L095_google_maps_script_key(self):
        """keep.md:95 Google Maps JS API — 지금은 키가 설정 파일에 박혀 있다(환경변수로 옮기면 같은 값을 넣어야 통과)."""
        got = self.same_view('reykjavik', '/locations/reykjavik/', lambda o: vw.map_view(o)['maps_scripts'])
        self.original_has(got and 'key=' in got[0] and 'callback=initMap' in got[0], '키와 콜백')

    def test_L096_elasticsearch_aws(self):
        """keep.md:96 Elasticsearch(운영, ELASTICSEARCH_ENDPOINT)와 AWS 서명 인증.

        원본 .venv에 elasticsearch · aws_requests_auth 패키지가 없고 ES 서버도 없어 원본 출력을 얻을 수 없다.
        검색 view의 'elasticsearch' 갈래는 test_L075가 본다.
        """
        self.skipTest('원본 출력 없음: 원본 .venv에 elasticsearch/aws_requests_auth가 없고 ES 서버가 없다')

    def test_L097_email_console_backend(self):
        """keep.md:97 이메일 발송 (현재 콘솔 백엔드).

        개발 설정의 메일 백엔드 값과, 문의 한 건이 보내는 메일. 운영 설정(production.py)은 원본 .venv에
        dj_database_url 등이 없어 불러올 수 없다(확인하지 못함).
        """
        from bakerydemo.settings import dev
        self.fetch('submit', '/contact-us/', method='post', data=GOOD_FORM)
        value = {'dev_EMAIL_BACKEND': dev.EMAIL_BACKEND,
                 'sent': [[m.from_email, m.to, m.subject] for m in mail.outbox]}
        got, original = self.observe('mail', value)
        self.same(got, original)
        self.original_has(original['dev_EMAIL_BACKEND'].endswith('console.EmailBackend'), '콘솔 백엔드')

    def test_L098_object_storage(self):
        """keep.md:98 오브젝트 스토리지(storages) 사용 시 미디어 업로드와 조회.

        원본 .venv에 django-storages · boto3 · google-cloud-storage가 없어 원본 출력을 얻을 수 없다.
        """
        self.skipTest('원본 출력 없음: 원본 .venv에 django-storages/boto3/google-cloud-storage가 없다')

    def test_L099_oembed_youtube(self):
        """keep.md:99 임베드: wagtail.embeds의 oEmbed 제공자(YouTube) 호출.

        네트워크는 막고, YouTube oEmbed 주소에만 정해진 응답(tests/base.py YOUTUBE_OEMBED)을 준다.
        데이터: watch 주소와, 편집 화면 도움말에 적힌 /embed/ 주소의 임베드 블록.
        """
        data.add_block_demo_page()
        got = self.same_view('block_demo', '/block-demo/', lambda o: [i for i in vw.main_outline(o) if i[0] == 'iframe'])
        calls, original_calls = self.observe('oembed_calls', vw.oembed_calls(NETWORK_CALLS))
        self.same(calls, original_calls)
        self.original_has(got and original_calls and original_calls[0]['endpoint'] == 'https://www.youtube.com/oembed',
                          'YouTube oEmbed 호출과 플레이어')
