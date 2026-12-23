{% macro strip_html(column_name) -%}
    trim(
        regexp_replace(
            regexp_replace(
                regexp_replace(coalesce({{ column_name }}, ''), '<[^>]+>', ' '),
                '&nbsp;|&amp;|&lt;|&gt;|&#39;|&quot;',
                ' '
            ),
            '\\s+',
            ' '
        )
    )
{%- endmacro %}
