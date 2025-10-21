#pragma once

#include <memory>
#include <vector>
#include <functional>

#include <Eigen/Core>

#include "magnetsim/core/simulation.hpp"

namespace magnetsim {

/**
 * @brief Class responsible for solving magnetic field calculations
 * 
 * This class implements the numerical methods for computing magnetic fields
 * and tracing field lines using the Biot-Savart law and RK4 integration.
 */
class FieldSolver {
public:
    FieldSolver();
    ~FieldSolver();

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
     * @brief Calculate the total magnetic field at a point
     * @param position The position at which to calculate the field
     * @return The magnetic field vector (in Tesla)
     */
    Vector3d calculateField(const Vector3d& position) const;

    /**
     * @brief Trace a single field line from a seed point
     * @param seed Starting point for the field line
     * @param options Tracing options
     * @return The traced field line
     */
    FieldLine traceFieldLine(const Vector3d& seed, const FieldLineTracingOptions& options);

    /**
     * @brief Trace multiple field lines from seed points
     * @param seeds Vector of seed points
     * @param options Tracing options
     * @return Vector of traced field lines
     */
    std::vector<FieldLine> traceFieldLines(const std::vector<Vector3d>& seeds, 
                                          const FieldLineTracingOptions& options);

    /**
     * @brief Generate seed points on a sphere surface
     * @param center Center of the sphere
     * @param radius Radius of the sphere
     * @param count Number of seed points to generate
     * @return Vector of seed points
     */
    std::vector<Vector3d> generateSeedPointsOnSphere(const Vector3d& center, 
                                                   double radius, 
                                                   int count);

private:
    /**
     * @brief Implementation of the 4th-order Runge-Kutta method for field line integration
     * @param position Current position
     * @param stepSize Step size
     * @param forward Direction of tracing (true for forward, false for backward)
     * @return Next position
     */
    Vector3d rungeKutta4Step(const Vector3d& position, double stepSize, bool forward) const;

    /**
     * @brief Calculate the direction of the magnetic field (normalized)
     * @param position The position at which to calculate the field
     * @return Normalized direction vector of the field
     */
    Vector3d calculateFieldDirection(const Vector3d& position) const;

    /**
     * @brief Perform adaptive step size adjustment based on field curvature
     * @param position Current position
     * @param stepSize Current step size
     * @param options Tracing options
     * @return Adjusted step size
     */
    double adaptiveStepSize(const Vector3d& position, double stepSize, 
                           const FieldLineTracingOptions& options) const;

    /**
     * @brief Check if tracing should be terminated
     * @param position Current position
     * @param stepCount Current step count
     * @param lineLength Accumulated line length
     * @param fieldMagnitude Current field magnitude
     * @param options Tracing options
     * @return True if tracing should be terminated
     */
    bool shouldTerminateTracing(const Vector3d& position, int stepCount, double lineLength,
                               double fieldMagnitude, const FieldLineTracingOptions& options) const;

    struct Impl;
    std::unique_ptr<Impl> pImpl;
};

} // namespace magnetsim 