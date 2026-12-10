"""notes/keep.md 「D. 데이터 보존」 102–103줄.

테스트 DB는 예제 데이터(fixture)를 지금 코드의 스키마로 넣은 것이다. 실제 DB(bakerydemodb) 사본을 목표 판으로
마이그레이션한 결과는 이 테스트가 보지 않는다 (harness/CONTRACT.md D3에서 따로 본다).
"""
import datetime as dt

from taggit.models import Tag

from bakerydemo.base.models import FooterText, People
from bakerydemo.blog.models import BlogPage, BlogPageTag, BlogPeopleRelationship
from bakerydemo.breads.models import BreadIngredient, BreadPage, BreadType, Country
from bakerydemo.locations.models import LocationOperatingHours

from . import data
from .base import BakeryTestCase


def _t(value):
    return value.strftime('%H:%M') if isinstance(value, dt.time) else value


class DataTests(BakeryTestCase):

    def test_L102_data_preserved(self):
        """keep.md:102 페이지 트리, 이미지, 문서, 스니펫(People, FooterText, Country, BreadType, BreadIngredient),
        태그의 건수와 내용이 같다."""
        from wagtail.contrib.forms.models import FormSubmission
        counts = {
            'pages': data.Page.objects.count(), 'images': data.Image.objects.count(),
            'documents': data.Document.objects.count(), 'collections': data.Collection.objects.count(),
            'people': People.objects.count(), 'footer_text': FooterText.objects.count(),
            'countries': Country.objects.count(), 'bread_types': BreadType.objects.count(),
            'bread_ingredients': BreadIngredient.objects.count(), 'tags': Tag.objects.count(),
            'blog_page_tags': BlogPageTag.objects.count(), 'blog_authors': BlogPeopleRelationship.objects.count(),
            'opening_hours': LocationOperatingHours.objects.count(), 'sites': data.Site.objects.count(),
            'form_submissions': FormSubmission.objects.count(), 'search_queries': data.Query.objects.count(),
        }
        self.same(*self.observe('counts', counts))
        tree = [[p.path, p.depth, p.url_path, p.title, p.live, p.show_in_menus, p.seo_title, p.search_description,
                 p.first_published_at, p.locale.language_code] for p in data.Page.objects.order_by('path')]
        self.same(*self.observe('page_tree', tree))
        images = [[i.pk, i.title, i.file.name, i.width, i.height, i.collection.name, i.focal_point_x,
                   i.focal_point_y, sorted(t.name for t in i.tags.all())] for i in data.Image.objects.order_by('pk')]
        self.same(*self.observe('images', images))
        collections = [[c.path, c.name] for c in data.Collection.objects.order_by('path')]
        self.same(*self.observe('collections', collections))
        snippets = {
            'people': [[p.first_name, p.last_name, p.job_title, p.image_id] for p in People.objects.order_by('pk')],
            'footer_text': [f.body for f in FooterText.objects.order_by('pk')],
            'countries': [c.title for c in Country.objects.order_by('pk')],
            'bread_types': [b.title for b in BreadType.objects.order_by('pk')],
            'bread_ingredients': [b.name for b in BreadIngredient.objects.order_by('pk')],
        }
        self.same(*self.observe('snippets', snippets))
        tags = {
            'tags': [[t.name, t.slug] for t in Tag.objects.order_by('pk')],
            'blog_posts': [[p.url_path, sorted(t.name for t in p.tags.all()),
                            [str(r.people) for r in p.blog_person_relationship.order_by('sort_order')], p.date_published]
                           for p in BlogPage.objects.order_by('pk')],
            'breads': [[b.url_path, str(b.origin), str(b.bread_type), sorted(i.name for i in b.ingredients.all())]
                       for b in BreadPage.objects.order_by('pk')],
            'hours': [[h.location.url_path, h.sort_order, h.day, _t(h.opening_time), _t(h.closing_time), h.closed]
                      for h in LocationOperatingHours.objects.order_by('location_id', 'sort_order')],
        }
        got, original = self.observe('relations', tags)
        self.same(got, original)
        self.original_has(len(original['tags']) == 13, '태그 13개')

    def test_L103_page_urls_unchanged(self):
        """keep.md:103 페이지 URL(url_path, slug)이 바뀌지 않는다 — 주소마다 화면이 열린다."""
        rows = []
        for page in data.Page.objects.order_by('path'):
            url = page.get_url()
            status = self.client.get(url).status_code if url else None
            rows.append([page.url_path, page.slug, url, status])
        got, original = self.observe('urls', rows)
        self.same(got, original)
        self.original_has(all(r[3] == 200 for r in original if r[2]), '모든 페이지 주소가 열린다')
