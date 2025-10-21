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
    
    // Add a straight wire segment along the x-axis
    std::vector<Vector3d> endpoints = {
        {-1.0, 0.0, 0.0},  // Start point
        {1.0, 0.0, 0.0}    // End point
    };
    
    // Add the wire with a current of 5.0 Amperes
    sim.add_wire(endpoints, 5.0);
    
    // Generate seed points on a cylinder around the wire
    std::vector<Vector3d> seeds;
    const int numPoints = 50;
    const double radius = 0.3;
    
    // Create seeds on circular rings along the wire
    for (int i = 0; i < 5; ++i) {
        double x = -0.8 + i * 0.4;  // Position along the wire
        
        for (int j = 0; j < 10; ++j) {
            double angle = j * (2.0 * M_PI / 10.0);
            double y = radius * std::cos(angle);
            double z = radius * std::sin(angle);
            
            seeds.push_back({x, y, z});
        }
    }
    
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