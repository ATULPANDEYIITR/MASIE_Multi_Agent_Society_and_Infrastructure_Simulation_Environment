#include "masie/simulation.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

struct Options {
    std::string scenario = "baseline";
    std::size_t ticks = 30;
    std::filesystem::path output = std::filesystem::path("results") / "masie-results.csv";
    bool write_csv = true;
    bool quiet = false;
};

void print_help() {
    std::cout
        << "MASIE - Multi-Agent Society and Infrastructure Simulation Environment\n\n"
        << "Usage: masie [options]\n\n"
        << "Options:\n"
        << "  --scenario NAME   baseline | growth | stress | recovery (default: baseline)\n"
        << "  --ticks N         Number of simulation ticks, 1..10000 (default: 30)\n"
        << "  --output PATH     CSV output path (default: results/masie-results.csv)\n"
        << "  --no-csv          Do not write a CSV file\n"
        << "  --quiet           Print only the final summary\n"
        << "  --help            Show this help message\n\n"
        << "Example:\n"
        << "  masie --scenario stress --ticks 40 --output results/stress.csv\n";
}

std::size_t parse_ticks(const std::string& value) {
    std::size_t parsed = 0;
    try {
        std::size_t consumed = 0;
        parsed = std::stoull(value, &consumed);
        if (consumed != value.size()) {
            throw std::invalid_argument("trailing characters");
        }
    } catch (const std::exception&) {
        throw std::invalid_argument("--ticks must be a whole number between 1 and 10000");
    }
    if (parsed == 0 || parsed > 10000) {
        throw std::invalid_argument("--ticks must be between 1 and 10000");
    }
    return parsed;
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
        if (argument == "--scenario" || argument == "--ticks" || argument == "--output") {
            if (i + 1 >= argc) {
                throw std::invalid_argument("Missing value for " + argument);
            }
            const std::string value = argv[++i];
            if (argument == "--scenario") {
                options.scenario = value;
            } else if (argument == "--ticks") {
                options.ticks = parse_ticks(value);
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
    return options;
}

void write_csv(const std::filesystem::path& path, const std::vector<masie::TickMetric>& metrics) {
    if (path.has_parent_path()) {
        std::filesystem::create_directories(path.parent_path());
    }
    std::ofstream output(path);
    if (!output) {
        throw std::runtime_error("Unable to open CSV output file: " + path.string());
    }
    output << "tick,average_wellbeing,average_trust,service_level,total_demand,total_served,"
           << "electricity_level,water_level,mobility_level,healthcare_level\n";
    output << std::fixed << std::setprecision(6);
    for (const auto& metric : metrics) {
        output << metric.tick << ',' << metric.average_wellbeing << ',' << metric.average_trust << ','
               << metric.service_level << ',' << metric.total_demand << ',' << metric.total_served;
        for (const auto level : metric.service_levels) {
            output << ',' << level;
        }
        output << '\n';
    }
    if (!output.good()) {
        throw std::runtime_error("A write error occurred while creating: " + path.string());
    }
}

void print_summary(const masie::Scenario& scenario,
                   const std::vector<masie::TickMetric>& metrics,
                   const Options& options) {
    const auto& first = metrics.front();
    const auto& last = metrics.back();
    std::cout << "\nMASIE | Simulation complete\n"
              << "-----------------------------------------------\n"
              << "Scenario       : " << scenario.name << "\n"
              << "Description    : " << scenario.description << "\n"
              << "Ticks          : " << metrics.size() << "\n"
              << std::fixed << std::setprecision(3)
              << "Service level  : " << first.service_level * 100.0 << "% -> "
              << last.service_level * 100.0 << "%\n"
              << "Wellbeing      : " << first.average_wellbeing * 100.0 << "% -> "
              << last.average_wellbeing * 100.0 << "%\n"
              << "Social trust   : " << first.average_trust * 100.0 << "% -> "
              << last.average_trust * 100.0 << "%\n\n"
              << "Final service availability\n";
    const auto services = masie::all_services();
    for (std::size_t i = 0; i < services.size(); ++i) {
        std::cout << "  " << std::left << std::setw(13) << masie::to_string(services[i])
                  << std::right << std::setw(7) << last.service_levels[i] * 100.0 << "%\n";
    }
    if (options.write_csv) {
        std::cout << "\nCSV report      : " << options.output.string() << "\n";
    }
    std::cout << "\nModel note: outputs are scenario-based estimates, not forecasts or operational instructions.\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        const auto options = parse_options(argc, argv);
        const auto scenario = masie::ScenarioFactory::create(options.scenario);
        masie::Simulation simulation(scenario);
        if (!options.quiet) {
            std::cout << "MASIE | Multi-Agent Society and Infrastructure Simulation Environment\n"
                      << "Scenario: " << scenario.name << " | Running " << options.ticks << " ticks...\n";
        }
        const auto metrics = simulation.run(options.ticks);
        if (options.write_csv) {
            write_csv(options.output, metrics);
        }
        print_summary(scenario, metrics, options);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "MASIE error: " << error.what() << '\n';
        return 2;
    }
}
