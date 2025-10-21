#pragma once

#include <memory>
#include <vector>
#include <string>
#include <functional>

#include <Eigen/Core>
#include <Eigen/Geometry>

#include "magnetsim/core/simulation.hpp"

namespace magnetsim {
namespace visualization {

/**
 * @brief Camera settings for the 3D renderer
 */
struct CameraSettings {
    Vector3f position = Vector3f(0.0f, 0.0f, 5.0f);   // Camera position
    Vector3f target = Vector3f(0.0f, 0.0f, 0.0f);     // Look-at target
    Vector3f up = Vector3f(0.0f, 1.0f, 0.0f);         // Up vector
    float fov = 45.0f;                               // Field of view in degrees
    float nearPlane = 0.1f;                          // Near clipping plane
    float farPlane = 1000.0f;                        // Far clipping plane
};

/**
 * @brief Field line visualization settings
 */
struct FieldLineSettings {
    float lineWidth = 2.0f;                         // Width of field lines
    float lineOpacity = 0.8f;                       // Opacity of field lines
    bool colorByMagnitude = true;                   // Color lines by field magnitude
    Vector3f minColor = Vector3f(0.0f, 0.0f, 1.0f); // Color for minimum field strength
    Vector3f maxColor = Vector3f(1.0f, 0.0f, 0.0f); // Color for maximum field strength
    float minMagnitude = 0.0f;                      // Minimum field magnitude for color mapping
    float maxMagnitude = 1.0f;                      // Maximum field magnitude for color mapping
    bool autoRange = true;                          // Automatically determine min/max magnitude
};

/**
 * @brief Source visualization settings
 */
struct SourceSettings {
    bool showDipoles = true;                        // Show dipole sources
    bool showWires = true;                          // Show wire sources
    bool showMeshes = true;                         // Show STL mesh sources
    float dipoleScale = 1.0f;                       // Scale factor for dipole arrows
    float wireWidth = 3.0f;                         // Width of wire segments
    float meshOpacity = 0.5f;                       // Opacity of mesh surfaces
    Vector3f dipoleColor = Vector3f(0.0f, 1.0f, 0.0f); // Color for dipoles
    Vector3f wireColor = Vector3f(1.0f, 1.0f, 0.0f);  // Color for wires
    Vector3f meshColor = Vector3f(0.8f, 0.8f, 0.8f);  // Color for meshes
};

/**
 * @brief Vector field visualization settings
 */
struct VectorFieldSettings {
    bool enabled = false;                           // Enable vector field visualization
    int gridResolution = 10;                        // Grid resolution in each dimension
    float arrowScale = 1.0f;                        // Scale factor for arrows
    float minArrowSize = 0.1f;                      // Minimum arrow size
    float maxArrowSize = 1.0f;                      // Maximum arrow size
    Vector3f gridMin = Vector3f(-1.0f, -1.0f, -1.0f); // Minimum grid coordinates
    Vector3f gridMax = Vector3f(1.0f, 1.0f, 1.0f);   // Maximum grid coordinates
    bool colorByMagnitude = true;                   // Color arrows by field magnitude
    bool normalizeArrows = false;                   // Normalize arrow lengths
};

/**
 * @brief Global visualization settings
 */
struct VisualizationSettings {
    CameraSettings camera;                          // Camera settings
    FieldLineSettings fieldLines;                   // Field line settings
    SourceSettings sources;                         // Source settings
    VectorFieldSettings vectorField;                // Vector field settings
    Vector3f backgroundColor = Vector3f(0.1f, 0.1f, 0.1f); // Background color
    bool showAxes = true;                           // Show coordinate axes
    bool showGrid = true;                           // Show grid
    float gridSize = 10.0f;                         // Grid size
    float gridSpacing = 1.0f;                       // Grid line spacing
    Vector3f gridColor = Vector3f(0.5f, 0.5f, 0.5f); // Grid color
    float ambientLight = 0.3f;                      // Ambient light intensity
    Vector3f lightDirection = Vector3f(1.0f, 1.0f, 1.0f); // Directional light
};

/**
 * @brief User interface callback type
 */
using UICallback = std::function<void(VisualizationSettings&)>;

/**
 * @brief 3D renderer for magnetic field visualization
 */
class Renderer {
public:
    /**
     * @brief Constructor
     * @param width Window width
     * @param height Window height
     * @param title Window title
     */
    Renderer(int width, int height, const std::string& title = "MagnetSim");
    ~Renderer();

    /**
     * @brief Initialize the renderer
     * @return True if initialization was successful
     */
    bool initialize();

    /**
     * @brief Set the simulation to visualize
     * @param simulation Pointer to the simulation
     */
    void setSimulation(const Simulation* simulation);

    /**
     * @brief Update field lines from the simulation
     */
    void updateFieldLines();

    /**
     * @brief Set field lines directly
     * @param fieldLines Vector of field lines
     */
    void setFieldLines(const std::vector<FieldLine>& fieldLines);

    /**
     * @brief Set the visualization settings
     * @param settings New settings
     */
    void setSettings(const VisualizationSettings& settings);

    /**
     * @brief Get the current visualization settings
     * @return Current settings
     */
    const VisualizationSettings& getSettings() const;

    /**
     * @brief Set a custom UI callback
     * @param callback Function to call for rendering custom UI
     */
    void setUICallback(UICallback callback);

    /**
     * @brief Start the rendering loop
     * 
     * This function blocks until the window is closed.
     */
    void run();

    /**
     * @brief Take a screenshot
     * @param filename Output filename (PNG)
     * @return True if successful
     */
    bool takeScreenshot(const std::string& filename);

    /**
     * @brief Check if the window should close
     * @return True if the window should close
     */
    bool shouldClose() const;

    /**
     * @brief Close the window
     */
    void close();

    /**
     * @brief Render a single frame
     * 
     * This is useful for integration with existing applications.
     */
    void renderFrame();

    /**
     * @brief Set the window size
     * @param width New window width
     * @param height New window height
     */
    void setWindowSize(int width, int height);

    /**
     * @brief Get the window width
     * @return Window width
     */
    int getWidth() const;

    /**
     * @brief Get the window height
     * @return Window height
     */
    int getHeight() const;

private:
    struct Impl;
    std::unique_ptr<Impl> pImpl;
};

} // namespace visualization
} // namespace magnetsim 