#include <gtest/gtest.h>
#include "magnetsim/core/simulation.hpp"

#include <random>
#include <cmath>

namespace magnetsim {
namespace test {

// Constants
constexpr double MU0 = 4.0 * M_PI * 1e-7; // Vacuum permeability (H/m)

// Helper function to calculate analytical dipole field
Vector3d analyticalDipoleField(const Vector3d& position, const Vector3d& dipolePosition, const Vector3d& moment) {
    // Displacement vector
    Vector3d r = position - dipolePosition;
    double distance = r.norm();
    
    // Return zero for very close points to avoid singularity
    if (distance < 1e-10) {
        return Vector3d::Zero();
    }
    
    // Unit vector along r
    Vector3d r_hat = r / distance;
    
    // Calculate the magnetic field using the dipole formula
    // B = (μ0/4π) * (3(m·r̂)r̂ - m) / r³
    double dot_product = moment.dot(r_hat);
    double r3 = distance * distance * distance;
    
    Vector3d field = (MU0 / (4.0 * M_PI)) * ((3.0 * dot_product * r_hat - moment) / r3);
    
    return field;
}

// Test class for dipole field calculations
class DipoleTest : public ::testing::Test {
protected:
    Simulation sim;
    MagneticDipole dipole{Vector3d(0, 0, 0), Vector3d(0, 0, 1)}; // Unit z-axis dipole
    
    // Helper method to calculate relative error
    double relativeError(const Vector3d& calculated, const Vector3d& analytical) {
        double calcNorm = calculated.norm();
        double analNorm = analytical.norm();
        
        // Avoid division by zero
        if (analNorm < 1e-10) {
            return calcNorm < 1e-10 ? 0.0 : 1.0;
        }
        
        // Calculate relative error
        return (calculated - analytical).norm() / analNorm;
    }
};

// Test that dipole field matches analytical solution at a single point
TEST_F(DipoleTest, FieldAtSinglePoint) {
    // Point on the z-axis
    Vector3d position(0, 0, 1);
    
    // Calculate numerical field
    Vector3d numericalField = dipole.calculateField(position);
    
    // Calculate analytical field
    Vector3d analyticalField = analyticalDipoleField(position, Vector3d(0, 0, 0), Vector3d(0, 0, 1));
    
    // Check that the fields match with a tolerance
    EXPECT_NEAR(numericalField.x(), analyticalField.x(), 1e-10);
    EXPECT_NEAR(numericalField.y(), analyticalField.y(), 1e-10);
    EXPECT_NEAR(numericalField.z(), analyticalField.z(), 1e-10);
}

// Test that dipole field matches analytical solution at random points
TEST_F(DipoleTest, FieldAtRandomPoints) {
    // Random number generation
    std::mt19937 rng(42); // Fixed seed for reproducibility
    std::uniform_real_distribution<double> dist(-10.0, 10.0);
    
    // Number of test points
    const int numPoints = 1000;
    double totalRelativeError = 0.0;
    
    for (int i = 0; i < numPoints; ++i) {
        // Generate random point (excluding points too close to the dipole)
        Vector3d position;
        do {
            position = Vector3d(dist(rng), dist(rng), dist(rng));
        } while (position.norm() < 0.1);
        
        // Calculate numerical field
        Vector3d numericalField = dipole.calculateField(position);
        
        // Calculate analytical field
        Vector3d analyticalField = analyticalDipoleField(position, Vector3d(0, 0, 0), Vector3d(0, 0, 1));
        
        // Calculate relative error
        double error = relativeError(numericalField, analyticalField);
        totalRelativeError += error;
        
        // Check that the relative error is small
        EXPECT_LT(error, 1e-10);
    }
    
    // Check that the average relative error is small
    double avgRelativeError = totalRelativeError / numPoints;
    EXPECT_LT(avgRelativeError, 1e-12);
}

// Test that dipole field has the expected r^-3 scaling
TEST_F(DipoleTest, FieldScaling) {
    // Test along z-axis
    const double baseDistance = 1.0;
    Vector3d basePosition(0, 0, baseDistance);
    Vector3d baseField = dipole.calculateField(basePosition);
    
    // Check scaling at different distances
    for (int i = 2; i <= 10; ++i) {
        double distance = i * baseDistance;
        Vector3d position(0, 0, distance);
        Vector3d field = dipole.calculateField(position);
        
        // Field should scale as r^-3
        double expectedRatio = std::pow(baseDistance / distance, 3);
        double actualRatio = field.norm() / baseField.norm();
        
        EXPECT_NEAR(expectedRatio, actualRatio, 1e-10);
    }
}

// Test that the dipole field is symmetric about the xy-plane
TEST_F(DipoleTest, FieldSymmetry) {
    // Test points
    std::vector<Vector3d> points = {
        {1, 0, 1},
        {0, 1, 1},
        {1, 1, 1},
        {-1, 0, 1},
        {0, -1, 1},
        {-1, -1, 1}
    };
    
    for (const auto& point : points) {
        // Calculate field at point
        Vector3d field1 = dipole.calculateField(point);
        
        // Mirror point about xy-plane
        Vector3d mirrorPoint = point;
        mirrorPoint.z() = -mirrorPoint.z();
        
        // Calculate field at mirror point
        Vector3d field2 = dipole.calculateField(mirrorPoint);
        
        // Check that the x and y components are the same
        EXPECT_NEAR(field1.x(), field2.x(), 1e-10);
        EXPECT_NEAR(field1.y(), field2.y(), 1e-10);
        
        // Check that the z component is opposite
        EXPECT_NEAR(field1.z(), -field2.z(), 1e-10);
    }
}

} // namespace test
} // namespace magnetsim 