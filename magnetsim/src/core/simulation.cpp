#include "magnetsim/core/simulation.hpp"
#include "magnetsim/core/field_solver.hpp"
#include "magnetsim/visualization/renderer.hpp"

#include <memory>
#include <string>
#include <vector>
#include <stdexcept>
#include <iostream>

namespace magnetsim {

struct Simulation::Impl {
    FieldSolver solver;
    std::unique_ptr<visualization::Renderer> renderer;
    std::vector<FieldLine> fieldLines;
    bool visualizationInitialized = false;
};

Simulation::Simulation() : pImpl(std::make_unique<Impl>()) {}

Simulation::~Simulation() = default;

SourceId Simulation::add_dipole(const Vector3d& position, const Vector3d& moment) {
    auto dipole = std::make_shared<MagneticDipole>(position, moment);
    return pImpl->solver.addSource(dipole);
}

SourceId Simulation::add_dipole(const Vector3d& position, double moment) {
    // Create a z-axis aligned dipole with the given scalar moment
    return add_dipole(position, Vector3d(0, 0, moment));
}

SourceId Simulation::add_wire(const std::vector<Vector3d>& endpoints, double current) {
    if (endpoints.size() != 2) {
        throw std::invalid_argument("Wire must have exactly 2 endpoints");
    }
    
    auto wire = std::make_shared<WireSegment>(endpoints[0], endpoints[1], current);
    return pImpl->solver.addSource(wire);
}

SourceId Simulation::import_stl_mesh(const std::string& filename, double current_density, 
                                   const Eigen::Affine3d& transform) {
    // This is a placeholder for STL mesh import functionality
    // We would need to implement a MeshSource class for this
    throw std::runtime_error("STL mesh import not implemented yet");
}

Vector3d Simulation::calculate_field(const Vector3d& position) const {
    return pImpl->solver.calculateField(position);
}

std::vector<FieldLine> Simulation::trace_field_lines(const std::vector<Vector3d>& seeds, 
                                                   const FieldLineTracingOptions& options) {
    pImpl->fieldLines = pImpl->solver.traceFieldLines(seeds, options);
    return pImpl->fieldLines;
}

std::vector<Vector3d> Simulation::seed_sphere(const Vector3d& center, double radius, int count) {
    return pImpl->solver.generateSeedPointsOnSphere(center, radius, count);
}

void Simulation::run(int window_width, int window_height) {
    // Initialize renderer if not already done
    if (!pImpl->visualizationInitialized) {
        pImpl->renderer = std::make_unique<visualization::Renderer>(window_width, window_height);
        if (!pImpl->renderer->initialize()) {
            throw std::runtime_error("Failed to initialize visualization");
        }
        pImpl->renderer->setSimulation(this);
        pImpl->visualizationInitialized = true;
    }
    
    // Make sure we have field lines to display
    if (pImpl->fieldLines.empty() && pImpl->solver.getSourceCount() > 0) {
        // Generate default field lines from a sphere around the origin
        auto seeds = seed_sphere(Vector3d(0, 0, 0), 0.5, 50);
        trace_field_lines(seeds);
    }
    
    // Set field lines in renderer
    pImpl->renderer->setFieldLines(pImpl->fieldLines);
    
    // Start the rendering loop
    pImpl->renderer->run();
}

bool Simulation::remove_source(SourceId id) {
    return pImpl->solver.removeSource(id);
}

void Simulation::clear_sources() {
    pImpl->solver.clearSources();
    pImpl->fieldLines.clear();
}

size_t Simulation::get_source_count() const {
    return pImpl->solver.getSourceCount();
}

} // namespace magnetsim 