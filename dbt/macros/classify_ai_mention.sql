{% macro classify_ai_mention(title_expr, description_expr) -%}
    (
        lower(concat(coalesce({{ title_expr }}, ''), ' ', coalesce({{ description_expr }}, '')))
        rlike '\\b(artificial intelligence|generative ai|gen ?ai|llm|llms|large language model|machine learning|deep learning|agentic|rag|retrieval[- ]augmented|pytorch|tensorflow|langchain|langgraph|openai|anthropic|claude|bedrock|vertex ai|foundation model|nlp|natural language processing|computer vision|mlops)\\b'
        or lower(coalesce({{ title_expr }}, '')) rlike '\\b(ai|ml)\\b'
    )
{%- endmacro %}
