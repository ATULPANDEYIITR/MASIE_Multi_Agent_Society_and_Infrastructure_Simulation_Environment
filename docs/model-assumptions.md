# Model assumptions and interpretation

MASIE is an educational and exploratory simulation. Its metrics are outputs of explicit assumptions, not empirically calibrated forecasts or operational recommendations.

## Entities

- **Agent groups** represent aggregated populations or economic actors with population, service demand, priority, vulnerability, resilience, wellbeing and trust.
- **Infrastructure assets** provide one service and have capacity, reliability, health, resilience, recovery rate, per-tick failure probability, failure severity and optional dependencies.
- **Shocks** either reduce an asset's available capacity over an inclusive tick interval or increase demand for one service over that interval.
- **Interventions** modify demand, asset capacity or recovery over an inclusive tick interval.

## Indicators

- **Service level** is the fraction of modeled demand served during a tick.
- **Average wellbeing** is population-weighted and updated from each group's service satisfaction.
- **Average trust** is population-weighted and updated from each group's service satisfaction.
- **Service-specific availability** is served demand divided by demand for electricity, water, mobility or healthcare.

All reported proportions are bounded to [0, 1]. A value of 1 means all modeled demand was served, not that the real-world system is risk-free.

## Stochastic failure assumptions

Each asset is sampled independently on each tick using its configured Bernoulli failure probability. A sampled failure reduces asset health by the configured severity after adjustment for asset resilience. The stress scenario includes illustrative probabilities and severities for selected critical assets. These values are model-design assumptions, not empirical rates.

A seed makes a run repeatable within the same model version and compatible random-distribution implementation. Monte Carlo replications use consecutive seeds beginning at the requested base seed.

## Intervention assumptions

- **Conservation** reduces electricity demand by 12% and water demand by 8% during ticks 5-13.
- **Microgrid** increases modeled solar microgrid capacity by 65%, water-reserve capacity by 25%, and grid recovery multiplier by 75% during their configured windows.
- **Combined** applies both intervention groups.
- Interventions are deterministic and are applied only during their inclusive tick windows.

The interventions are stylized what-if assumptions. Their magnitudes do not represent measured outcomes or causal estimates.

## Simplifications

1. Agent groups are homogeneous aggregates; variation within a group is not represented.
2. Service demands are fixed per-capita values except during explicit demand-surge shocks or demand-reduction interventions.
3. Infrastructure capacity is pooled by service after dependency, reliability, shock and intervention adjustments. Geographic topology, travel time, storage physics and individual routing are not modeled.
4. Priority, vulnerability, resilience and wellbeing transitions are transparent heuristic parameters, not learned coefficients.
5. Failures are independent across assets and ticks; correlated failures and common-cause events are represented only through explicit scenario shocks.
6. Monetary costs, emissions, spatial routing, adaptive learning, policy optimization and causal inference are outside the current model boundary.

## Statistical interpretation

The CLI reports final-tick replication means, sample standard deviations and 5th/50th/95th percentiles. The Python analysis utility selects the final available tick for each replication before calculating these statistics. These ranges describe variation within the simulator's stated assumptions. They are not real-world confidence intervals, prediction intervals or calibrated risk estimates.

## Appropriate use

Use MASIE to compare internally consistent illustrative scenarios, inspect sensitivity to stated assumptions, quantify variation under the configured stochastic process, compare hypothetical interventions, teach agent-based modeling and prototype research hypotheses. Do not use outputs to direct emergency response, allocate real services, price assets or make public-safety decisions without independent data, calibration, validation and domain review.
