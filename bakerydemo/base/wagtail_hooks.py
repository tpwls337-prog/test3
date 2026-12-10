from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from bakerydemo.breads.models import Country, BreadIngredient, BreadType
from bakerydemo.base.models import People, FooterText

'''
The admin menus "Bread Categories" and "Bakery Misc" were built with
wagtail.contrib.modeladmin, which was removed in Wagtail 6.0. They are now
snippet viewsets grouped the same way. The models are no longer decorated with
@register_snippet; registering the groups below registers them as snippets.
'''


class BreadIngredientViewSet(SnippetViewSet):
    model = BreadIngredient
    search_fields = ('name', )


class BreadTypeViewSet(SnippetViewSet):
    model = BreadType
    search_fields = ('title', )


class BreadCountryViewSet(SnippetViewSet):
    model = Country
    search_fields = ('title', )


class BreadViewSetGroup(SnippetViewSetGroup):
    menu_label = 'Bread Categories'
    menu_icon = 'suitcase'
    menu_order = 200  # will put in 3rd place (000 being 1st, 100 2nd)
    items = (BreadIngredientViewSet, BreadTypeViewSet, BreadCountryViewSet)


class PeopleViewSet(SnippetViewSet):
    model = People
    menu_label = 'People'
    icon = 'group'
    list_display = ('first_name', 'last_name', 'job_title', 'thumb_image')
    list_filter = ('job_title', )
    search_fields = ('first_name', 'last_name', 'job_title')


class FooterTextViewSet(SnippetViewSet):
    model = FooterText
    search_fields = ('body',)


class BakeryViewSetGroup(SnippetViewSetGroup):
    menu_label = 'Bakery Misc'
    menu_icon = 'utensils'
    menu_order = 300  # will put in 4th place (000 being 1st, 100 2nd)
    items = (PeopleViewSet, FooterTextViewSet)


register_snippet(BreadViewSetGroup)
register_snippet(BakeryViewSetGroup)
