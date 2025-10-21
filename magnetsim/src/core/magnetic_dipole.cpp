#include "magnetsim/core/simulation.hpp"
#include "magnetsim/common.hpp"

#include <cmath>
#include <Eigen/Core>
#include <Eigen/Geometry>

namespace magnetsim {

MagneticDipole::MagneticDipole(const Vector3d& position, const Vector3d& moment)
    : position_(position), moment_(moment) {
    // Calculate an effective radius based on the magnitude of the moment
    // This is used for visualization and potential spatial partitioning
    radius_ = std::cbrt(moment_.norm() / (4.0 * M_PI / 3.0));
    
    // Ensure radius is at least a small positive value
    if (radius_ < 1e-6) {
        radius_ = 1e-6;
    }
}

Vector3d MagneticDipole::calculateField(const Vector3d& position) const {
    // Calculate displacement vector from dipole to field point
    Vector3d r = position - position_;
    
    // Distance
    double distance = r.norm();
    
    // Handle the case when position is too close to the dipole
    if (distance < 1e-10) {
        // Return a large but finite value along the moment direction
        return 1e6 * moment_.normalized();
    }
    
    // Unit vector along r
    Vector3d r_hat = r / distance;
    
    // Calculate the magnetic field using the dipole formula
    // B = (μ0/4π) * (3(m·r̂)r̂ - m) / r³
    double r3 = distance * distance * distance;
    double dot_product = moment_.dot(r_hat);
    
    Vector3d field = (MU0 / (4.0 * M_PI)) * 
                     ((3.0 * dot_product * r_hat - moment_) / r3);
    
    return field;
}

Vector3d MagneticDipole::getPosition() const {
    return position_;
}

double MagneticDipole::getBoundingRadius() const {
    return radius_;
}

} // namespace magnetsim 