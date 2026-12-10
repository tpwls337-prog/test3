import json
import os
import tempfile

from django.conf import settings
from django.core.files.storage import default_storage, FileSystemStorage
from django.core.management.base import BaseCommand
from django.core.management import call_command

from wagtail.models import Locale, Page, Site


# Wagtail 5.0 moved search queries from wagtailsearch to the search_promotions contrib app.
MOVED_MODELS = {
    'wagtailsearch.query': 'wagtailsearchpromotions.query',
    'wagtailsearch.querydailyhits': 'wagtailsearchpromotions.querydailyhits',
}
# Wagtail 5.1 replaced GroupPagePermission.permission_type with a Permission foreign key.
PAGE_PERMISSION_CODENAMES = {
    'add': 'add_page', 'edit': 'change_page', 'publish': 'publish_page',
    'bulk_delete': 'bulk_delete_page', 'lock': 'lock_page', 'unlock': 'unlock_page',
}


def adapt_fixture(records, default_locale_id):
    """Return the 2.16 fixture records rewritten for the current Wagtail schema."""
    adapted = []
    for record in records:
        record = dict(record, fields=dict(record['fields']))
        record['model'] = MOVED_MODELS.get(record['model'], record['model'])
        fields = record['fields']
        if record['model'] == 'wagtailcore.page' and fields.get('locale') is None:
            # Pages in the fixture have no locale; Wagtail 2.16 filled in the default one.
            fields['locale'] = default_locale_id
        if record['model'] == 'wagtailcore.grouppagepermission' and 'permission_type' in fields:
            codename = PAGE_PERMISSION_CODENAMES[fields.pop('permission_type')]
            fields['permission'] = [codename, 'wagtailcore', 'page']
        if record['model'] == 'wagtailforms.formsubmission' and isinstance(fields.get('form_data'), str):
            # form_data became a JSONField in Wagtail 3.0
            fields['form_data'] = json.loads(fields['form_data'])
        adapted.append(record)
    return adapted


class Command(BaseCommand):
    def _copy_files(self, local_storage, path):
        """
        Recursively copy files from local_storage to default_storage. Used
        to automatically bootstrap the media directory (both locally and on
        cloud providers) with the images linked from the initial data (and
        included in MEDIA_ROOT).
        """
        directories, file_names = local_storage.listdir(path)
        for directory in directories:
            self._copy_files(local_storage, path + directory + '/')
        for file_name in file_names:
            with local_storage.open(path + file_name) as file_:
                default_storage.save(path + file_name, file_)

    def handle(self, **options):
        fixtures_dir = os.path.join(settings.PROJECT_DIR, 'base', 'fixtures')
        fixture_file = os.path.join(fixtures_dir, 'bakerydemo.json')

        print("Copying media files to configured storage...")
        local_storage = FileSystemStorage(os.path.join(fixtures_dir, 'media'))
        self._copy_files(local_storage, '')  # file storage paths are relative

        # Wagtail creates default Site and Page instances during install, but we already have
        # them in the data load. Remove the auto-generated ones.
        if Site.objects.filter(hostname='localhost').exists():
            Site.objects.get(hostname='localhost').delete()
        if Page.objects.filter(title='Welcome to your new Wagtail site!').exists():
            Page.objects.get(title='Welcome to your new Wagtail site!').delete()

        # The fixture was dumped with Wagtail 2.16. Adapt its records to the current schema in
        # memory (the fixture file itself is kept as it is) and load the adapted copy.
        with open(fixture_file, encoding='utf-8') as f:
            records = adapt_fixture(json.load(f), Locale.get_default().pk)
        with tempfile.TemporaryDirectory() as tmp:
            adapted_file = os.path.join(tmp, 'bakerydemo.json')
            with open(adapted_file, 'w', encoding='utf-8') as f:
                json.dump(records, f)
            call_command('loaddata', adapted_file, verbosity=0)
        call_command('update_index', verbosity=0)

        print("Awesome. Your data is loaded! The bakery's doors are almost ready to open...")
