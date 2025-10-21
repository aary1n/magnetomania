#include "magnetsim/core/simulation.hpp"
#include "magnetsim/common.hpp"

#include <cmath>
#include <Eigen/Core>
#include <Eigen/Geometry>

namespace magnetsim {

WireSegment::WireSegment(const Vector3d& start, const Vector3d& end, double current)
    : start_(start), end_(end), current_(current) {
    // Calculate center point and length
    center_ = (start_ + end_) * 0.5;
    length_ = (end_ - start_).norm();
    
    // Calculate bounding radius (half length + small margin)
    radius_ = length_ * 0.5 + 1e-6;
}

Vector3d WireSegment::calculateField(const Vector3d& position) const {
    // Implementation of the Biot-Savart law for a straight wire segment
    // B = (μ0 * I / 4π) * integral[(dl × r) / |r|³]

    // Direction vector along the wire
    Vector3d dl = end_ - start_;
    Vector3d dl_hat = dl.normalized();
    
    // Vectors from endpoints to field point
    Vector3d r1 = position - start_;
    Vector3d r2 = position - end_;
    
    // Distances from endpoints to field point
    double r1_mag = r1.norm();
    double r2_mag = r2.norm();
    
    // Prevent division by zero (if field point is on the wire)
    if (r1_mag < 1e-10 || r2_mag < 1e-10) {
        // Return a field perpendicular to the wire with a large magnitude
        Vector3d perp = dl_hat.cross(Vector3d(0, 0, 1));
        if (perp.norm() < 1e-6) {
            // If dl is along z-axis, use x-axis for cross product
            perp = dl_hat.cross(Vector3d(1, 0, 0));
        }
        return 1e6 * perp.normalized() * (current_ > 0 ? 1.0 : -1.0);
    }
    
    // Calculate the magnetic field using the finite wire segment formula
    // Projection of r1 onto dl (to find closest approach)
    double proj = r1.dot(dl_hat);
    
    // Handle case where field point is colinear with wire
    if (std::abs(r1_mag*r1_mag - proj*proj) < 1e-10*length_*length_) {
        // Return a radial field with direction based on right-hand rule
        Vector3d perp = Vector3d(0, 0, 1).cross(dl_hat);
        if (perp.norm() < 1e-6) {
            perp = Vector3d(1, 0, 0).cross(dl_hat);
        }
        return 1e-3 * perp.normalized() * current_; // Small but non-zero
    }
    
    // Calculate cos(angle) between r1 and r2
    double cos_angle = r1.dot(r2) / (r1_mag * r2_mag);
    
    // Clamp to valid range to avoid numerical issues
    cos_angle = std::max(-1.0, std::min(1.0, cos_angle));
    
    // Calculate the integral result
    double integral = dl_hat.dot((r1.cross(r2)) / (r1_mag * r2_mag - r1.dot(r2)));
    
    // Calculate cross product of dl and r1 (normalized)
    Vector3d cross_dir = dl_hat.cross(r1).normalized();
    
    // Calculate field (μ0 * I / 4π) * integral
    Vector3d field = (MU0 * current_ / (4.0 * M_PI)) * integral * cross_dir;
    
    return field;
}

Vector3d WireSegment::getPosition() const {
    return center_;
}

double WireSegment::getBoundingRadius() const {
    return radius_;
}

} // namespace magnetsim 