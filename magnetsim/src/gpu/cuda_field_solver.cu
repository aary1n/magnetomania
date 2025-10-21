#include "magnetsim/gpu/cuda_field_solver.hpp"
#include "magnetsim/common.hpp"

#include <unordered_map>
#include <vector>
#include <stdexcept>
#include <iostream>
#include <cmath>

#include <cuda_runtime.h>
#include <device_launch_parameters.h>

namespace magnetsim {
namespace gpu {

// CUDA error checking macro
#define CUDA_CHECK(call) do { \
    cudaError_t error = call; \
    if (error != cudaSuccess) { \
        std::cerr << "CUDA error in " << __FILE__ << " line " << __LINE__ << ": " \
                  << cudaGetErrorString(error) << std::endl; \
        throw std::runtime_error("CUDA error"); \
    } \
} while(0)

// Wrapper struct to pass source data to CUDA kernels
struct CudaMagneticDipole {
    double position[3];
    double moment[3];
};

struct CudaWireSegment {
    double start[3];
    double end[3];
    double current;
};

// Enum for source types
enum class SourceType {
    Dipole,
    Wire,
    Mesh
};

// Source data for the GPU
struct CudaSource {
    SourceType type;
    union {
        CudaMagneticDipole dipole;
        CudaWireSegment wire;
        // Add mesh data here when implemented
    };
};

// CUDA kernel for magnetic dipole field calculation
__device__ void calculateDipoleField(const CudaMagneticDipole& dipole, 
                                    const double* position, 
                                    double* field) {
    // Calculate displacement vector from dipole to field point
    double r[3] = {
        position[0] - dipole.position[0],
        position[1] - dipole.position[1],
        position[2] - dipole.position[2]
    };
    
    // Distance
    double r2 = r[0]*r[0] + r[1]*r[1] + r[2]*r[2];
    double distance = sqrt(r2);
    
    // Handle the case when position is too close to the dipole
    if (distance < 1e-10) {
        double mag = 1e6 / sqrt(dipole.moment[0]*dipole.moment[0] + 
                               dipole.moment[1]*dipole.moment[1] + 
                               dipole.moment[2]*dipole.moment[2]);
        field[0] += mag * dipole.moment[0];
        field[1] += mag * dipole.moment[1];
        field[2] += mag * dipole.moment[2];
        return;
    }
    
    // Unit vector along r
    double r_hat[3] = {
        r[0] / distance,
        r[1] / distance,
        r[2] / distance
    };
    
    // Dot product m·r̂
    double dot_product = dipole.moment[0] * r_hat[0] + 
                         dipole.moment[1] * r_hat[1] + 
                         dipole.moment[2] * r_hat[2];
    
    // Calculate the magnetic field using the dipole formula
    // B = (μ0/4π) * (3(m·r̂)r̂ - m) / r³
    double r3 = r2 * distance;
    double factor = (MU0 / (4.0 * M_PI)) / r3;
    
    field[0] += factor * (3.0 * dot_product * r_hat[0] - dipole.moment[0]);
    field[1] += factor * (3.0 * dot_product * r_hat[1] - dipole.moment[1]);
    field[2] += factor * (3.0 * dot_product * r_hat[2] - dipole.moment[2]);
}

// CUDA kernel for wire segment field calculation
__device__ void calculateWireField(const CudaWireSegment& wire, 
                                 const double* position, 
                                 double* field) {
    // Direction vector along the wire
    double dl[3] = {
        wire.end[0] - wire.start[0],
        wire.end[1] - wire.start[1],
        wire.end[2] - wire.start[2]
    };
    
    // Wire length
    double dl_length = sqrt(dl[0]*dl[0] + dl[1]*dl[1] + dl[2]*dl[2]);
    
    // Unit vector along the wire
    double dl_hat[3] = {
        dl[0] / dl_length,
        dl[1] / dl_length,
        dl[2] / dl_length
    };
    
    // Vectors from endpoints to field point
    double r1[3] = {
        position[0] - wire.start[0],
        position[1] - wire.start[1],
        position[2] - wire.start[2]
    };
    
    double r2[3] = {
        position[0] - wire.end[0],
        position[1] - wire.end[1],
        position[2] - wire.end[2]
    };
    
    // Distances from endpoints to field point
    double r1_mag = sqrt(r1[0]*r1[0] + r1[1]*r1[1] + r1[2]*r1[2]);
    double r2_mag = sqrt(r2[0]*r2[0] + r2[1]*r2[1] + r2[2]*r2[2]);
    
    // Prevent division by zero
    if (r1_mag < 1e-10 || r2_mag < 1e-10) {
        // Return a field perpendicular to the wire with a large magnitude
        double perp[3];
        
        // Cross product dl_hat × (0,0,1)
        perp[0] = dl_hat[1];
        perp[1] = -dl_hat[0];
        perp[2] = 0;
        
        // If perp is too small, use another vector
        double perp_mag = sqrt(perp[0]*perp[0] + perp[1]*perp[1] + perp[2]*perp[2]);
        if (perp_mag < 1e-6) {
            // Cross product dl_hat × (1,0,0)
            perp[0] = 0;
            perp[1] = dl_hat[2];
            perp[2] = -dl_hat[1];
            perp_mag = sqrt(perp[0]*perp[0] + perp[1]*perp[1] + perp[2]*perp[2]);
        }
        
        double sign = (wire.current > 0) ? 1.0 : -1.0;
        double field_mag = 1e6 * sign / perp_mag;
        
        field[0] += field_mag * perp[0];
        field[1] += field_mag * perp[1];
        field[2] += field_mag * perp[2];
        return;
    }
    
    // Cross product r1 × r2
    double cross[3] = {
        r1[1] * r2[2] - r1[2] * r2[1],
        r1[2] * r2[0] - r1[0] * r2[2],
        r1[0] * r2[1] - r1[1] * r2[0]
    };
    
    // Dot product r1 · r2
    double dot = r1[0]*r2[0] + r1[1]*r2[1] + r1[2]*r2[2];
    
    // Calculate the integral result
    double denom = r1_mag * r2_mag - dot;
    if (fabs(denom) < 1e-10) {
        return; // Avoid division by zero
    }
    
    double integral = 0.0;
    integral += dl_hat[0] * cross[0] / denom;
    integral += dl_hat[1] * cross[1] / denom;
    integral += dl_hat[2] * cross[2] / denom;
    
    // Direction of the field (normalization of dl × r1)
    double dir[3] = {
        dl_hat[1] * r1[2] - dl_hat[2] * r1[1],
        dl_hat[2] * r1[0] - dl_hat[0] * r1[2],
        dl_hat[0] * r1[1] - dl_hat[1] * r1[0]
    };
    
    double dir_mag = sqrt(dir[0]*dir[0] + dir[1]*dir[1] + dir[2]*dir[2]);
    if (dir_mag > 1e-10) {
        dir[0] /= dir_mag;
        dir[1] /= dir_mag;
        dir[2] /= dir_mag;
    } else {
        return; // Can't determine direction
    }
    
    // Calculate field (μ0 * I / 4π) * integral * dir
    double factor = (MU0 * wire.current / (4.0 * M_PI)) * integral;
    
    field[0] += factor * dir[0];
    field[1] += factor * dir[1];
    field[2] += factor * dir[2];
}

// CUDA kernel for calculating magnetic field from all sources
__global__ void calculateFieldsKernel(const CudaSource* sources, int sourceCount,
                                     const double* positions, double* fields,
                                     int pointCount) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= pointCount) return;
    
    // Initialize field to zero
    double field[3] = {0.0, 0.0, 0.0};
    
    // Get position for this thread
    const double* position = &positions[i * 3];
    
    // Sum contributions from all sources
    for (int j = 0; j < sourceCount; ++j) {
        const CudaSource& source = sources[j];
        
        switch (source.type) {
            case SourceType::Dipole:
                calculateDipoleField(source.dipole, position, field);
                break;
            case SourceType::Wire:
                calculateWireField(source.wire, position, field);
                break;
            // Add mesh handling when implemented
        }
    }
    
    // Write result to global memory
    fields[i * 3 + 0] = field[0];
    fields[i * 3 + 1] = field[1];
    fields[i * 3 + 2] = field[2];
}

// RK4 integration kernel for field line tracing
__global__ void rk4StepKernel(const CudaSource* sources, int sourceCount,
                            const double* positions, double* nextPositions,
                            double stepSize, int pointCount, bool forward) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= pointCount) return;
    
    // Direction multiplier: forward or backward tracing
    double dir = forward ? 1.0 : -1.0;
    
    // Get position for this thread
    const double* position = &positions[i * 3];
    double* nextPosition = &nextPositions[i * 3];
    
    // Temporary storage for RK4 steps
    double k1[3], k2[3], k3[3], k4[3];
    double temp[3];
    
    // Calculate k1 (field direction at current position)
    calculateFieldsKernel<<<1, 1>>>(sources, sourceCount, position, k1, 1);
    
    // Normalize k1
    double k1_mag = sqrt(k1[0]*k1[0] + k1[1]*k1[1] + k1[2]*k1[2]);
    if (k1_mag > 1e-10) {
        k1[0] /= k1_mag;
        k1[1] /= k1_mag;
        k1[2] /= k1_mag;
    } else {
        // No field, just return the original position
        nextPosition[0] = position[0];
        nextPosition[1] = position[1];
        nextPosition[2] = position[2];
        return;
    }
    
    // Calculate position for k2
    temp[0] = position[0] + dir * stepSize * k1[0] * 0.5;
    temp[1] = position[1] + dir * stepSize * k1[1] * 0.5;
    temp[2] = position[2] + dir * stepSize * k1[2] * 0.5;
    
    // Calculate k2
    calculateFieldsKernel<<<1, 1>>>(sources, sourceCount, temp, k2, 1);
    
    // Normalize k2
    double k2_mag = sqrt(k2[0]*k2[0] + k2[1]*k2[1] + k2[2]*k2[2]);
    if (k2_mag > 1e-10) {
        k2[0] /= k2_mag;
        k2[1] /= k2_mag;
        k2[2] /= k2_mag;
    } else {
        k2[0] = k1[0];
        k2[1] = k1[1];
        k2[2] = k1[2];
    }
    
    // Calculate position for k3
    temp[0] = position[0] + dir * stepSize * k2[0] * 0.5;
    temp[1] = position[1] + dir * stepSize * k2[1] * 0.5;
    temp[2] = position[2] + dir * stepSize * k2[2] * 0.5;
    
    // Calculate k3
    calculateFieldsKernel<<<1, 1>>>(sources, sourceCount, temp, k3, 1);
    
    // Normalize k3
    double k3_mag = sqrt(k3[0]*k3[0] + k3[1]*k3[1] + k3[2]*k3[2]);
    if (k3_mag > 1e-10) {
        k3[0] /= k3_mag;
        k3[1] /= k3_mag;
        k3[2] /= k3_mag;
    } else {
        k3[0] = k2[0];
        k3[1] = k2[1];
        k3[2] = k2[2];
    }
    
    // Calculate position for k4
    temp[0] = position[0] + dir * stepSize * k3[0];
    temp[1] = position[1] + dir * stepSize * k3[1];
    temp[2] = position[2] + dir * stepSize * k3[2];
    
    // Calculate k4
    calculateFieldsKernel<<<1, 1>>>(sources, sourceCount, temp, k4, 1);
    
    // Normalize k4
    double k4_mag = sqrt(k4[0]*k4[0] + k4[1]*k4[1] + k4[2]*k4[2]);
    if (k4_mag > 1e-10) {
        k4[0] /= k4_mag;
        k4[1] /= k4_mag;
        k4[2] /= k4_mag;
    } else {
        k4[0] = k3[0];
        k4[1] = k3[1];
        k4[2] = k3[2];
    }
    
    // Calculate next position using RK4 formula
    nextPosition[0] = position[0] + dir * stepSize * (k1[0] + 2*k2[0] + 2*k3[0] + k4[0]) / 6.0;
    nextPosition[1] = position[1] + dir * stepSize * (k1[1] + 2*k2[1] + 2*k3[1] + k4[1]) / 6.0;
    nextPosition[2] = position[2] + dir * stepSize * (k1[2] + 2*k2[2] + 2*k3[2] + k4[2]) / 6.0;
}

// Implementation of the CudaFieldSolver
struct CudaFieldSolver::Impl {
    std::unordered_map<SourceId, std::shared_ptr<MagneticSource>> sources;
    std::vector<CudaSource> cudaSources;
    CudaSource* d_sources = nullptr;
    int deviceId = -1;
    SourceId next_id = 1;
    bool dirty = true; // Flag to indicate that device data needs updating
    
    // Update the GPU source data if needed
    void updateDeviceData() {
        if (!dirty) return;
        
        // Free old data if it exists
        if (d_sources) {
            CUDA_CHECK(cudaFree(d_sources));
            d_sources = nullptr;
        }
        
        // Prepare CPU side data
        cudaSources.clear();
        cudaSources.reserve(sources.size());
        
        for (const auto& [id, source] : sources) {
            CudaSource cudaSource;
            
            if (auto dipole = std::dynamic_pointer_cast<MagneticDipole>(source)) {
                cudaSource.type = SourceType::Dipole;
                
                // Fill dipole data
                Vector3d pos = dipole->getPosition();
                Vector3d mom = dipole->calculateField(pos + Vector3d(0, 0, 1e6)) * 1e6; // Approximate
                
                cudaSource.dipole.position[0] = pos.x();
                cudaSource.dipole.position[1] = pos.y();
                cudaSource.dipole.position[2] = pos.z();
                
                cudaSource.dipole.moment[0] = mom.x();
                cudaSource.dipole.moment[1] = mom.y();
                cudaSource.dipole.moment[2] = mom.z();
            } 
            else if (auto wire = std::dynamic_pointer_cast<WireSegment>(source)) {
                cudaSource.type = SourceType::Wire;
                
                // Fill wire data
                Vector3d start = wire->getPosition() - Vector3d(0.5, 0, 0); // Approximate
                Vector3d end = wire->getPosition() + Vector3d(0.5, 0, 0);   // Approximate
                
                cudaSource.wire.start[0] = start.x();
                cudaSource.wire.start[1] = start.y();
                cudaSource.wire.start[2] = start.z();
                
                cudaSource.wire.end[0] = end.x();
                cudaSource.wire.end[1] = end.y();
                cudaSource.wire.end[2] = end.z();
                
                // Determine current by field direction
                Vector3d side = wire->getPosition() + Vector3d(0, 1, 0);
                Vector3d field = wire->calculateField(side);
                cudaSource.wire.current = field.norm();
                if (field.z() < 0) cudaSource.wire.current *= -1;
            }
            // Add mesh handling when implemented
            
            cudaSources.push_back(cudaSource);
        }
        
        // Allocate device memory
        if (!cudaSources.empty()) {
            CUDA_CHECK(cudaMalloc(&d_sources, cudaSources.size() * sizeof(CudaSource)));
            CUDA_CHECK(cudaMemcpy(d_sources, cudaSources.data(), 
                                 cudaSources.size() * sizeof(CudaSource), 
                                 cudaMemcpyHostToDevice));
        }
        
        dirty = false;
    }
};

CudaFieldSolver::CudaFieldSolver(int deviceId) : pImpl(std::make_unique<Impl>()) {
    // Check if CUDA is available
    int deviceCount = 0;
    cudaError_t error = cudaGetDeviceCount(&deviceCount);
    
    if (error != cudaSuccess || deviceCount == 0) {
        throw std::runtime_error("CUDA is not available on this system");
    }
    
    // Auto-select device if not specified
    if (deviceId < 0) {
        deviceId = 0; // Use first device by default
    } else if (deviceId >= deviceCount) {
        throw std::invalid_argument("Invalid CUDA device ID");
    }
    
    // Set device
    CUDA_CHECK(cudaSetDevice(deviceId));
    pImpl->deviceId = deviceId;
}

CudaFieldSolver::~CudaFieldSolver() {
    if (pImpl->d_sources) {
        cudaFree(pImpl->d_sources);
    }
}

bool CudaFieldSolver::isCudaAvailable() {
    int deviceCount = 0;
    cudaError_t error = cudaGetDeviceCount(&deviceCount);
    return (error == cudaSuccess && deviceCount > 0);
}

int CudaFieldSolver::getDeviceCount() {
    int deviceCount = 0;
    cudaError_t error = cudaGetDeviceCount(&deviceCount);
    return (error == cudaSuccess) ? deviceCount : 0;
}

std::string CudaFieldSolver::getDeviceName(int deviceId) {
    cudaDeviceProp prop;
    cudaError_t error = cudaGetDeviceProperties(&prop, deviceId);
    
    if (error != cudaSuccess) {
        return "Unknown";
    }
    
    return prop.name;
}

SourceId CudaFieldSolver::addSource(std::shared_ptr<MagneticSource> source) {
    SourceId id = pImpl->next_id++;
    pImpl->sources[id] = std::move(source);
    pImpl->dirty = true;
    return id;
}

bool CudaFieldSolver::removeSource(SourceId id) {
    bool removed = pImpl->sources.erase(id) > 0;
    if (removed) {
        pImpl->dirty = true;
    }
    return removed;
}

void CudaFieldSolver::clearSources() {
    pImpl->sources.clear();
    pImpl->dirty = true;
}

size_t CudaFieldSolver::getSourceCount() const {
    return pImpl->sources.size();
}

void CudaFieldSolver::calculateFields(const Vector3d* positions, size_t count, Vector3d* fields) {
    if (count == 0 || pImpl->sources.empty()) {
        return;
    }
    
    // Make sure GPU data is up to date
    pImpl->updateDeviceData();
    
    // Prepare device memory
    double* d_positions = nullptr;
    double* d_fields = nullptr;
    
    // Allocate device memory
    CUDA_CHECK(cudaMalloc(&d_positions, count * 3 * sizeof(double)));
    CUDA_CHECK(cudaMalloc(&d_fields, count * 3 * sizeof(double)));
    
    // Copy positions to device
    std::vector<double> h_positions(count * 3);
    for (size_t i = 0; i < count; ++i) {
        h_positions[i * 3 + 0] = positions[i].x();
        h_positions[i * 3 + 1] = positions[i].y();
        h_positions[i * 3 + 2] = positions[i].z();
    }
    
    CUDA_CHECK(cudaMemcpy(d_positions, h_positions.data(), 
                        count * 3 * sizeof(double), cudaMemcpyHostToDevice));
    
    // Initialize fields to zero
    CUDA_CHECK(cudaMemset(d_fields, 0, count * 3 * sizeof(double)));
    
    // Calculate block and grid dimensions
    const int blockSize = 256;
    const int gridSize = (count + blockSize - 1) / blockSize;
    
    // Launch kernel
    calculateFieldsKernel<<<gridSize, blockSize>>>(
        pImpl->d_sources, pImpl->cudaSources.size(),
        d_positions, d_fields, count
    );
    
    // Check for errors
    CUDA_CHECK(cudaGetLastError());
    
    // Copy results back to host
    std::vector<double> h_fields(count * 3);
    CUDA_CHECK(cudaMemcpy(h_fields.data(), d_fields, 
                        count * 3 * sizeof(double), cudaMemcpyDeviceToHost));
    
    // Convert to Vector3d
    for (size_t i = 0; i < count; ++i) {
        fields[i] = Vector3d(
            h_fields[i * 3 + 0],
            h_fields[i * 3 + 1],
            h_fields[i * 3 + 2]
        );
    }
    
    // Free device memory
    CUDA_CHECK(cudaFree(d_positions));
    CUDA_CHECK(cudaFree(d_fields));
}

Vector3d CudaFieldSolver::calculateField(const Vector3d& position) {
    Vector3d field;
    calculateFields(&position, 1, &field);
    return field;
}

std::vector<FieldLine> CudaFieldSolver::traceFieldLines(const std::vector<Vector3d>& seeds, 
                                                     const FieldLineTracingOptions& options) {
    std::vector<FieldLine> lines;
    lines.reserve(seeds.size());
    
    if (seeds.empty() || pImpl->sources.empty()) {
        return lines;
    }
    
    // Make sure GPU data is up to date
    pImpl->updateDeviceData();
    
    // Process each seed point
    for (const auto& seed : seeds) {
        FieldLine line;
        
        // Starting point
        Vector3d position = seed;
        Vector3d field = calculateField(position);
        double magnitude = field.norm();
        
        // Add initial point
        line.push_back({position.cast<float>(), field.cast<float>(), 
                       static_cast<float>(magnitude)});
        
        // If field is too weak at seed point, skip
        if (magnitude < options.terminationThreshold) {
            lines.push_back(line);
            continue;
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
            while (true) {
                // Check termination conditions
                if (magnitude < options.terminationThreshold ||
                    stepCount >= options.maxSteps ||
                    lineLength > options.maxLength ||
                    (options.boundaryCheck && options.boundaryCheck(position))) {
                    break;
                }
                
                // Update step size if adaptive stepping is enabled
                if (options.minStepSize < options.maxStepSize) {
                    // Simple adaptive step size based on field magnitude
                    double scale = std::min(1.0, options.accuracy / magnitude);
                    stepSize = std::max(options.minStepSize, 
                                     std::min(options.maxStepSize, stepSize * scale));
                }
                
                // Allocate device memory for positions
                double* d_positions = nullptr;
                double* d_nextPositions = nullptr;
                
                CUDA_CHECK(cudaMalloc(&d_positions, 3 * sizeof(double)));
                CUDA_CHECK(cudaMalloc(&d_nextPositions, 3 * sizeof(double)));
                
                // Copy current position to device
                double h_position[3] = {position.x(), position.y(), position.z()};
                CUDA_CHECK(cudaMemcpy(d_positions, h_position, 
                                   3 * sizeof(double), cudaMemcpyHostToDevice));
                
                // Launch RK4 step kernel
                rk4StepKernel<<<1, 1>>>(
                    pImpl->d_sources, pImpl->cudaSources.size(),
                    d_positions, d_nextPositions, stepSize, 1, forward
                );
                
                // Check for errors
                CUDA_CHECK(cudaGetLastError());
                
                // Copy next position back to host
                double h_nextPosition[3];
                CUDA_CHECK(cudaMemcpy(h_nextPosition, d_nextPositions, 
                                   3 * sizeof(double), cudaMemcpyDeviceToHost));
                
                // Free device memory
                CUDA_CHECK(cudaFree(d_positions));
                CUDA_CHECK(cudaFree(d_nextPositions));
                
                // Update position
                Vector3d nextPosition(h_nextPosition[0], h_nextPosition[1], h_nextPosition[2]);
                
                // Update line length
                lineLength += (nextPosition - position).norm();
                stepCount++;
                
                // Update position
                position = nextPosition;
                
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
        
        lines.push_back(line);
    }
    
    return lines;
}

std::vector<Vector3d> CudaFieldSolver::generateSeedPointsOnSphere(const Vector3d& center, 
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

void CudaFieldSolver::synchronize() {
    CUDA_CHECK(cudaDeviceSynchronize());
}

int CudaFieldSolver::getDeviceId() const {
    return pImpl->deviceId;
}

bool CudaFieldSolver::setDevice(int deviceId) {
    if (deviceId < 0 || deviceId >= getDeviceCount()) {
        return false;
    }
    
    cudaError_t error = cudaSetDevice(deviceId);
    if (error != cudaSuccess) {
        return false;
    }
    
    pImpl->deviceId = deviceId;
    return true;
}

} // namespace gpu
} // namespace magnetsim 