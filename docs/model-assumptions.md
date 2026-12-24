# Model assumptions and interpretation

MASIE is an educational and exploratory simulation. Its metrics are outputs of the stated assumptions, not empirically calibrated forecasts or operational recommendations.

## Entities

- **Agent groups** represent aggregated populations or economic actors. They have population, service demand, priority, vulnerability, resilience, wellbeing and trust attributes.
- **Infrastructure assets** provide one service and have capacity, reliability, health, resilience, recovery rate and optional dependencies on other assets.
- **Shocks** either reduce an asset's available capacity over a specified inclusive tick interval or increase demand for one service over that interval.

## Indicators

- **Service level** is the fraction of modeled demand served during a tick.
- **Average wellbeing** is population-weighted and updated from each group's service satisfaction.
- **Average trust** is population-weighted and updated from each group's service satisfaction.
- **Service-specific availability** is served demand divided by demand for electricity, water, mobility or healthcare.

All reported proportions are bounded to the interval [0, 1]. A value of 1 means all modeled demand was served, not that the real-world system is risk-free.

## Simplifications

1. Agent groups are homogeneous aggregates; variation within a group is not represented.
2. Service demands are fixed per-capita values except during explicit demand-surge shocks.
3. Infrastructure capacity is pooled by service after dependency and reliability adjustments. Geographic topology, travel time, storage physics and individual routing are not modeled.
4. Priority, vulnerability, resilience and wellbeing transitions are transparent heuristic parameters, not learned coefficients.
5. Shocks are deterministic and predeclared. There is no stochastic failure process or external data ingestion.
6. Monetary costs, emissions, policy optimization and causal inference are outside the current model boundary.

## Appropriate use

Use MASIE to compare internally consistent toy scenarios, inspect sensitivity to stated assumptions, teach agent-based modeling and prototype hypotheses. Do not use its outputs to direct emergency response, allocate real services, price assets, or make public-safety decisions without independent validation, calibration and domain review.
