#pragma once

#include <memory>
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <functional>

#include <Eigen/Core>
#include <Eigen/Geometry>

namespace magnetsim {

/**
 * @brief Class for handling 3D points with double precision
 */
using Vector3d = Eigen::Vector3d;

/**
 * @brief Class for handling 3D points with single precision (for visualization)
 */
using Vector3f = Eigen::Vector3f;

/**
 * @brief An ID representing a magnetic field source
 */
using SourceId = std::size_t;

/**
 * @brief Represents a single point in the field line
 */
struct FieldLinePoint {
    Vector3f position; // Position of the point
    Vector3f field;    // Magnetic field vector at this point
    float magnitude;   // Magnitude of the field
};

/**
 * @brief Represents a traced field line
 */
using FieldLine = std::vector<FieldLinePoint>;

/**
 * @brief Base class for all magnetic field sources
 */
class MagneticSource {
public:
    virtual ~MagneticSource() = default;

    /**
     * @brief Calculate the magnetic field vector at the given position
     * @param position The position at which to calculate the field
     * @return The magnetic field vector at the position (in Tesla)
     */
    virtual Vector3d calculateField(const Vector3d& position) const = 0;
    
    /**
     * @brief Get the position of the source (center for dipoles, etc.)
     */
    virtual Vector3d getPosition() const = 0;
    
    /**
     * @brief Get the bounding radius of the source
     * @return Approximate bounding radius of the source
     */
    virtual double getBoundingRadius() const = 0;
};

/**
 * @brief Represents a magnetic dipole source
 */
class MagneticDipole : public MagneticSource {
public:
    /**
     * @brief Construct a new Magnetic Dipole
     * @param position Position of the dipole
     * @param moment Magnetic dipole moment vector (A⋅m²)
     */
    MagneticDipole(const Vector3d& position, const Vector3d& moment);
    
    Vector3d calculateField(const Vector3d& position) const override;
    Vector3d getPosition() const override;
    double getBoundingRadius() const override;

private:
    Vector3d position_; // Position of the dipole
    Vector3d moment_;   // Magnetic moment vector
    double radius_;     // Effective radius
};

/**
 * @brief Represents a straight current-carrying wire segment
 */
class WireSegment : public MagneticSource {
public:
    /**
     * @brief Construct a new Wire Segment
     * @param start Start point of the wire
     * @param end End point of the wire
     * @param current Current in Amperes (positive: conventional current flows from start to end)
     */
    WireSegment(const Vector3d& start, const Vector3d& end, double current);
    
    Vector3d calculateField(const Vector3d& position) const override;
    Vector3d getPosition() const override;
    double getBoundingRadius() const override;

private:
    Vector3d start_;    // Start point of the wire
    Vector3d end_;      // End point of the wire
    double current_;    // Current in Amperes
    Vector3d center_;   // Center of the wire segment
    double length_;     // Length of the wire segment
    double radius_;     // Effective radius
};

/**
 * @brief Options for field line tracing
 */
struct FieldLineTracingOptions {
    double stepSize = 0.01;                  // Initial step size
    double minStepSize = 0.001;              // Minimum step size
    double maxStepSize = 0.1;                // Maximum step size
    double accuracy = 1e-4;                  // Accuracy for adaptive step size
    double maxLength = 10.0;                 // Maximum length of a field line
    int maxSteps = 1000;                     // Maximum number of steps per line
    double terminationThreshold = 1e-5;      // Field magnitude below which to terminate tracing
    std::function<bool(const Vector3d&)> boundaryCheck = nullptr; // Custom boundary check function
};

/**
 * @brief Main simulation class for magnetic field calculations
 */
class Simulation {
public:
    Simulation();
    ~Simulation();
    
    /**
     * @brief Add a magnetic dipole to the simulation
     * @param position Position of the dipole
     * @param moment Magnetic moment (A⋅m²), can be a scalar (for z-axis aligned) or 3D vector
     * @return ID of the added source
     */
    SourceId add_dipole(const Vector3d& position, const Vector3d& moment);
    SourceId add_dipole(const Vector3d& position, double moment);
    
    /**
     * @brief Add a wire segment to the simulation
     * @param endpoints Vector containing the two endpoints of the wire
     * @param current Current in Amperes
     * @return ID of the added source
     */
    SourceId add_wire(const std::vector<Vector3d>& endpoints, double current);
    
    /**
     * @brief Import an STL mesh with surface current density
     * @param filename Path to the STL file
     * @param current_density Surface current density (A/m)
     * @param transform Optional transformation to apply to the mesh
     * @return ID of the added source
     */
    SourceId import_stl_mesh(const std::string& filename, double current_density, 
                           const Eigen::Affine3d& transform = Eigen::Affine3d::Identity());
    
    /**
     * @brief Calculate the magnetic field at a point
     * @param position The position at which to calculate the field
     * @return The magnetic field vector (in Tesla)
     */
    Vector3d calculate_field(const Vector3d& position) const;
    
    /**
     * @brief Trace field lines from seed points
     * @param seeds Vector of seed points
     * @param options Field line tracing options
     * @return Vector of traced field lines
     */
    std::vector<FieldLine> trace_field_lines(const std::vector<Vector3d>& seeds, 
                                            const FieldLineTracingOptions& options = {});
    
    /**
     * @brief Generate seed points on a sphere
     * @param center Center of the sphere
     * @param radius Radius of the sphere
     * @param count Number of seed points to generate
     * @return Vector of seed points
     */
    std::vector<Vector3d> seed_sphere(const Vector3d& center, double radius, int count);
    
    /**
     * @brief Run the simulation with interactive visualization
     * @param window_width Width of the window
     * @param window_height Height of the window
     */
    void run(int window_width = 1920, int window_height = 1080);
    
    /**
     * @brief Remove a source from the simulation
     * @param id ID of the source to remove
     * @return True if the source was removed
     */
    bool remove_source(SourceId id);
    
    /**
     * @brief Clear all sources from the simulation
     */
    void clear_sources();
    
    /**
     * @brief Get the number of sources in the simulation
     */
    size_t get_source_count() const;
    
private:
    struct Impl;
    std::unique_ptr<Impl> pImpl;
};

} // namespace magnetsim 