{% macro normalize_city(location_expr) -%}
    case
        when lower(coalesce({{ location_expr }}, '')) rlike 'tel[ -]?aviv|\\btlv\\b|azrieli' then 'Tel Aviv'
        when lower(coalesce({{ location_expr }}, '')) rlike 'herzliya' then 'Herzliya'
        when lower(coalesce({{ location_expr }}, '')) rlike 'haifa|matam' then 'Haifa'
        when lower(coalesce({{ location_expr }}, '')) rlike 'jerusalem' then 'Jerusalem'
        when lower(coalesce({{ location_expr }}, '')) rlike 'netanya' then 'Netanya'
        when lower(coalesce({{ location_expr }}, '')) rlike 'ra''?anana' then 'Raanana'
        when lower(coalesce({{ location_expr }}, '')) rlike 'be''?er[ -]?sheva' then 'Beer Sheva'
        when lower(coalesce({{ location_expr }}, '')) rlike 'petah[ -]?tikva' then 'Petah Tikva'
        when lower(coalesce({{ location_expr }}, '')) rlike 'ramat[ -]?gan' then 'Ramat Gan'
        when lower(coalesce({{ location_expr }}, '')) rlike 'rehovot' then 'Rehovot'
        when lower(coalesce({{ location_expr }}, '')) rlike 'yokneam' then 'Yokneam'
        when lower(coalesce({{ location_expr }}, '')) rlike 'kfar[ -]?saba' then 'Kfar Saba'
        when lower(coalesce({{ location_expr }}, '')) rlike 'hod[ -]?hasharon' then 'Hod Hasharon'
        when lower(coalesce({{ location_expr }}, '')) rlike 'remote' then 'Remote - Israel'
        when lower(coalesce({{ location_expr }}, '')) rlike 'israel' then 'Israel (Unspecified City)'
        else 'Other Israel'
    end
{%- endmacro %}
