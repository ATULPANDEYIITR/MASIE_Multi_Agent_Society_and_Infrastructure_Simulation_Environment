#include "masie/simulation.hpp"

#include <cmath>
#include <functional>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

int failures = 0;

void expect(bool condition, const std::string& message) {
    if (!condition) {
        ++failures;
        std::cerr << "[FAIL] " << message << '\n';
    }
}

template <typename Function>
void expect_throws(Function function, const std::string& message) {
    try {
        function();
        expect(false, message);
    } catch (const std::invalid_argument&) {
        expect(true, message);
    } catch (const std::exception& error) {
        expect(false, message + " (unexpected exception: " + error.what() + ")");
    }
}

void test_baseline_shape_and_bounds() {
    masie::Simulation simulation(masie::ScenarioFactory::create("baseline"));
    const auto metrics = simulation.run(12);
    expect(metrics.size() == 12, "simulation returns one metric per tick");
    for (const auto& metric : metrics) {
        expect(metric.tick >= 1 && metric.tick <= 12, "tick indices are 1-based");
        expect(metric.total_demand >= 0.0, "total demand is non-negative");
        expect(metric.total_served >= 0.0, "total served is non-negative");
        expect(metric.total_served <= metric.total_demand + 1e-6, "served demand never exceeds demand");
        expect(metric.service_level >= 0.0 && metric.service_level <= 1.0, "overall service level stays bounded");
        expect(metric.average_wellbeing >= 0.0 && metric.average_wellbeing <= 1.0, "wellbeing stays bounded");
        expect(metric.average_trust >= 0.0 && metric.average_trust <= 1.0, "trust stays bounded");
        for (const auto level : metric.service_levels) {
            expect(level >= 0.0 && level <= 1.0, "service-specific availability stays bounded");
        }
    }
}

void test_deterministic_and_repeatable_runs() {
    masie::Simulation first(masie::ScenarioFactory::create("stress"));
    masie::Simulation second(masie::ScenarioFactory::create("stress"));
    const auto a = first.run(18);
    const auto b = second.run(18);
    expect(a.size() == b.size(), "repeat runs have identical lengths");
    for (std::size_t i = 0; i < a.size() && i < b.size(); ++i) {
        expect(std::abs(a[i].service_level - b[i].service_level) < 1e-12, "same scenario produces deterministic metrics");
        expect(std::abs(a[i].average_wellbeing - b[i].average_wellbeing) < 1e-12, "same scenario produces deterministic wellbeing");
    }
    const auto repeated = first.run(18);
    expect(std::abs(a.back().service_level - repeated.back().service_level) < 1e-12,
           "running the same simulation instance resets to the original scenario state");
}

void test_seeded_stochastic_failures_are_reproducible() {
    auto risky = masie::ScenarioFactory::create("baseline");
    risky.assets.front().failure_probability = 0.35;
    risky.assets.front().failure_severity = 0.75;

    masie::Simulation same_seed_a(risky, 12345);
    masie::Simulation same_seed_b(risky, 12345);
    masie::Simulation different_seed(risky, 98765);
    const auto a = same_seed_a.run(100);
    const auto b = same_seed_b.run(100);
    const auto c = different_seed.run(100);

    bool different = false;
    for (std::size_t i = 0; i < a.size(); ++i) {
        expect(std::abs(a[i].service_level - b[i].service_level) < 1e-12,
               "identical seeds reproduce stochastic outcomes");
        different = different || std::abs(a[i].service_level - c[i].service_level) > 1e-9;
    }
    expect(different, "different seeds generate different stochastic trajectories");
}

void test_policy_interventions_improve_disrupted_electricity_service() {
    const auto stress = masie::ScenarioFactory::create("stress");
    const auto mitigated = masie::ScenarioFactory::with_policy(stress, "combined");
    masie::Simulation unmitigated_run(stress, 77);
    masie::Simulation mitigated_run(mitigated, 77);
    const auto unmitigated = unmitigated_run.run(10);
    const auto intervention = mitigated_run.run(10);
    expect(intervention[7].service_levels[0] > unmitigated[7].service_levels[0],
           "combined conservation and microgrid policy improves electricity availability during disruption");
    expect_throws([&] { (void)masie::ScenarioFactory::with_policy(stress, "invalid"); },
                  "unknown policies are rejected");
}

void test_shock_reduces_service_availability() {
    masie::Simulation baseline(masie::ScenarioFactory::create("baseline"));
    masie::Simulation stress(masie::ScenarioFactory::create("stress"));
    const auto normal_metrics = baseline.run(10);
    const auto stress_metrics = stress.run(10);
    expect(stress_metrics[7].service_level < normal_metrics[7].service_level,
           "compound infrastructure shocks reduce service availability during disruption");
    expect(stress_metrics[7].service_levels[0] < normal_metrics[7].service_levels[0],
           "electricity disruption affects electricity availability");
}

void test_invalid_inputs_are_rejected() {
    masie::Simulation simulation(masie::ScenarioFactory::create("baseline"));
    expect_throws([&] { (void)simulation.run(0); }, "zero ticks are rejected");
    expect_throws([&] { (void)simulation.run(10001); }, "excessive tick counts are rejected");
    expect_throws([] { (void)masie::ScenarioFactory::create("unknown"); }, "unknown scenarios are rejected");

    auto invalid = masie::ScenarioFactory::create("baseline");
    invalid.agents.front().population = -1.0;
    expect_throws([&] { masie::Simulation bad(invalid); }, "negative population is rejected");

    auto invalid_risk = masie::ScenarioFactory::create("baseline");
    invalid_risk.assets.front().failure_probability = 1.1;
    expect_throws([&] { masie::Simulation bad(invalid_risk); }, "failure probabilities above one are rejected");

    auto invalid_intervention = masie::ScenarioFactory::create("baseline");
    invalid_intervention.interventions.push_back(
        {"invalid-conservation", masie::InterventionType::DemandReduction, "electricity", 1, 3, 1.1});
    expect_throws([&] { masie::Simulation bad(invalid_intervention); }, "invalid intervention intensity is rejected");

    auto invalid_agent_service = masie::ScenarioFactory::create("baseline");
    invalid_agent_service.agents.front().per_capita_demand.emplace(static_cast<masie::Service>(99), 0.1);
    expect_throws([&] { masie::Simulation bad(invalid_agent_service); }, "unknown agent service enum values are rejected");

    auto invalid_asset_service = masie::ScenarioFactory::create("baseline");
    invalid_asset_service.assets.front().service = static_cast<masie::Service>(99);
    expect_throws([&] { masie::Simulation bad(invalid_asset_service); }, "unknown asset service enum values are rejected");

    auto invalid_shock_type = masie::ScenarioFactory::create("baseline");
    invalid_shock_type.shocks.push_back(
        {"invalid-shock-type", static_cast<masie::ShockType>(99), "electricity", 1, 2, 0.1});
    expect_throws([&] { masie::Simulation bad(invalid_shock_type); }, "unknown shock enum values are rejected");

    auto invalid_intervention_type = masie::ScenarioFactory::create("baseline");
    invalid_intervention_type.interventions.push_back(
        {"invalid-intervention-type", static_cast<masie::InterventionType>(99), "power-grid", 1, 2, 0.1});
    expect_throws([&] { masie::Simulation bad(invalid_intervention_type); }, "unknown intervention enum values are rejected");

    auto duplicate_dependency = masie::ScenarioFactory::create("baseline");
    duplicate_dependency.assets[2].depends_on.push_back("power-grid");
    expect_throws([&] { masie::Simulation bad(duplicate_dependency); }, "duplicate infrastructure dependencies are rejected");

    auto overflowing_demand = masie::ScenarioFactory::create("baseline");
    overflowing_demand.agents.front().population = std::numeric_limits<double>::max();
    overflowing_demand.agents.front().per_capita_demand[masie::Service::Electricity] = 2.0;
    expect_throws([&] { masie::Simulation bad(overflowing_demand); }, "non-finite aggregate demand is rejected");

    auto overflowing_weight = masie::ScenarioFactory::create("baseline");
    overflowing_weight.agents.front().priority = std::numeric_limits<double>::max();
    expect_throws([&] { masie::Simulation bad(overflowing_weight); }, "non-finite allocation weights are rejected");

    auto overflowing_capacity = masie::ScenarioFactory::create("baseline");
    overflowing_capacity.assets[0].capacity = std::numeric_limits<double>::max();
    overflowing_capacity.assets[1].capacity = std::numeric_limits<double>::max();
    expect_throws([&] { masie::Simulation bad(overflowing_capacity); }, "non-finite aggregate capacity is rejected");

    auto bad_reference = masie::ScenarioFactory::create("baseline");
    bad_reference.assets.front().depends_on.push_back("missing-asset");
    expect_throws([&] { masie::Simulation bad(bad_reference); }, "unknown infrastructure dependencies are rejected");

    auto cyclic = masie::ScenarioFactory::create("baseline");
    cyclic.assets[0].depends_on.push_back("water-treatment");
    expect_throws([&] { masie::Simulation bad(cyclic); }, "dependency cycles are rejected");
}

void test_scenario_catalog_and_service_parser() {
    const auto names = masie::ScenarioFactory::available();
    expect(names.size() == 4, "four built-in scenarios are available");
    expect(masie::to_string(masie::service_from_string("water")) == "water", "service names round-trip");
    expect_throws([] { (void)masie::service_from_string("teleportation"); }, "unknown service names are rejected");
}

}  // namespace

int main() {
    const std::vector<std::pair<std::string, std::function<void()>>> tests = {
        {"baseline shape and bounds", test_baseline_shape_and_bounds},
        {"deterministic and repeatable runs", test_deterministic_and_repeatable_runs},
        {"shock response", test_shock_reduces_service_availability},
        {"seeded stochastic failures", test_seeded_stochastic_failures_are_reproducible},
        {"policy interventions", test_policy_interventions_improve_disrupted_electricity_service},
        {"input validation", test_invalid_inputs_are_rejected},
        {"scenario catalog", test_scenario_catalog_and_service_parser}
    };

    for (const auto& test : tests) {
        const int failures_before = failures;
        try {
            test.second();
            if (failures == failures_before) {
                std::cout << "[PASS] " << test.first << '\n';
            } else {
                std::cerr << "[FAIL] " << test.first << '\n';
            }
        } catch (const std::exception& error) {
            ++failures;
            std::cerr << "[FAIL] " << test.first << ": " << error.what() << '\n';
        }
    }
    if (failures != 0) {
        std::cerr << failures << " assertion(s) failed\n";
        return 1;
    }
    std::cout << "All MASIE tests passed.\n";
    return 0;
}
