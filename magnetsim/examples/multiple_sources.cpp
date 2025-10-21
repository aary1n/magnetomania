#include "magnetsim/core/simulation.hpp"

#include <iostream>
#include <vector>
#include <cmath>

// Define M_PI if not available
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

using namespace magnetsim;

int main() {
    // Create a new simulation
    Simulation sim;
    
    // Add a magnetic dipole at the origin
    sim.add_dipole({0, 0, 0}, {0, 0, 1.0});
    
    // Add a current loop in the xy-plane
    const int numSegments = 16;
    const double radius = 0.5;
    const double current = 5.0;  // 5 Amperes
    
    // Create loop points
    std::vector<Vector3d> loopPoints;
    for (int i = 0; i <= numSegments; ++i) {
        double angle = i * (2.0 * M_PI / numSegments);
        loopPoints.push_back({radius * std::cos(angle), radius * std::sin(angle), 0});
    }
    
    // Add wire segments for the loop
    for (int i = 0; i < numSegments; ++i) {
        std::vector<Vector3d> endpoints = {loopPoints[i], loopPoints[i+1]};
        sim.add_wire(endpoints, current);
    }
    
    // Generate seed points
    auto seeds = sim.seed_sphere({0, 0, 0}, 0.2, 50);
    
    // Trace field lines
    sim.trace_field_lines(seeds);
    
    // Run the simulation with visualization
    try {
        sim.run();
    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    }
    
    return 0;
} 