#include "masie/simulation.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

struct Options {
    std::string scenario = "baseline";
    std::string policy = "none";
    std::size_t ticks = 30;
    std::size_t replications = 1;
    std::uint64_t seed = 42;
    std::filesystem::path output = std::filesystem::path("results") / "masie-results.csv";
    bool write_csv = true;
    bool quiet = false;
};

struct RunResult {
    std::uint64_t seed = 0;
    std::vector<masie::TickMetric> metrics;
};

struct PolicyExperiment {
    std::string policy;
    masie::Scenario scenario;
    std::vector<RunResult> runs;
};

struct SummaryStats {}
    double mean = 0.0;
    double standard_deviation = 0.0;
    double p05 = 0.0;
    double median = 0.0;
    double p95 = 0.0;
};

void print_help() {
    std::cout
        << "MASIE - Multi-Agent Society and Infrastructure Simulation Environment\n\n"
        << "Usage: masie [options]\n\n"
        << "Options:\n"
        << "  --scenario NAME      baseline | growth | stress | recovery (default: baseline)\n"
        << "  --policy NAME        none | conservation | microgrid | combined | all (default: none)\n"
        << "  --ticks N            Number of simulation ticks, 1..10000 (default: 30)\n"
        << "  --replications N     Monte Carlo runs, 1..1000 (default: 1)\n"
        << "  --seed N             Base random seed for reproducible runs (default: 42)\n"
        << "  --output PATH        CSV time-series output path\n"
        << "  --no-csv             Do not write a CSV file\n"
        << "  --quiet              Print only the final summary\n"
        << "  --help               Show this help message\n\n"
        << "Examples:\n"
        << "  masie --scenario stress --replications 250 --seed 2026\n"
        << "  masie --scenario stress --policy combined --replications 100 --ticks 40\n"
        << "  masie --scenario stress --policy all --replications 100 --seed 2026\n"
        << "  masie --scenario recovery --policy microgrid --ticks 30 --no-csv\n";
}

std::size_t parse_bounded_count(const std::string& value,
                                const std::string& option,
                                std::size_t minimum,
                                std::size_t maximum) {
    if (value.empty() || value.front() == '-') {
        throw std::invalid_argument(option + " must be a whole number");
    }
    unsigned long long parsed = 0;
    try {
        std::size_t consumed = 0;
        parsed = std::stoull(value, &consumed);
        if (consumed != value.size()) {
            throw std::invalid_argument("trailing characters");
        }
    } catch (const std::exception&) {
        throw std::invalid_argument(option + " must be a whole number");
    }
    if (parsed < minimum || parsed > maximum) {
        throw std::invalid_argument(option + " must be between " +
                                    std::to_string(minimum) + " and " + std::to_string(maximum));
    }
    return static_cast<std::size_t>(parsed);
}

std::uint64_t parse_seed(const std::string& value) {
    if (value.empty() || value.front() == '-') {
        throw std::invalid_argument("--seed must be an unsigned 64-bit integer");
    }
    try {
        std::size_t consumed = 0;
        const auto parsed = std::stoull(value, &consumed);
        if (consumed != value.size()) {
            throw std::invalid_argument("trailing characters");
        }
        return static_cast<std::uint64_t>(parsed);
    } catch (const std::exception&) {
        throw std::invalid_argument("--seed must be an unsigned 64-bit integer");
    }
}

Options parse_options(int argc, char* argv[]) {
    Options options;
    for (int i = 1; i < argc; ++i) {
        const std::string argument = argv[i];
        if (argument == "--help" || argument == "-h") {
            print_help();
            std::exit(0);
        }
        if (argument == "--no-csv") {
            options.write_csv = false;
            continue;
        }
        if (argument == "--quiet") {
            options.quiet = true;
            continue;
        }
        if (argument == "--scenario" || argument == "--policy" || argument == "--ticks" ||
            argument == "--replications" || argument == "--seed" || argument == "--output") {
            if (i + 1 >= argc) {
                throw std::invalid_argument("Missing value for " + argument);
            }
            const std::string value = argv[++i];
            if (argument == "--scenario") {
                options.scenario = value;
            } else if (argument == "--policy") {
                options.policy = value;
            } else if (argument == "--ticks") {
                options.ticks = parse_bounded_count(value, "--ticks", 1, 10000);
            } else if (argument == "--replications") {
                options.replications = parse_bounded_count(value, "--replications", 1, 1000);
            } else if (argument == "--seed") {
                options.seed = parse_seed(value);
            } else {
                if (value.empty()) {
                    throw std::invalid_argument("--output path cannot be empty");
                }
                options.output = value;
                options.write_csv = true;
            }
            continue;
        }
        throw std::invalid_argument("Unknown option '" + argument + "'. Use --help for usage.");
    }
    if (options.seed > std::numeric_limits<std::uint64_t>::max() -
                           static_cast<std::uint64_t>(options.replications - 1)) {
        throw std::invalid_argument("--seed plus replications would overflow the 64-bit seed range");
    }
    return options;
}

double percentile(const std::vector<double>& sorted_values, double probability) {
    if (sorted_values.empty()) {
        return 0.0;
    }
    const double position = probability * static_cast<double>(sorted_values.size() - 1);
    const auto lower = static_cast<std::size_t>(std::floor(position));
    const auto upper = static_cast<std::size_t>(std::ceil(position));
    const double fraction = position - static_cast<double>(lower);
    return sorted_values[lower] + fraction * (sorted_values[upper] - sorted_values[lower]);
}

SummaryStats summarize(std::vector<double> values) {
    if (values.empty()) {
        throw std::invalid_argument("Cannot summarize an empty replication set");
    }
    SummaryStats summary;
    summary.mean = std::accumulate(values.begin(), values.end(), 0.0) /
                   static_cast<double>(values.size());
    if (values.size() > 1) {
        double squared_deviation = 0.0;
        for (const auto value : values) {
            const double delta = value - summary.mean;
            squared_deviation += delta * delta;
        }
        summary.standard_deviation = std::sqrt(squared_deviation /
                                                static_cast<double>(values.size() - 1));
    }
    std::sort(values.begin(), values.end());
    summary.p05 = percentile(values, 0.05);
    summary.median = percentile(values, 0.50);
    summary.p95 = percentile(values, 0.95);
    return summary;
}

void write_csv(const std::filesystem::path& path,
               const std::vector<PolicyExperiment>& experiments,
               const std::string& scenario) {
    if (path.has_parent_path()) {
        std::filesystem::create_directories(path.parent_path());
    }
    std::ofstream output(path);
    if (!output) {
        throw std::runtime_error("Unable to open CSV output file: " + path.string());
    }
    output << "scenario,policy,replication,seed,tick,average_wellbeing,average_trust,service_level,"
           << "total_demand,total_served,electricity_level,water_level,mobility_level,healthcare_level\n";
    output << std::fixed << std::setprecision(6);
    for (const auto& experiment : experiments) {
        for (std::size_t i = 0; i < experiment.runs.size(); ++i) {
            for (const auto& metric : experiment.runs[i].metrics) {
                output << scenario << ',' << experiment.policy << ',' << (i + 1) << ','
                       << experiment.runs[i].seed << ',' << metric.tick << ','
                       << metric.average_wellbeing << ',' << metric.average_trust << ','
                       << metric.service_level << ',' << metric.total_demand << ',' << metric.total_served;
                for (const auto level : metric.service_levels) {
                    output << ',' << level;
                }
                output << '\n';
            }
        }
    }
    if (!output.good()) {
        throw std::runtime_error("A write error occurred while creating: " + path.string());
    }
}

void print_summary(const masie::Scenario& scenario,
                   const std::vector<RunResult>& runs,
                   const Options& options,
                   const std::string& policy) {
    std::vector<double> service_levels;
    std::vector<double> wellbeing;
    std::vector<double> trust;
    std::array<std::vector<double>, masie::service_count> service_specific;
    for (const auto& run : runs) {
        const auto& final_metric = run.metrics.back();
        service_levels.push_back(final_metric.service_level);
        wellbeing.push_back(final_metric.average_wellbeing);
        trust.push_back(final_metric.average_trust);
        for (std::size_t i = 0; i < masie::service_count; ++i) {
            service_specific[i].push_back(final_metric.service_levels[i]);
        }
    }
    const auto service_summary = summarize(service_levels);
    const auto wellbeing_summary = summarize(wellbeing);
    const auto trust_summary = summarize(trust);

    std::cout << "\nMASIE | Experiment complete\n"
              << "------------------------------------------------------------\n"
              << "Scenario          : " << scenario.name << "\n"
              << "Description       : " << scenario.description << "\n"
              << "Policy            : " << policy << "\n"
              << "Ticks / run       : " << runs.front().metrics.size() << "\n"
              << "Monte Carlo runs  : " << runs.size() << "\n"
              << "Seed range        : " << runs.front().seed << " .. " << runs.back().seed << "\n"
              << std::fixed << std::setprecision(3)
              << "\nFinal aggregate metrics (mean +/- sample SD)\n"
              << "  Service level   : " << service_summary.mean * 100.0 << "% +/- "
              << service_summary.standard_deviation * 100.0 << "%\n"
              << "  Wellbeing       : " << wellbeing_summary.mean * 100.0 << "% +/- "
              << wellbeing_summary.standard_deviation * 100.0 << "%\n"
              << "  Social trust    : " << trust_summary.mean * 100.0 << "% +/- "
              << trust_summary.standard_deviation * 100.0 << "%\n\n"
              << "Final service availability (mean, 5th-95th percentile)\n";
    const auto services = masie::all_services();
    for (std::size_t i = 0; i < services.size(); ++i) {
        const auto stats = summarize(service_specific[i]);
        std::cout << "  " << std::left << std::setw(13) << masie::to_string(services[i])
                  << std::right << std::setw(7) << stats.mean * 100.0 << "%  ["
                  << stats.p05 * 100.0 << "%, " << stats.p95 * 100.0 << "%]\n";
    }
    if (options.write_csv) {
        std::cout << "\nCSV experiment  : " << options.output.string() << "\n";
    }
    std::cout << "\nModel note: uncertainty ranges represent modeled runs, not real-world confidence intervals.\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        const auto options = parse_options(argc, argv);
        const auto base_scenario = masie::ScenarioFactory::create(options.scenario);
        const std::vector<std::string> policies = options.policy == "all"
            ? std::vector<std::string>{"none", "conservation", "microgrid", "combined"}
            : std::vector<std::string>{options.policy};

        if (!options.quiet) {
            std::cout << "MASIE | Multi-Agent Society and Infrastructure Simulation Environment\n"
                      << "Scenario: " << base_scenario.name << " | Policy selection: " << options.policy
                      << " | Replications per policy: " << options.replications << "\n"
                      << "Matched seed sequence: " << options.seed << " .. "
                      << options.seed + static_cast<std::uint64_t>(options.replications - 1) << "\n";
        }

        std::vector<PolicyExperiment> experiments;
        experiments.reserve(policies.size());
        for (const auto& policy : policies) {
            auto scenario = masie::ScenarioFactory::with_policy(base_scenario, policy);
            PolicyExperiment experiment{policy, scenario, {}};
            experiment.runs.reserve(options.replications);
            for (std::size_t replication = 0; replication < options.replications; ++replication) {
                const auto seed = options.seed + static_cast<std::uint64_t>(replication);
                masie::Simulation simulation(scenario, seed);
                experiment.runs.push_back({seed, simulation.run(options.ticks)});
            }
            experiments.push_back(std::move(experiment));
        }

        if (options.write_csv) {
            write_csv(options.output, experiments, base_scenario.name);
        }
        for (const auto& experiment : experiments) {
            print_summary(experiment.scenario, experiment.runs, options, experiment.policy);
        }
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "MASIE error: " << error.what() << '\n';
        return 2;
    }
}
