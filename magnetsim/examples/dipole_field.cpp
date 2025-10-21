#include "magnetsim/core/simulation.hpp"

#include <iostream>
#include <vector>

using namespace magnetsim;

int main() {
    // Create a new simulation
    Simulation sim;
    
    // Add a magnetic dipole at the origin with a z-axis aligned moment
    sim.add_dipole({0, 0, 0}, 1.0);
    
    // Generate seed points on a sphere around the origin
    auto seeds = sim.seed_sphere({0, 0, 0}, 0.2, 50);
    
    // Trace field lines from these seeds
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