#pragma once

#include <memory>
#include <vector>
#include <string>

#include "magnetsim/core/simulation.hpp"

namespace magnetsim {
namespace gpu {

/**
 * @brief CUDA-accelerated field solver for magnetic simulations
 * 
 * This class implements GPU-accelerated magnetic field calculations and
 * field line tracing using CUDA. It provides the same interface as the
 * CPU-based field solver but with significantly improved performance.
 */
class CudaFieldSolver {
public:
    /**
     * @brief Constructor
     * @param deviceId CUDA device ID to use (-1 for auto-select)
     */
    explicit CudaFieldSolver(int deviceId = -1);
    ~CudaFieldSolver();

    /**
     * @brief Check if CUDA is available on the system
     * @return True if CUDA is available
     */
    static bool isCudaAvailable();

    /**
     * @brief Get the number of CUDA devices available
     * @return Number of CUDA devices
     */
    static int getDeviceCount();

    /**
     * @brief Get the name of a CUDA device
     * @param deviceId Device ID
     * @return Device name
     */
    static std::string getDeviceName(int deviceId);

    /**
     * @brief Add a magnetic source to the solver
     * @param source Shared pointer to a magnetic source
     * @return ID of the added source
     */
    SourceId addSource(std::shared_ptr<MagneticSource> source);

    /**
     * @brief Remove a source from the solver
     * @param id ID of the source to remove
     * @return True if the source was removed
     */
    bool removeSource(SourceId id);

    /**
     * @brief Clear all sources from the solver
     */
    void clearSources();

    /**
     * @brief Get the number of sources in the solver
     */
    size_t getSourceCount() const;

    /**
     * @brief Calculate the total magnetic field at multiple points (GPU accelerated)
     * @param positions Array of positions at which to calculate the field
     * @param count Number of positions
     * @param fields Output array of field vectors (must be pre-allocated)
     */
    void calculateFields(const Vector3d* positions, size_t count, Vector3d* fields);

    /**
     * @brief Calculate the total magnetic field at a single point
     * @param position The position at which to calculate the field
     * @return The magnetic field vector (in Tesla)
     */
    Vector3d calculateField(const Vector3d& position);

    /**
     * @brief Trace multiple field lines in parallel on the GPU
     * @param seeds Vector of seed points
     * @param options Tracing options
     * @return Vector of traced field lines
     */
    std::vector<FieldLine> traceFieldLines(const std::vector<Vector3d>& seeds, 
                                          const FieldLineTracingOptions& options);

    /**
     * @brief Generate seed points on a sphere surface (CPU implementation)
     * @param center Center of the sphere
     * @param radius Radius of the sphere
     * @param count Number of seed points to generate
     * @return Vector of seed points
     */
    std::vector<Vector3d> generateSeedPointsOnSphere(const Vector3d& center, 
                                                   double radius, 
                                                   int count);

    /**
     * @brief Synchronize GPU operations
     * 
     * Wait for all pending GPU operations to complete.
     */
    void synchronize();

    /**
     * @brief Get the current CUDA device ID
     * @return Current CUDA device ID
     */
    int getDeviceId() const;

    /**
     * @brief Set a different CUDA device
     * @param deviceId New CUDA device ID
     * @return True if successful
     */
    bool setDevice(int deviceId);

private:
    struct Impl;
    std::unique_ptr<Impl> pImpl;
};

} // namespace gpu
} // namespace magnetsim 