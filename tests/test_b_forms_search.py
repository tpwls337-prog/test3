"""notes/keep.md 「B. 페이지 유형별 화면」 67–83줄 (문의 폼 · 검색 · 본문 StreamField 블록)."""
import json

from django.core import mail
from django.core.files.storage import default_storage
from django.test import Client, override_settings
from wagtail.contrib.forms.models import FormSubmission

from . import data
from . import views as vw
from . import visible as v
from .base import BakeryTestCase

GOOD_FORM = {'subject': 'Hello', 'your_name': 'Test User', 'your_email': 'test@example.com',
             'purpose': 'Question', 'body': 'Do you bake rye on Sundays?'}
FAKE_ES = {'default': {'BACKEND': 'tests.fake_elasticsearch_backend', 'INDEX': 'bakerydemo'}}


def _form_view(out):
    main = v.main(out.doc)
    return {'text': v.blocks(main), 'controls': v.form_controls(main)}


def _submission_data(submission):
    value = submission.form_data
    return json.loads(value) if isinstance(value, str) else value


class FormPageTests(BakeryTestCase):

    def test_L067_thank_you_text(self):
        """keep.md:67 ★ 제출하면 감사 화면(thank_you_text)이 뜬다."""
        got = self.same_view('submit', '/contact-us/', vw.main_outline, method='post', data=GOOD_FORM)
        self.original_has(['text', 'Thanks!'] in got, '감사 문구')

    def test_L068_form_fields_required_help(self):
        """keep.md:68 폼 필드 동적 렌더링, required 표시(*), 도움말."""
        got = self.same_view('form', '/contact-us/', _form_view)
        self.original_has(any("What's on your mind?" in t for t in got['text']), '도움말')
        # 원본에서 선택 칸(purpose)에는 required 속성이 없다 — 그대로 지킨다
        self.original_has(['select', 'purpose', ['Comment', 'Question', 'Feedback'], False] in
                          [list(c) for c in got['controls']], '선택지 필드')
        self.original_has(sum(t.count('*') for t in got['text']) == 5, '필수 표시(*) 5개')

    def test_L069_csrf_and_validation_errors(self):
        """keep.md:69 CSRF 토큰 포함, 검증 오류 표시. 데이터: 빈 제출, 메일 형식 오류, 토큰 없는 제출."""
        form = self.same_view('form', '/contact-us/', _form_view)
        self.original_has(['hidden', 'csrfmiddlewaretoken', '<값>', False] in [list(c) for c in form['controls']],
                          'CSRF 토큰 칸')
        self.same_view('empty_submit', '/contact-us/', _form_view, method='post', data={})
        bad = dict(GOOD_FORM, your_email='not-an-email', subject='')
        self.same_view('bad_email_no_subject', '/contact-us/', _form_view, method='post', data=bad)
        strict = Client(enforce_csrf_checks=True)
        got = self.same_view('no_csrf_token', '/contact-us/', lambda o: o.status, method='post', data=GOOD_FORM,
                             client=strict)
        self.original_has(got == 403, '토큰 없으면 403')
        self.same(FormSubmission.objects.count(), 1, '실패한 제출은 저장되지 않는다')

    def test_L070_submission_saved_and_emailed(self):
        """keep.md:70 제출 데이터 저장과 이메일 발송 (from, to, subject)."""
        self.fetch('submit', '/contact-us/', method='post', data=GOOD_FORM)
        submissions = [[s.page.url_path, _submission_data(s)] for s in FormSubmission.objects.order_by('pk')]
        sent = [{'subject': m.subject, 'from': m.from_email, 'to': m.to, 'body': m.body} for m in mail.outbox]
        got, original = self.observe('saved_and_sent', {'submissions': submissions, 'mail': sent})
        self.same(got, original)
        self.original_has(len(original['submissions']) == 2 and len(original['mail']) == 1, '저장 1건 + 메일 1통')
        self.original_has(original['mail'][0]['subject'] == 'Contact message from Wagtail Demo site', '메일 제목')


class SearchTests(BakeryTestCase):

    def test_L073_search_post_bread_location(self):
        """keep.md:73 ★ 검색하면 맞는 글 · 빵 · 매장이 나온다."""
        found = {}
        for q in ('yeast', 'anpan', 'reykjavik'):
            found[q] = self.same_view(q, '/search/?q=' + q, vw.search_results)
        self.original_has(any(t.startswith('Blog post:') for t in found['yeast']['text']), '글')
        self.original_has(any(t.startswith('Bread') for t in found['anpan']['text']), '빵')
        self.original_has(any(t.startswith('Location:') for t in found['reykjavik']['text']), '매장')

    def test_L074_search_empty_and_no_results(self):
        """keep.md:74 쿼리 없음: "You didn't search for anything!", 결과 없음: "No results found"."""
        empty = self.same_view('no_query', '/search/', vw.main_text)
        blank = self.same_view('blank_query', '/search/?q=', vw.main_text)
        none = self.same_view('no_results', '/search/?q=zzqqxx', vw.main_text)
        self.original_has(any('search for anything' in t for t in empty) and blank == empty, '빈 쿼리 문구')
        self.original_has('No results found' in none, '결과 없음 문구')

    def test_L075_search_backend_scope(self):
        """keep.md:75 기본 DB 백엔드는 Blog · Bread · Location만, Elasticsearch 설정 시 live 전체 페이지를 검색.

        Elasticsearch 서버가 없어서, 이름에 elasticsearch가 든 테스트용 백엔드(실제 검색은 DB)로 그 갈래를 돈다.
        """
        db = {q: self.same_view('db_' + q, '/search/?q=' + q, vw.search_results) for q in ('about', 'gallery')}
        with override_settings(WAGTAILSEARCH_BACKENDS=FAKE_ES):
            es = {q: self.same_view('es_' + q, '/search/?q=' + q, vw.search_results_unordered)
                  for q in ('about', 'gallery')}
        self.original_has(['/about/', 'About'] not in [list(l) for l in db['about']['links']] and
                          ['/about/', 'About'] in [list(l) for l in es['about']['links']] and
                          not db['gallery']['links'] and es['gallery']['links'], 'ES 설정에서만 일반 페이지가 나온다')

    def test_L076_search_labels_and_links(self):
        """keep.md:76 결과 라벨(Blog post: / Location: / Bread)과 링크."""
        got = self.same_view('bread', '/search/?q=bread', vw.search_results,
                             known_change=lambda view: vw.without_index_leak(view, 'bread'))
        iceland = self.same_view('iceland', '/search/?q=iceland', vw.search_results)
        labels = {t.split(' ')[0] for t in got['text'] + iceland['text']}
        self.original_has({'Blog', 'Location:', 'Bread'} <= labels, '세 라벨')

    def test_L077_search_pagination_10_and_hits(self):
        """keep.md:77 10개씩 페이지네이션, 검색할 때 Query 히트 기록.

        데이터: 'Zebra'가 이름에 든 빵 10개(경계), 하나 더해 11개(한 칸 넘음).
        """
        data.add_breads(10, title='Zebra loaf')
        ten = self.same_view('count_10', '/search/?q=zebra', vw.search_results)
        ten_p2 = self.same_view('count_10_page_2', '/search/?q=zebra&page=2', vw.search_results)
        data.add_breads(1, title='Zebra roll')
        got = {case: self.same_view(case, path, vw.search_results) for case, path in [
            ('count_11', '/search/?q=zebra'), ('count_11_page_2', '/search/?q=zebra&page=2'),
            ('count_11_page_abc', '/search/?q=zebra&page=abc'), ('count_11_page_99', '/search/?q=zebra&page=99')]}
        hits = {}
        for query in data.Query.objects.order_by('query_string'):
            hits[query.query_string] = sorted([str(h.date), h.hits] for h in query.daily_hits.all())
        self.same(*self.observe('query_hits', hits))
        count = lambda view: len([l for l in view['links'] if l[1]])
        self.original_has(count(ten) == 10 and ten_p2 == ten, '10개는 한 쪽')
        self.original_has(count(got['count_11']) == 10 and count(got['count_11_page_2']) == 1, '11개는 10 + 1')
        self.original_has(got['count_11_page_abc'] == got['count_11'] and got['count_11_page_99'] == got['count_11_page_2'],
                          '숫자 아님 → 1쪽, 범위 초과 → 마지막 쪽')

    def test_L078_search_fields(self):
        """keep.md:78 검색 대상 필드: Blog · Bread는 body, Location은 address와 body.

        단어: ascomycota(블로그 본문), sourdoughstarter(빵 본문 — 예제 빵은 본문이 비어 데이터로 더함),
        laugavegur(매장 주소), dolor(매장 본문), potash(블로그 소개문 — 대상 아님), kerala(빵 소개문 — 대상 아님).
        """
        data.add_breads(1, title='Field test loaf', body_word='sourdoughstarter')
        got = {}
        for q in ('ascomycota', 'sourdoughstarter', 'laugavegur', 'dolor', 'potash', 'kerala'):
            got[q] = self.same_view(q, '/search/?q=' + q, vw.search_results)
        found = {q: bool(view['links']) for q, view in got.items()}
        self.original_has(found['ascomycota'] and found['sourdoughstarter'] and found['laugavegur'] and found['dolor'],
                          '본문 · 주소 단어로 찾음')
        self.original_has(not found['potash'] and not found['kerala'], '소개문은 검색 대상 아님')


class StreamFieldTests(BakeryTestCase):

    def test_L081_stream_blocks_render(self):
        """keep.md:81 제목(h2~h4), 리치텍스트, 이미지(캡션 · 출처), 인용문(출처), 임베드(YouTube URL).

        데이터: 모든 블록을 담은 일반 페이지 하나 (제목 크기를 고르지 않은 제목 블록 포함).
        """
        data.add_block_demo_page()
        got = self.same_view('block_demo', '/block-demo/', vw.main_outline)
        self.original_has(['h2', 'Heading two'] in got and ['h3', 'Heading three'] in got and
                          ['h4', 'Heading four'] in got, '제목 h2 · h3 · h4')
        self.original_has(['text', 'Fresh loaves - Bakery photographer'] in got, '그림 캡션 · 출처')
        self.original_has(['text', 'Mary Berry'] in got, '인용 출처')
        self.original_has(any(i[0] == 'iframe' and 'youtube.com/embed/' in i[1] for i in got), 'YouTube 임베드')

    def test_L082_stored_json_and_richtext_links(self):
        """keep.md:82 기존 DB의 StreamField JSON과 리치텍스트(내부 링크, 이미지 임베드)가 그대로 읽힌다."""
        def fixed_ids_only(blocks):
            # 예제 데이터의 블록에는 id가 저장돼 있지 않아 읽을 때마다 새 id가 생긴다(원본도 같다). 그 값만 가린다.
            for block in blocks:
                if not block.get('id', '').startswith('11111111-'):
                    block['id'] = '<생성 id>'
            return blocks

        stored = []
        for page in data.Page.objects.order_by('path').specific():
            for name in ('body', 'promo_text', 'thank_you_text'):
                if hasattr(page, name):
                    value = getattr(page, name)
                    if hasattr(value, 'stream_block'):
                        value = fixed_ids_only(value.stream_block.get_prep_value(value))
                    stored.append([page.url_path, name, value])
        stored.append(['footer', 'body', data.FooterText.objects.first().body])
        self.same(*self.observe('stored_values', stored))
        demo = data.add_block_demo_page()
        reread = data.Page.objects.get(pk=demo.pk).specific
        self.same(*self.observe('demo_reread', fixed_ids_only(reread.body.stream_block.get_prep_value(reread.body))))
        got = self.same_view('block_demo', '/block-demo/', lambda o: {'links': vw.main_links(o),
                                                                       'images': v.images(v.main(o.doc))})
        self.original_has(['/blog/', 'internal link to the blog'] in [list(l) for l in got['links']], '내부 링크')
        self.original_has(any(i[1] == 'Embedded bread' for i in got['images']), '리치텍스트 그림 embed')

    def test_L083_image_renditions(self):
        """keep.md:83 이미지 렌디션(fill-1920x600, fill-850x450-c50 등) 생성 — 화면의 그림이 만들어져 받아진다."""
        result = {}
        for path in ('/', '/blog/', '/breads/', '/locations/', '/locations/reykjavik/', '/gallery/',
                     '/blog/wild-yeast/', '/about/', '/breads/anpan/'):
            current, _ = self.fetch('page' + path.replace('/', '_'), path)
            result[path] = [[v.image_key(u), default_storage.exists(u.split('/media/', 1)[1]) if '/media/' in u else None]
                            for u in v.raw_image_urls(current.doc)]
        got, original = self.observe('renditions', result)
        self.same(got, original)
        specs = {key.split('|')[-1] for rows in original.values() for key, _ in rows}
        self.original_has({'fill-1920x600', 'fill-850x450-c50'} <= specs, '규격 fill-1920x600 · fill-850x450-c50')
        self.original_has(all(ok for rows in original.values() for _, ok in rows), '모든 렌디션 파일이 있다')
