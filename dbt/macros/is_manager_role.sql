{% macro is_manager_role(title_expr) -%}
    (
        lower(coalesce({{ title_expr }}, ''))
        rlike '\\b(vp|vice president|svp|evp|chief|cxo|director|head of|manager|mgr|team lead|group lead|engineering lead|general manager)\\b'
        and not lower(coalesce({{ title_expr }}, ''))
        rlike '\\b(product manager|project manager|program manager|account manager|customer success manager|renewal manager|renewals manager|marketing manager|community manager|office manager|operations manager|deal desk manager)\\b'
    )
{%- endmacro %}
