{#
  Generic test: fail when the share of rows matching `condition` exceeds
  `max_rate`. Real-world data is never 100% clean; this test catches the
  day a source breaks, not the background level of noise.

  Usage in a .yml file:
    data_tests:
      - max_failure_rate:
          condition: "dq_invalid_zip"
          max_rate: 0.05
#}
{% test max_failure_rate(model, condition, max_rate) %}

with stats as (
    select
        count(*) filter (where {{ condition }}) as failing,
        count(*)                                as total
    from {{ model }}
)

select failing, total, failing::double / nullif(total, 0) as failure_rate
from stats
where failing::double / nullif(total, 0) > {{ max_rate }}

{% endtest %}
