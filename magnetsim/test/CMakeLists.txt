find_package(GTest REQUIRED)

# Test sources
set(TEST_SOURCES
    test_dipole.cpp
    test_wire.cpp
    test_field_solver.cpp
)

# Create test executable
add_executable(magnetsim_tests ${TEST_SOURCES})

# Link dependencies
target_link_libraries(magnetsim_tests PRIVATE
    magnetsim
    GTest::GTest
    GTest::Main
)

# Set properties
set_target_properties(magnetsim_tests PROPERTIES
    CXX_STANDARD 20
    CXX_STANDARD_REQUIRED ON
)

# Add tests
include(GoogleTest)
gtest_discover_tests(magnetsim_tests) 