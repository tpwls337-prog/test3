"""Keep recorded search queries when upgrading straight from Wagtail 2.x.

Wagtail 5.0 moved Query / QueryDailyHits from wagtailsearch to wagtail.contrib.search_promotions and
copied the rows in wagtailsearchpromotions.0004_copy_queries. Since Wagtail 6.0 that migration is a
no-op, and wagtailsearch.0008 drops the old tables, so a database that skips Wagtail 5 loses its
search queries. This migration copies them while both tables exist.
"""
from django.db import migrations


def copy_search_queries(apps, schema_editor):
    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    if not {'wagtailsearch_query', 'wagtailsearchpromotions_query'} <= tables:
        return
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        cursor.execute(
            'INSERT INTO {new} ({id}, {qs}) SELECT {id}, {qs} FROM {old} '
            'WHERE {id} NOT IN (SELECT {id} FROM {new})'.format(
                new=quote('wagtailsearchpromotions_query'), old=quote('wagtailsearch_query'),
                id=quote('id'), qs=quote('query_string')))
        if {'wagtailsearch_querydailyhits', 'wagtailsearchpromotions_querydailyhits'} <= tables:
            cursor.execute(
                'INSERT INTO {new} ({id}, {date}, {hits}, {query}) SELECT {id}, {date}, {hits}, {query} '
                'FROM {old} WHERE {id} NOT IN (SELECT {id} FROM {new})'.format(
                    new=quote('wagtailsearchpromotions_querydailyhits'),
                    old=quote('wagtailsearch_querydailyhits'),
                    id=quote('id'), date=quote('date'), hits=quote('hits'), query=quote('query_id')))


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0007_alter_formfield_choices_and_more'),
        ('wagtailsearch', '0007_delete_editorspick'),
        ('wagtailsearchpromotions', '0003_query_querydailyhits'),
    ]

    run_before = [
        ('wagtailsearch', '0008_remove_query_and_querydailyhits_models'),
        ('wagtailsearchpromotions', '0004_copy_queries'),
    ]

    operations = [
        migrations.RunPython(copy_search_queries, migrations.RunPython.noop),
    ]
