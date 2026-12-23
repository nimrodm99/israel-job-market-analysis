{% macro extract_seniority(title_expr) -%}
    case
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(vp|vice president|svp|evp|chief|cxo)\\b' then 'VP'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(director|head of)\\b' then 'Director'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(manager|mgr)\\b' then 'Manager'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(team lead|tech lead|group lead|engineering lead|lead)\\b' then 'Lead'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(principal|distinguished|fellow)\\b' then 'Principal'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(staff)\\b' then 'Staff'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(senior|sr\\.?|experienced)\\b' then 'Senior'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(mid[- ]?level|intermediate|ii)\\b' then 'Mid'
        when lower(coalesce({{ title_expr }}, '')) rlike '\\b(junior|jr\\.?|entry[- ]?level|graduate|intern|student|associate)\\b' then 'Junior'
        else 'Unknown'
    end
{%- endmacro %}
