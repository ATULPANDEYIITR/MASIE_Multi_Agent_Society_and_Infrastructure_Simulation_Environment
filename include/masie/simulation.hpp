#pragma once

#include <array>
#include <cstddef>
#include <map>
#include <string>
#include <vector>

namespace masie {

enum class Service {
    Electricity = 0,
    Water = 1,
    Mobility = 2,
    Healthcare = 3
};

inline constexpr std::size_t service_count = 4;

const std::array<Service, service_count>& all_services();
std::string to_string(Service service);
Service service_from_string(const std::string& value);

enum class ShockType {
    CapacityReduction,
    DemandSurge
};

struct AgentGroup {
    std::string id;
    std::string name;
    double population = 0.0;
    double priority = 1.0;
    double vulnerability = 0.0;
    double resilience = 0.5;
    double wellbeing = 0.7;
    double trust = 0.7;
    std::map<Service, double> per_capita_demand;
};

struct InfrastructureAsset {
    std::string id;
    Service service = Service::Electricity;
    double capacity = 0.0;
    double reliability = 1.0;
    double resilience = 0.5;
    double recovery_rate = 0.05;
    double health = 1.0;
    std::vector<std::string> depends_on;
};

struct Shock {
    std::string id;
    ShockType type = ShockType::CapacityReduction;
    std::string target_id;
    std::size_t start_tick = 1;
    std::size_t end_tick = 1;
    double intensity = 0.0;
};

struct Scenario {
    std::string name;
    std::string description;
    std::vector<AgentGroup> agents;
    std::vector<InfrastructureAsset> assets;
    std::vector<Shock> shocks;
};

struct TickMetric {
    std::size_t tick = 0;
    double average_wellbeing = 0.0;
    double average_trust = 0.0;
    double service_level = 0.0;
    double total_demand = 0.0;
    double total_served = 0.0;
    std::array<double, service_count> service_levels{};
};

class ScenarioFactory {
public:
    static Scenario create(const std::string& name);
    static std::vector<std::string> available();
};

class Simulation {
public:
    explicit Simulation(Scenario scenario);

    std::vector<TickMetric> run(std::size_t ticks);
    const std::vector<AgentGroup>& agents() const noexcept;
    const std::vector<InfrastructureAsset>& assets() const noexcept;
    const Scenario& scenario() const noexcept;

private:
    void validate_and_index();
    void reset();
    TickMetric advance(std::size_t tick);

    Scenario scenario_;
    std::vector<AgentGroup> agents_;
    std::vector<InfrastructureAsset> assets_;
    std::vector<std::size_t> asset_order_;
    std::map<std::string, std::size_t> asset_index_;
};

}  // namespace masie
