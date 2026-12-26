#include "masie/simulation.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <numeric>
#include <stdexcept>
#include <unordered_set>
#include <utility>

namespace masie {
namespace {

constexpr double epsilon = 1e-9;

bool finite(double value) {
    return std::isfinite(value);
}

double clamp_unit(double value) {
    return std::clamp(value, 0.0, 1.0);
}

std::size_t index_of(Service service) {
    return static_cast<std::size_t>(service);
}

bool valid_service(Service service) {
    return std::find(all_services().begin(), all_services().end(), service) != all_services().end();
}

void validate_unit_interval(double value, const std::string& field, const std::string& owner) {
    if (!finite(value) || value < 0.0 || value > 1.0) {
        throw std::invalid_argument(owner + ": " + field + " must be between 0 and 1");
    }
}

std::vector<double> allocate_weighted_fairly(const std::vector<double>& demands,
                                             const std::vector<double>& weights,
                                             double capacity) {
    std::vector<double> allocations(demands.size(), 0.0);
    std::vector<std::size_t> active;
    active.reserve(demands.size());
    for (std::size_t i = 0; i < demands.size(); ++i) {
        if (demands[i] > epsilon) {
            active.push_back(i);
        }
    }

    double remaining = std::max(0.0, capacity);
    while (!active.empty() && remaining > epsilon) {
        double maximum_weight = 0.0;
        for (const auto i : active) {
            maximum_weight = std::max(maximum_weight, weights[i]);
        }
        if (maximum_weight <= 0.0) {
            break;
        }
        double total_weight = 0.0;
        for (const auto i : active) {
            total_weight += weights[i] / maximum_weight;
        }
        if (total_weight <= epsilon) {
            break;
        }
        const double available_at_start = remaining;

        std::vector<std::size_t> still_active;
        still_active.reserve(active.size());
        bool capped_group_found = false;
        for (const auto i : active) {
            const double unmet = std::max(0.0, demands[i] - allocations[i]);
            const double proposed = available_at_start * (weights[i] / maximum_weight) / total_weight;
            if (proposed + epsilon >= unmet) {
                allocations[i] += unmet;
                remaining = std::max(0.0, remaining - unmet);
                capped_group_found = true;
            } else {
                still_active.push_back(i);
            }
        }

        if (!capped_group_found) {
            for (const auto i : active) {
                const double unmet = std::max(0.0, demands[i] - allocations[i]);
                const double share = available_at_start * (weights[i] / maximum_weight) / total_weight;
                allocations[i] += std::min(unmet, share);
            }
            break;
        }
        active = std::move(still_active);
    }
    return allocations;
}

Scenario baseline_scenario() {
    Scenario scenario;
    scenario.name = "baseline";
    scenario.description = "A balanced mid-sized region with households, commerce, industry, public services and essential infrastructure.";

    scenario.agents = {
        {"households", "Households", 12000.0, 1.0, 0.35, 0.65, 0.72, 0.68,
         {{Service::Electricity, 0.90}, {Service::Water, 1.20}, {Service::Mobility, 0.30}, {Service::Healthcare, 0.08}}},
        {"vulnerable", "High-vulnerability communities", 3500.0, 1.8, 0.90, 0.35, 0.62, 0.55,
         {{Service::Electricity, 0.70}, {Service::Water, 1.10}, {Service::Mobility, 0.30}, {Service::Healthcare, 0.12}}},
        {"commerce", "Local commerce", 1800.0, 1.1, 0.25, 0.60, 0.76, 0.70,
         {{Service::Electricity, 1.40}, {Service::Water, 1.20}, {Service::Mobility, 1.50}, {Service::Healthcare, 0.20}}},
        {"industry", "Light industry", 700.0, 1.0, 0.20, 0.55, 0.74, 0.67,
         {{Service::Electricity, 3.20}, {Service::Water, 4.00}, {Service::Mobility, 0.80}, {Service::Healthcare, 0.15}}},
        {"public-services", "Public services", 600.0, 2.0, 0.45, 0.80, 0.82, 0.77,
         {{Service::Electricity, 1.10}, {Service::Water, 1.50}, {Service::Mobility, 0.30}, {Service::Healthcare, 0.30}}}
    };

    scenario.assets = {
        {"power-grid", Service::Electricity, 14000.0, 0.98, 0.72, 0.08, 1.0, {}},
        {"solar-microgrid", Service::Electricity, 2500.0, 0.94, 0.88, 0.12, 1.0, {}},
        {"water-treatment", Service::Water, 22000.0, 0.97, 0.66, 0.07, 1.0, {"power-grid"}},
        {"water-reserve", Service::Water, 2500.0, 0.93, 0.90, 0.13, 1.0, {}},
        {"mobility-network", Service::Mobility, 7000.0, 0.95, 0.62, 0.08, 1.0, {"power-grid"}},
        {"public-transit", Service::Mobility, 1000.0, 0.96, 0.82, 0.12, 1.0, {"power-grid"}},
        {"healthcare-network", Service::Healthcare, 2000.0, 0.97, 0.78, 0.10, 1.0, {"power-grid", "water-treatment"}},
        {"clinic-reserve", Service::Healthcare, 350.0, 0.94, 0.91, 0.15, 1.0, {}}
    };
    return scenario;
}

}  // namespace

const std::array<Service, service_count>& all_services() {
    static const std::array<Service, service_count> services{
        Service::Electricity, Service::Water, Service::Mobility, Service::Healthcare
    };
    return services;
}

std::string to_string(Service service) {
    switch (service) {
        case Service::Electricity: return "electricity";
        case Service::Water: return "water";
        case Service::Mobility: return "mobility";
        case Service::Healthcare: return "healthcare";
    }
    throw std::invalid_argument("Unknown service value");
}

Service service_from_string(const std::string& value) {
    for (const auto service : all_services()) {
        if (to_string(service) == value) {
            return service;
        }
    }
    throw std::invalid_argument("Unknown service '" + value + "'");
}

std::vector<std::string> ScenarioFactory::available() {
    return {"baseline", "growth", "stress", "recovery"};
}

Scenario ScenarioFactory::create(const std::string& name) {
    Scenario scenario = baseline_scenario();
    if (name == "baseline") {
        return scenario;
    }
    if (name == "growth") {
        scenario.name = name;
        scenario.description = "A regional growth scenario with rising population and service demand against unchanged infrastructure capacity.";
        for (auto& agent : scenario.agents) {
            agent.population *= 1.18;
        }
        return scenario;
    }
    if (name == "stress") {
        scenario.name = name;
        scenario.description = "A compound disruption with electricity and water outages plus a temporary electricity demand surge.";
        scenario.shocks = {
            {"grid-disruption", ShockType::CapacityReduction, "power-grid", 5, 12, 0.48},
            {"water-disruption", ShockType::CapacityReduction, "water-treatment", 7, 13, 0.32},
            {"electricity-demand-surge", ShockType::DemandSurge, "electricity", 6, 10, 0.18}
        };
        for (auto& asset : scenario.assets) {
            if (asset.id == "power-grid") {
                asset.failure_probability = 0.035;
                asset.failure_severity = 0.32;
            } else if (asset.id == "water-treatment") {
                asset.failure_probability = 0.025;
                asset.failure_severity = 0.28;
            } else if (asset.id == "mobility-network") {
                asset.failure_probability = 0.015;
                asset.failure_severity = 0.22;
            }
        }
        return scenario;
    }
    if (name == "recovery") {
        scenario.name = name;
        scenario.description = "A mobility outage followed by resilient asset recovery and service restoration.";
        scenario.shocks = {
            {"mobility-disruption", ShockType::CapacityReduction, "mobility-network", 3, 8, 0.62},
            {"transit-disruption", ShockType::CapacityReduction, "public-transit", 3, 6, 0.35}
        };
        return scenario;
    }
    throw std::invalid_argument("Unknown scenario '" + name + "'. Available scenarios: baseline, growth, stress, recovery");
}

Scenario ScenarioFactory::with_policy(Scenario scenario, const std::string& policy) {
    if (policy == "none") {
        return scenario;
    }
    if (policy != "conservation" && policy != "microgrid" && policy != "combined") {
        throw std::invalid_argument("Unknown policy '" + policy + "'. Available policies: none, conservation, microgrid, combined");
    }

    if (policy == "conservation" || policy == "combined") {
        scenario.interventions.push_back(
            {"electricity-conservation", InterventionType::DemandReduction, "electricity", 5, 13, 0.12});
        scenario.interventions.push_back(
            {"water-conservation", InterventionType::DemandReduction, "water", 5, 13, 0.08});
    }
    if (policy == "microgrid" || policy == "combined") {
        scenario.interventions.push_back(
            {"solar-capacity-reserve", InterventionType::CapacityBoost, "solar-microgrid", 5, 12, 0.65});
        scenario.interventions.push_back(
            {"water-reserve-capacity", InterventionType::CapacityBoost, "water-reserve", 7, 13, 0.25});
        scenario.interventions.push_back(
            {"grid-restoration-team", InterventionType::RecoveryBoost, "power-grid", 5, 12, 0.75});
    }
    return scenario;
}

Simulation::Simulation(Scenario scenario, std::uint64_t seed)
    : scenario_(std::move(scenario)), seed_(seed), random_engine_(seed) {
    validate_and_index();
    reset();
}

void Simulation::validate_and_index() {
    if (scenario_.name.empty()) {
        throw std::invalid_argument("Scenario name cannot be empty");
    }
    if (scenario_.agents.empty()) {
        throw std::invalid_argument("Scenario must contain at least one agent group");
    }
    if (scenario_.assets.empty()) {
        throw std::invalid_argument("Scenario must contain at least one infrastructure asset");
    }

    std::unordered_set<std::string> agent_ids;
    std::array<double, service_count> aggregate_demand{};
    std::array<double, service_count> aggregate_capacity{};
    double aggregate_population = 0.0;
    for (const auto& agent : scenario_.agents) {
        if (agent.id.empty() || !agent_ids.insert(agent.id).second) {
            throw std::invalid_argument("Agent identifiers must be non-empty and unique");
        }
        if (agent.name.empty()) {
            throw std::invalid_argument("Agent '" + agent.id + "' must have a name");
        }
        if (!finite(agent.population) || agent.population <= 0.0) {
            throw std::invalid_argument("Agent '" + agent.id + "' population must be finite and greater than zero");
        }
        aggregate_population += agent.population;
        if (!finite(aggregate_population)) {
            throw std::invalid_argument("Aggregate population must remain finite");
        }
        if (!finite(agent.priority) || agent.priority <= 0.0) {
            throw std::invalid_argument("Agent '" + agent.id + "' priority must be finite and greater than zero");
        }
        const double allocation_weight = agent.priority * (1.0 + agent.vulnerability) *
                                         (1.0 + 0.5 * (1.0 - agent.resilience));
        if (!finite(allocation_weight) || allocation_weight <= 0.0) {
            throw std::invalid_argument("Agent '" + agent.id + "' produces an invalid allocation weight");
        }
        validate_unit_interval(agent.vulnerability, "vulnerability", agent.id);
        validate_unit_interval(agent.resilience, "resilience", agent.id);
        validate_unit_interval(agent.wellbeing, "wellbeing", agent.id);
        validate_unit_interval(agent.trust, "trust", agent.id);
        if (agent.per_capita_demand.empty()) {
            throw std::invalid_argument("Agent '" + agent.id + "' must define demand for at least one service");
        }
        double group_demand_total = 0.0;
        for (const auto& demand : agent.per_capita_demand) {
            if (!valid_service(demand.first)) {
                throw std::invalid_argument("Agent '" + agent.id + "' references an unknown service value");
            }
            if (!finite(demand.second) || demand.second < 0.0) {
                throw std::invalid_argument("Agent '" + agent.id + "' has an invalid per-capita demand");
            }
            const double amount = agent.population * demand.second;
            if (!finite(amount)) {
                throw std::invalid_argument("Agent '" + agent.id + "' produces non-finite aggregate demand");
            }
            group_demand_total += amount;
            const auto service_index = index_of(demand.first);
            aggregate_demand[service_index] += amount;
            if (!finite(group_demand_total) || !finite(aggregate_demand[service_index])) {
                throw std::invalid_argument("Scenario aggregate demand must remain finite");
            }
        }
    }

    asset_index_.clear();
    for (std::size_t i = 0; i < scenario_.assets.size(); ++i) {
        const auto& asset = scenario_.assets[i];
        if (asset.id.empty() || !asset_index_.emplace(asset.id, i).second) {
            throw std::invalid_argument("Infrastructure identifiers must be non-empty and unique");
        }
        if (!valid_service(asset.service)) {
            throw std::invalid_argument("Asset '" + asset.id + "' references an unknown service value");
        }
        if (!finite(asset.capacity) || asset.capacity <= 0.0) {
            throw std::invalid_argument("Asset '" + asset.id + "' capacity must be finite and greater than zero");
        }
        validate_unit_interval(asset.reliability, "reliability", asset.id);
        validate_unit_interval(asset.resilience, "resilience", asset.id);
        validate_unit_interval(asset.recovery_rate, "recovery_rate", asset.id);
        validate_unit_interval(asset.health, "health", asset.id);
        validate_unit_interval(asset.failure_probability, "failure_probability", asset.id);
        validate_unit_interval(asset.failure_severity, "failure_severity", asset.id);
        const auto service_index = index_of(asset.service);
        aggregate_capacity[service_index] += asset.capacity;
        if (!finite(aggregate_capacity[service_index])) {
            throw std::invalid_argument("Aggregate infrastructure capacity must remain finite");
        }
    }

    std::unordered_set<std::string> shock_ids;
    for (const auto& shock : scenario_.shocks) {
        if (shock.id.empty() || !shock_ids.insert(shock.id).second) {
            throw std::invalid_argument("Shock identifiers must be non-empty and unique");
        }
        if (shock.type != ShockType::CapacityReduction && shock.type != ShockType::DemandSurge) {
            throw std::invalid_argument("Shock '" + shock.id + "' has an unknown shock type");
        }
        if (shock.start_tick == 0 || shock.end_tick < shock.start_tick) {
            throw std::invalid_argument("Shock '" + shock.id + "' must have a valid 1-based tick interval");
        }
        if (!finite(shock.intensity) || shock.intensity < 0.0) {
            throw std::invalid_argument("Shock '" + shock.id + "' intensity must be finite and non-negative");
        }
        if (shock.type == ShockType::CapacityReduction) {
            if (asset_index_.find(shock.target_id) == asset_index_.end()) {
                throw std::invalid_argument("Shock '" + shock.id + "' references unknown asset '" + shock.target_id + "'");
            }
            if (shock.intensity > 1.0) {
                throw std::invalid_argument("Capacity reduction intensity must be between 0 and 1");
            }
        } else {
            (void)service_from_string(shock.target_id);
            if (shock.intensity > 10.0) {
                throw std::invalid_argument("Demand surge intensity cannot exceed 10.0 (1000 percent)");
            }
        }
    }

    std::unordered_set<std::string> intervention_ids;
    for (const auto& intervention : scenario_.interventions) {
        if (intervention.id.empty() || !intervention_ids.insert(intervention.id).second) {
            throw std::invalid_argument("Intervention identifiers must be non-empty and unique");
        }
        if (intervention.type != InterventionType::DemandReduction &&
            intervention.type != InterventionType::CapacityBoost &&
            intervention.type != InterventionType::RecoveryBoost) {
            throw std::invalid_argument("Intervention '" + intervention.id + "' has an unknown intervention type");
        }
        if (intervention.start_tick == 0 || intervention.end_tick < intervention.start_tick) {
            throw std::invalid_argument("Intervention '" + intervention.id + "' must have a valid 1-based tick interval");
        }
        if (!finite(intervention.intensity) || intervention.intensity <= 0.0) {
            throw std::invalid_argument("Intervention '" + intervention.id + "' intensity must be finite and greater than zero");
        }
        if (intervention.type == InterventionType::DemandReduction) {
            (void)service_from_string(intervention.target_id);
            if (intervention.intensity > 1.0) {
                throw std::invalid_argument("Demand reduction intensity must be between 0 and 1");
            }
        } else {
            if (asset_index_.find(intervention.target_id) == asset_index_.end()) {
                throw std::invalid_argument("Intervention '" + intervention.id + "' references unknown asset '" + intervention.target_id + "'");
            }
            if (intervention.intensity > 5.0) {
                throw std::invalid_argument("Asset intervention intensity cannot exceed 5.0");
            }
        }
    }

    asset_order_.clear();
    std::vector<unsigned char> state(scenario_.assets.size(), 0);
    std::function<void(std::size_t)> visit = [&](std::size_t index) {
        if (state[index] == 1) {
            throw std::invalid_argument("Infrastructure dependencies contain a cycle at asset '" + scenario_.assets[index].id + "'");
        }
        if (state[index] == 2) {
            return;
        }
        state[index] = 1;
        std::unordered_set<std::string> dependency_ids;
        for (const auto& dependency : scenario_.assets[index].depends_on) {
            if (!dependency_ids.insert(dependency).second) {
                throw std::invalid_argument("Asset '" + scenario_.assets[index].id +
                                            "' contains duplicate dependency '" + dependency + "'");
            }
            const auto found = asset_index_.find(dependency);
            if (found == asset_index_.end()) {
                throw std::invalid_argument("Asset '" + scenario_.assets[index].id + "' references unknown dependency '" + dependency + "'");
            }
            if (found->second == index) {
                throw std::invalid_argument("Asset '" + dependency + "' cannot depend on itself");
            }
            visit(found->second);
        }
        state[index] = 2;
        asset_order_.push_back(index);
    };
    for (std::size_t i = 0; i < scenario_.assets.size(); ++i) {
        visit(i);
    }
}

void Simulation::reset() {
    agents_ = scenario_.agents;
    assets_ = scenario_.assets;
    random_engine_.seed(seed_);
}

std::vector<TickMetric> Simulation::run(std::size_t ticks) {
    if (ticks == 0 || ticks > 10000) {
        throw std::invalid_argument("Tick count must be between 1 and 10000");
    }
    reset();
    std::vector<TickMetric> metrics;
    metrics.reserve(ticks);
    for (std::size_t tick = 1; tick <= ticks; ++tick) {
        metrics.push_back(advance(tick));
    }
    return metrics;
}

TickMetric Simulation::advance(std::size_t tick) {
    for (auto& asset : assets_) {
        double recovery_multiplier = 1.0;
        for (const auto& intervention : scenario_.interventions) {
            if (intervention.type == InterventionType::RecoveryBoost && intervention.target_id == asset.id &&
                tick >= intervention.start_tick && tick <= intervention.end_tick) {
                recovery_multiplier *= (1.0 + intervention.intensity);
            }
        }
        if (!finite(recovery_multiplier)) {
            throw std::overflow_error("Recovery modifiers overflow for asset '" + asset.id + "'");
        }
        const double recovery = asset.recovery_rate * recovery_multiplier *
            (0.25 + 0.75 * asset.resilience) * (1.0 - asset.health);
        const double recovered_health = asset.health + recovery;
        if (!finite(recovery) || !finite(recovered_health)) {
            throw std::overflow_error("Recovery calculation overflow for asset '" + asset.id + "'");
        }
        asset.health = clamp_unit(recovered_health);
        for (const auto& shock : scenario_.shocks) {
            if (shock.type == ShockType::CapacityReduction && shock.target_id == asset.id && shock.start_tick == tick) {
                const double damage = shock.intensity * (1.0 - 0.5 * asset.resilience);
                asset.health = clamp_unit(asset.health * (1.0 - damage));
            }
        }
        std::bernoulli_distribution failure_event(asset.failure_probability);
        if (failure_event(random_engine_)) {
            const double random_damage = asset.failure_severity * (1.0 - 0.5 * asset.resilience);
            asset.health = clamp_unit(asset.health * (1.0 - random_damage));
        }
    }

    std::array<double, service_count> service_capacity{};
    std::vector<double> asset_factors(assets_.size(), 1.0);
    for (const auto index : asset_order_) {
        const auto& asset = assets_[index];
        double dependency_factor = 1.0;
        for (const auto& dependency : asset.depends_on) {
            dependency_factor *= asset_factors[asset_index_.at(dependency)];
        }
        double shock_factor = 1.0;
        for (const auto& shock : scenario_.shocks) {
            if (shock.type == ShockType::CapacityReduction && shock.target_id == asset.id &&
                tick >= shock.start_tick && tick <= shock.end_tick) {
                shock_factor *= (1.0 - shock.intensity);
            }
        }
        const double factor = clamp_unit(asset.health * asset.reliability * dependency_factor * shock_factor);
        double capacity_multiplier = 1.0;
        for (const auto& intervention : scenario_.interventions) {
            if (intervention.type == InterventionType::CapacityBoost && intervention.target_id == asset.id &&
                tick >= intervention.start_tick && tick <= intervention.end_tick) {
                capacity_multiplier *= (1.0 + intervention.intensity);
                if (!finite(capacity_multiplier)) {
                    throw std::overflow_error("Capacity modifiers overflow for asset '" + asset.id + "'");
                }
            }
        }
        const double contribution = asset.capacity * factor * capacity_multiplier;
        const auto service_index = index_of(asset.service);
        const double updated_capacity = service_capacity[service_index] + contribution;
        if (!finite(contribution) || !finite(updated_capacity)) {
            throw std::overflow_error("Available service capacity overflow for asset '" + asset.id + "'");
        }
        asset_factors[index] = factor;
        service_capacity[service_index] = updated_capacity;
    }

    std::array<double, service_count> demand_multipliers{};
    demand_multipliers.fill(1.0);
    for (const auto& shock : scenario_.shocks) {
        if (shock.type == ShockType::DemandSurge && tick >= shock.start_tick && tick <= shock.end_tick) {
            const auto service_index = index_of(service_from_string(shock.target_id));
            demand_multipliers[service_index] *= (1.0 + shock.intensity);
            if (!finite(demand_multipliers[service_index])) {
                throw std::overflow_error("Demand surge modifiers overflow for service '" +
                                          shock.target_id + "'");
            }
        }
    }
    for (const auto& intervention : scenario_.interventions) {
        if (intervention.type == InterventionType::DemandReduction &&
            tick >= intervention.start_tick && tick <= intervention.end_tick) {
            const auto service_index = index_of(service_from_string(intervention.target_id));
            demand_multipliers[service_index] *= (1.0 - intervention.intensity);
        }
    }

    std::array<double, service_count> service_demand{};
    std::array<double, service_count> service_served{};
    std::vector<std::array<double, service_count>> group_demands(agents_.size());
    std::vector<std::array<double, service_count>> group_served(agents_.size());
    std::vector<double> weights(agents_.size(), 0.0);
    for (std::size_t group_index = 0; group_index < agents_.size(); ++group_index) {
        const auto& agent = agents_[group_index];
        weights[group_index] = agent.priority * (1.0 + agent.vulnerability) * (1.0 + 0.5 * (1.0 - agent.resilience));
        for (const auto& demand : agent.per_capita_demand) {
            const auto service_index = index_of(demand.first);
            const double amount = agent.population * demand.second * demand_multipliers[service_index];
            const double updated_demand = service_demand[service_index] + amount;
            if (!finite(amount) || !finite(updated_demand)) {
                throw std::overflow_error("Runtime demand overflow for service '" + to_string(demand.first) + "'");
            }
            group_demands[group_index][service_index] = amount;
            service_demand[service_index] = updated_demand;
        }
    }

    for (std::size_t service_index = 0; service_index < service_count; ++service_index) {
        std::vector<double> demands(agents_.size(), 0.0);
        for (std::size_t group_index = 0; group_index < agents_.size(); ++group_index) {
            demands[group_index] = group_demands[group_index][service_index];
        }
        const auto allocations = allocate_weighted_fairly(demands, weights, service_capacity[service_index]);
        for (std::size_t group_index = 0; group_index < agents_.size(); ++group_index) {
            group_served[group_index][service_index] = allocations[group_index];
            service_served[service_index] += allocations[group_index];
        }
    }

    double population_total = 0.0;
    double wellbeing_total = 0.0;
    double trust_total = 0.0;
    for (std::size_t group_index = 0; group_index < agents_.size(); ++group_index) {
        auto& agent = agents_[group_index];
        double demand_total = 0.0;
        double served_total = 0.0;
        for (std::size_t service_index = 0; service_index < service_count; ++service_index) {
            demand_total += group_demands[group_index][service_index];
            served_total += group_served[group_index][service_index];
        }
        const double satisfaction = demand_total > epsilon ? clamp_unit(served_total / demand_total) : 1.0;
        agent.wellbeing = clamp_unit(agent.wellbeing + 0.10 * (satisfaction - 0.72) * (0.55 + 0.45 * agent.resilience));
        agent.trust = clamp_unit(agent.trust + 0.08 * (satisfaction - 0.75));
        population_total += agent.population;
        wellbeing_total += agent.population * agent.wellbeing;
        trust_total += agent.population * agent.trust;
    }

    TickMetric metric;
    metric.tick = tick;
    metric.total_demand = std::accumulate(service_demand.begin(), service_demand.end(), 0.0);
    metric.total_served = std::accumulate(service_served.begin(), service_served.end(), 0.0);
    if (!finite(metric.total_demand) || !finite(metric.total_served)) {
        throw std::overflow_error("Aggregate simulation metrics overflow");
    }
    metric.service_level = metric.total_demand > epsilon ? clamp_unit(metric.total_served / metric.total_demand) : 1.0;
    metric.average_wellbeing = population_total > epsilon ? wellbeing_total / population_total : 0.0;
    metric.average_trust = population_total > epsilon ? trust_total / population_total : 0.0;
    for (std::size_t service_index = 0; service_index < service_count; ++service_index) {
        metric.service_levels[service_index] = service_demand[service_index] > epsilon
            ? clamp_unit(service_served[service_index] / service_demand[service_index])
            : 1.0;
    }
    return metric;
}

const std::vector<AgentGroup>& Simulation::agents() const noexcept {
    return agents_;
}

const std::vector<InfrastructureAsset>& Simulation::assets() const noexcept {
    return assets_;
}

const Scenario& Simulation::scenario() const noexcept {
    return scenario_;
}

}  // namespace masie
