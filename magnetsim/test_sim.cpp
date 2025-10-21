#include "magnetsim/core/field_solver.hpp"
#include <iostream>
#include <fstream>
#include <vector>
#include <memory>

using namespace magnetsim;

int main() {
    // Create a field solver
    FieldSolver solver;
    
    // Add a magnetic dipole at the origin with a z-axis aligned moment
    std::cout << "Adding a magnetic dipole at origin with z-axis moment...\n";
    auto dipole = std::make_shared<MagneticDipole>(Vector3d(0, 0, 0), Vector3d(0, 0, 1.0));
    solver.addSource(dipole);
    
    // Generate seed points on a sphere around the origin
    std::cout << "Generating seed points on a sphere...\n";
    auto seeds = solver.generateSeedPointsOnSphere(Vector3d(0, 0, 0), 0.2, 20);
    std::cout << "Generated " << seeds.size() << " seed points on a sphere.\n";
    
    // Set up field line tracing options
    FieldLineTracingOptions options;
    options.stepSize = 0.01;
    options.maxSteps = 500;
    options.terminationThreshold = 1e-5;
    
    // Trace field lines
    std::cout << "Tracing field lines...\n";
    auto fieldLines = solver.traceFieldLines(seeds, options);
    std::cout << "Traced " << fieldLines.size() << " field lines.\n";
    
    // Print some information about the field lines
    for (size_t i = 0; i < fieldLines.size(); ++i) {
        std::cout << "Field line " << i << " has " << fieldLines[i].size() << " points.\n";
    }
    
    // Export field lines to a text file for visualization with external tools
    std::cout << "Exporting field lines to CSV...\n";
    std::ofstream output("field_lines.csv");
    output << "line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude\n";
    
    for (size_t i = 0; i < fieldLines.size(); ++i) {
        const auto& line = fieldLines[i];
        for (size_t j = 0; j < line.size(); ++j) {
            const auto& point = line[j];
            output << i << "," << j << ","
                   << point.position.x() << "," 
                   << point.position.y() << "," 
                   << point.position.z() << ","
                   << point.field.x() << "," 
                   << point.field.y() << "," 
                   << point.field.z() << ","
                   << point.magnitude << "\n";
        }
    }
    
    std::cout << "Field lines exported to 'field_lines.csv'\n";
    std::cout << "You can visualize this data with the visualize_field.py script.\n";
    
    return 0;
} 