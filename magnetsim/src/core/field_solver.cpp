#include "magnetsim/core/field_solver.hpp"
#include "magnetsim/common.hpp"

#include <vector>
#include <unordered_map>
#include <cmath>
#include <algorithm>
#include <random>

namespace magnetsim {

struct FieldSolver::Impl {
    std::unordered_map<SourceId, std::shared_ptr<MagneticSource>> sources;
    SourceId next_id = 1;
};

FieldSolver::FieldSolver() : pImpl(std::make_unique<Impl>()) {}

FieldSolver::~FieldSolver() = default;

SourceId FieldSolver::addSource(std::shared_ptr<MagneticSource> source) {
    SourceId id = pImpl->next_id++;
    pImpl->sources[id] = std::move(source);
    return id;
}

bool FieldSolver::removeSource(SourceId id) {
    return pImpl->sources.erase(id) > 0;
}

void FieldSolver::clearSources() {
    pImpl->sources.clear();
}

size_t FieldSolver::getSourceCount() const {
    return pImpl->sources.size();
}

Vector3d FieldSolver::calculateField(const Vector3d& position) const {
    Vector3d total_field = Vector3d::Zero();
    
    // Sum contributions from all sources
    for (const auto& [id, source] : pImpl->sources) {
        total_field += source->calculateField(position);
    }
    
    return total_field;
}

Vector3d FieldSolver::calculateFieldDirection(const Vector3d& position) const {
    Vector3d field = calculateField(position);
    double magnitude = field.norm();
    
    // Return normalized field or zero if magnitude is too small
    if (magnitude > 1e-10) {
        return field / magnitude;
    } else {
        return Vector3d::Zero();
    }
}

Vector3d FieldSolver::rungeKutta4Step(const Vector3d& position, double stepSize, bool forward) const {
    // Direction multiplier: forward or backward tracing
    double dir = forward ? 1.0 : -1.0;
    
    // RK4 implementation
    Vector3d k1 = calculateFieldDirection(position);
    Vector3d k2 = calculateFieldDirection(position + dir * stepSize * k1 * 0.5);
    Vector3d k3 = calculateFieldDirection(position + dir * stepSize * k2 * 0.5);
    Vector3d k4 = calculateFieldDirection(position + dir * stepSize * k3);
    
    // Weighted sum for next position
    Vector3d step = dir * stepSize * (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0;
    
    return position + step;
}

double FieldSolver::adaptiveStepSize(const Vector3d& position, double stepSize, 
                                 const FieldLineTracingOptions& options) const {
    // Get the field and magnitude at current position
    Vector3d field = calculateField(position);
    double magnitude = field.norm();
    
    // Calculate a scale factor based on field magnitude
    // Stronger fields require smaller steps for accuracy
    double scale = 1.0;
    if (magnitude > 1e-10) {
        // Calculate gradient approximation to estimate field curvature
        const double h = 0.01;
        Vector3d dx = Vector3d(h, 0, 0);
        Vector3d dy = Vector3d(0, h, 0);
        Vector3d dz = Vector3d(0, 0, h);
        
        Vector3d grad_x = (calculateField(position + dx) - calculateField(position - dx)) / (2 * h);
        Vector3d grad_y = (calculateField(position + dy) - calculateField(position - dy)) / (2 * h);
        Vector3d grad_z = (calculateField(position + dz) - calculateField(position - dz)) / (2 * h);
        
        // Estimate curvature based on gradient magnitude
        double grad_mag = std::sqrt(grad_x.squaredNorm() + grad_y.squaredNorm() + grad_z.squaredNorm());
        double curvature = grad_mag / magnitude;
        
        // Scale step size inversely with curvature
        if (curvature > 1e-10) {
            scale = std::min(1.0, options.accuracy / curvature);
        }
    }
    
    // Apply scaling to current step size
    double new_step = stepSize * scale;
    
    // Clamp to min/max step size
    new_step = std::max(options.minStepSize, std::min(options.maxStepSize, new_step));
    
    return new_step;
}

bool FieldSolver::shouldTerminateTracing(const Vector3d& position, int stepCount, double lineLength,
                                    double fieldMagnitude, const FieldLineTracingOptions& options) const {
    // Check termination conditions
    
    // 1. Field strength below threshold
    if (fieldMagnitude < options.terminationThreshold) {
        return true;
    }
    
    // 2. Maximum number of steps reached
    if (stepCount >= options.maxSteps) {
        return true;
    }
    
    // 3. Maximum line length reached
    if (lineLength > options.maxLength) {
        return true;
    }
    
    // 4. Custom boundary check
    if (options.boundaryCheck && options.boundaryCheck(position)) {
        return true;
    }
    
    return false;
}

FieldLine FieldSolver::traceFieldLine(const Vector3d& seed, const FieldLineTracingOptions& options) {
    FieldLine line;
    
    // Starting point
    Vector3d position = seed;
    Vector3d field = calculateField(position);
    double magnitude = field.norm();
    
    // Add initial point
    line.push_back({position.cast<float>(), field.cast<float>(), 
                    static_cast<float>(magnitude)});
    
    // If field is too weak at seed point, return early
    if (magnitude < options.terminationThreshold) {
        return line;
    }
    
    // Trace in both directions (forward and backward)
    for (bool forward : {true, false}) {
        // Reset to seed point for backward tracing
        if (!forward) {
            position = seed;
            field = calculateField(position);
            magnitude = field.norm();
        }
        
        double stepSize = options.stepSize;
        double lineLength = 0.0;
        int stepCount = 0;
        
        // Trace until termination condition is met
        while (!shouldTerminateTracing(position, stepCount, lineLength, magnitude, options)) {
            // Update step size if adaptive stepping is enabled
            if (options.minStepSize < options.maxStepSize) {
                stepSize = adaptiveStepSize(position, stepSize, options);
            }
            
            // Calculate next position using RK4
            Vector3d next_position = rungeKutta4Step(position, stepSize, forward);
            
            // Update line length
            lineLength += (next_position - position).norm();
            stepCount++;
            
            // Update position
            position = next_position;
            
            // Calculate field at new position
            field = calculateField(position);
            magnitude = field.norm();
            
            // Add point to line (for forward direction)
            // Prepend for backward direction to maintain order
            FieldLinePoint point = {position.cast<float>(), field.cast<float>(), 
                                    static_cast<float>(magnitude)};
            
            if (forward) {
                line.push_back(point);
            } else {
                line.insert(line.begin(), point);
            }
        }
    }
    
    return line;
}

std::vector<FieldLine> FieldSolver::traceFieldLines(const std::vector<Vector3d>& seeds, 
                                               const FieldLineTracingOptions& options) {
    std::vector<FieldLine> lines;
    lines.reserve(seeds.size());
    
    for (const auto& seed : seeds) {
        lines.push_back(traceFieldLine(seed, options));
    }
    
    return lines;
}

std::vector<Vector3d> FieldSolver::generateSeedPointsOnSphere(const Vector3d& center, 
                                                         double radius, 
                                                         int count) {
    std::vector<Vector3d> seeds;
    seeds.reserve(count);
    
    // Use Fibonacci sphere algorithm for uniform distribution on sphere
    const double golden_ratio = (1.0 + std::sqrt(5.0)) / 2.0;
    const double golden_angle = 2.0 * M_PI * (1.0 - 1.0 / golden_ratio);
    
    for (int i = 0; i < count; ++i) {
        double t = static_cast<double>(i) / count;
        double inclination = std::acos(1.0 - 2.0 * t);
        double azimuth = golden_angle * i;
        
        // Convert spherical coordinates to Cartesian
        double x = std::sin(inclination) * std::cos(azimuth);
        double y = std::sin(inclination) * std::sin(azimuth);
        double z = std::cos(inclination);
        
        // Add point on sphere
        seeds.push_back(center + radius * Vector3d(x, y, z));
    }
    
    return seeds;
}

} // namespace magnetsim 