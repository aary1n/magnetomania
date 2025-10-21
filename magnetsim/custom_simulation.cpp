#include "magnetsim/core/simulation.hpp"

#include <iostream>
#include <vector>
#include <cmath>
#include <fstream>
#include <sstream>

using namespace magnetsim;

int main() {
    // Create a new simulation
    Simulation sim;
    
    // Add dipole 1
    sim.add_dipole({0, 0, 0}, {0, 0, 1});

    // Add dipole 2
    sim.add_dipole({0.11, -0.29, 0.03}, {0.1516002484898554, -0.27288044728173977, -0.9500282238697605});

    // Open file for writing
    std::ofstream outFile("field_lines.csv");
    if (!outFile.is_open()) {
        std::cerr << "Failed to open output file." << std::endl;
        return 1;
    }
    
    // Write header
    outFile << "line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude,dipole_id" << std::endl;
    
    // Trace field lines for each dipole
    FieldLineTracingOptions options;
    options.maxLength = 2.0; // Longer max length to avoid premature termination
    options.maxSteps = 2000;
    options.terminationThreshold = 1e-6;
    
    int totalSeedCount = 1000;
    int dipolesCount = sim.get_dipole_count();
    int seedsPerDipole = totalSeedCount / dipolesCount;
    if (seedsPerDipole < 5) seedsPerDipole = 5; // Minimum seeds per dipole
    
    // For each dipole, generate seeds near that dipole and trace field lines
    for (int dipole_id = 0; dipole_id < dipolesCount; dipole_id++) {
        // Get the dipole position
        Vector3d dipole_pos = sim.get_dipole_position(dipole_id);
        
        // Generate seeds around this dipole
        auto seeds = sim.seed_sphere({dipole_pos[0], dipole_pos[1], dipole_pos[2]}, 0.15, seedsPerDipole);
        
        // Trace field lines for these seeds
        auto field_lines = sim.trace_field_lines(seeds, options);
        
        // Write these field lines to CSV with the dipole ID
        int line_id = 0;
        for (const auto& line : field_lines) {
            int point_id = 0;
            for (const auto& point : line) {
                Vector3d field = sim.calculate_field(point);
                double magnitude = field.norm();
                
                outFile << line_id << "," << point_id << "," 
                       << point.x() << "," << point.y() << "," << point.z() << ","
                       << field.x() << "," << field.y() << "," << field.z() << ","
                       << magnitude << "," << dipole_id << std::endl;
                       
                point_id++;
            }
            line_id++;
        }
    }
    
    // Also generate some field lines from the center for overall field visualization
    auto center_seeds = sim.seed_sphere({0.055, -0.145, 0.015}, 0.15, totalSeedCount / 3);
    auto center_field_lines = sim.trace_field_lines(center_seeds, options);
    
    // Write these center field lines with a special dipole_id (-1)
    int line_id_offset = dipolesCount * 100; // Offset to avoid overlap
    int line_id = 0;
    for (const auto& line : center_field_lines) {
        int point_id = 0;
        for (const auto& point : line) {
            Vector3d field = sim.calculate_field(point);
            double magnitude = field.norm();
            
            outFile << (line_id + line_id_offset) << "," << point_id << "," 
                   << point.x() << "," << point.y() << "," << point.z() << ","
                   << field.x() << "," << field.y() << "," << field.z() << ","
                   << magnitude << "," << -1 << std::endl;
                   
            point_id++;
        }
        line_id++;
    }
    
    outFile.close();
    std::cout << "Field line data written to field_lines.csv" << std::endl;
    
    // Return success
    return 0;
}
