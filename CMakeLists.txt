cmake_minimum_required(VERSION 3.20)

project(MASIE VERSION 0.4.0 DESCRIPTION "Multi-Agent Society and Infrastructure Simulation Environment" LANGUAGES CXX)

option(MASIE_BUILD_TESTS "Build the MASIE test suite" ON)

add_library(masie_core src/simulation.cpp)
add_library(MASIE::core ALIAS masie_core)
target_include_directories(masie_core PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)
target_compile_features(masie_core PUBLIC cxx_std_17)
set_target_properties(masie_core PROPERTIES CXX_EXTENSIONS OFF)

add_executable(masie src/main.cpp)
target_link_libraries(masie PRIVATE MASIE::core)

include(GNUInstallDirs)
install(TARGETS masie RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(TARGETS masie_core
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
)
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})

if(MSVC)
    target_compile_options(masie_core PRIVATE /W4 /permissive-)
    target_compile_options(masie PRIVATE /W4 /permissive-)
else()
    target_compile_options(masie_core PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
    target_compile_options(masie PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()

if(MASIE_BUILD_TESTS)
    include(CTest)
    add_executable(masie_tests tests/test_simulation.cpp)
    target_link_libraries(masie_tests PRIVATE MASIE::core)
    if(MSVC)
        target_compile_options(masie_tests PRIVATE /W4 /permissive-)
    else()
        target_compile_options(masie_tests PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
    endif()
    add_test(NAME masie_core_tests COMMAND masie_tests)
    add_test(NAME masie_cli_smoke COMMAND masie --scenario baseline --ticks 3 --no-csv --quiet)
    add_test(NAME masie_cli_rejects_invalid_ticks COMMAND masie --ticks 0 --no-csv)
    set_tests_properties(masie_cli_rejects_invalid_ticks PROPERTIES WILL_FAIL TRUE)
    add_test(NAME masie_cli_monte_carlo_policy
        COMMAND masie --scenario stress --policy combined --ticks 12 --replications 6 --seed 2026 --no-csv --quiet)
    add_test(NAME masie_cli_rejects_invalid_policy
        COMMAND masie --scenario stress --policy unknown --no-csv --quiet)
    set_tests_properties(masie_cli_rejects_invalid_policy PROPERTIES WILL_FAIL TRUE)
    add_test(NAME masie_cli_policy_matrix
        COMMAND masie --scenario stress --policy all --ticks 8 --replications 2 --seed 2026 --no-csv --quiet)
endif()
