#pragma once

#include <cmath>

// Define M_PI if not available
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace magnetsim {
    // Common constants
    constexpr double MU0 = 4.0 * M_PI * 1e-7;  // Vacuum permeability (H/m)
} 