#include <glad/glad.h>
#include <GLFW/glfw3.h>
#include <glm/glm.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>

#include <iostream>
#include <vector>
#include <string>
#include <memory>
#include <algorithm>
#include <cmath>

#include "magnetsim/visualization/renderer.hpp"
#include "magnetsim/core/simulation.hpp"

namespace magnetsim {
namespace visualization {

// Vertex shader for field lines
const char* lineVertexShaderSrc = R"(
#version 460 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aColor;

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;

out vec3 vertexColor;

void main() {
    gl_Position = projection * view * model * vec4(aPos, 1.0);
    vertexColor = aColor;
}
)";

// Fragment shader for field lines
const char* lineFragmentShaderSrc = R"(
#version 460 core
in vec3 vertexColor;
out vec4 FragColor;

uniform float opacity;

void main() {
    FragColor = vec4(vertexColor, opacity);
}
)";

// Vertex shader for solid objects (dipoles, wires, etc.)
const char* solidVertexShaderSrc = R"(
#version 460 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
uniform vec3 viewPos;
uniform vec3 lightDir;
uniform vec3 objectColor;
uniform float ambientStrength;

out vec3 FragPos;
out vec3 Normal;
out vec3 Color;

void main() {
    FragPos = vec3(model * vec4(aPos, 1.0));
    Normal = mat3(transpose(inverse(model))) * aNormal;
    Color = objectColor;
    
    gl_Position = projection * view * model * vec4(aPos, 1.0);
}
)";

// Fragment shader for solid objects
const char* solidFragmentShaderSrc = R"(
#version 460 core
in vec3 FragPos;
in vec3 Normal;
in vec3 Color;

uniform vec3 viewPos;
uniform vec3 lightDir;
uniform float ambientStrength;
uniform float opacity;

out vec4 FragColor;

void main() {
    // Ambient
    vec3 ambient = ambientStrength * Color;
    
    // Diffuse
    vec3 norm = normalize(Normal);
    vec3 lightDirection = normalize(-lightDir);
    float diff = max(dot(norm, lightDirection), 0.0);
    vec3 diffuse = diff * Color;
    
    // Specular
    vec3 viewDir = normalize(viewPos - FragPos);
    vec3 reflectDir = reflect(-lightDirection, norm);
    float spec = pow(max(dot(viewDir, reflectDir), 0.0), 32);
    vec3 specular = 0.5 * spec * vec3(1.0, 1.0, 1.0);
    
    vec3 result = ambient + diffuse + specular;
    FragColor = vec4(result, opacity);
}
)";

// Grid vertex shader
const char* gridVertexShaderSrc = R"(
#version 460 core
layout (location = 0) in vec3 aPos;

uniform mat4 view;
uniform mat4 projection;

out vec3 Position;

void main() {
    Position = aPos;
    gl_Position = projection * view * vec4(aPos, 1.0);
}
)";

// Grid fragment shader
const char* gridFragmentShaderSrc = R"(
#version 460 core
in vec3 Position;
out vec4 FragColor;

uniform vec3 gridColor;
uniform float gridSize;
uniform float gridSpacing;

void main() {
    // Compute grid lines
    vec2 coord = Position.xz;
    vec2 grid = abs(fract(coord / gridSpacing - 0.5) - 0.5) / fwidth(coord) * gridSpacing;
    float line = min(grid.x, grid.y);
    
    // Calculate alpha
    float alpha = 1.0 - min(line, 1.0);
    
    // Highlight axes
    if (abs(Position.x) < 0.01 || abs(Position.z) < 0.01) {
        alpha = 1.0;
    }
    
    // Fade out with distance
    float dist = length(Position) / gridSize;
    alpha *= max(0.0, 1.0 - dist * dist);
    
    // Output color
    FragColor = vec4(gridColor, alpha * 0.5);
}
)";

// Text vertex shader
const char* textVertexShaderSrc = R"(
#version 460 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCoord;

out vec2 TexCoord;

void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
    TexCoord = aTexCoord;
}
)";

// Text fragment shader
const char* textFragmentShaderSrc = R"(
#version 460 core
in vec2 TexCoord;
out vec4 FragColor;

uniform vec3 textColor;

void main() {
    // Simple solid color for the text placeholders
    FragColor = vec4(textColor, 0.8);
}
)";

// Helper function to compile shaders
GLuint compileShader(const char* source, GLenum type) {
    GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    
    // Check compilation
    GLint success;
    GLchar infoLog[512];
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (!success) {
        glGetShaderInfoLog(shader, 512, nullptr, infoLog);
        std::cerr << "Shader compilation error: " << infoLog << std::endl;
        throw std::runtime_error("Shader compilation failed");
    }
    
    return shader;
}

// Helper function to create shader program
GLuint createShaderProgram(const char* vertexSrc, const char* fragmentSrc) {
    GLuint vertexShader = compileShader(vertexSrc, GL_VERTEX_SHADER);
    GLuint fragmentShader = compileShader(fragmentSrc, GL_FRAGMENT_SHADER);
    
    GLuint program = glCreateProgram();
    glAttachShader(program, vertexShader);
    glAttachShader(program, fragmentShader);
    glLinkProgram(program);
    
    // Check linking
    GLint success;
    GLchar infoLog[512];
    glGetProgramiv(program, GL_LINK_STATUS, &success);
    if (!success) {
        glGetProgramInfoLog(program, 512, nullptr, infoLog);
        std::cerr << "Shader program linking error: " << infoLog << std::endl;
        throw std::runtime_error("Shader program linking failed");
    }
    
    // Cleanup
    glDeleteShader(vertexShader);
    glDeleteShader(fragmentShader);
    
    return program;
}

// GLFW error callback
void glfwErrorCallback(int error, const char* description) {
    std::cerr << "GLFW Error " << error << ": " << description << std::endl;
}

struct Renderer::Impl {
    // Window and context
    GLFWwindow* window = nullptr;
    int width = 0;
    int height = 0;
    std::string title;
    
    // Shader programs
    GLuint lineShaderProgram = 0;
    GLuint solidShaderProgram = 0;
    GLuint gridShaderProgram = 0;
    GLuint textShaderProgram = 0;
    
    // Buffers for field lines
    GLuint lineVAO = 0;
    GLuint lineVBO = 0;
    std::vector<float> lineData;
    
    // Buffers for grid
    GLuint gridVAO = 0;
    GLuint gridVBO = 0;
    
    // Buffers for sources
    GLuint dipoleVAO = 0;
    GLuint dipoleVBO = 0;
    GLuint wireVAO = 0;
    GLuint wireVBO = 0;
    
    // Buffers for sidebar
    GLuint sidebarVAO = 0;
    GLuint sidebarVBO = 0;
    
    // Camera state
    float cameraDistance = 5.0f;
    float cameraYaw = -90.0f;   // Angles in degrees
    float cameraPitch = 0.0f;   // Angles in degrees
    glm::vec3 cameraTarget = glm::vec3(0.0f);
    glm::vec3 cameraPosition = glm::vec3(0.0f, 0.0f, 5.0f);
    glm::vec3 cameraUp = glm::vec3(0.0f, 1.0f, 0.0f);
    
    // Mouse state
    bool firstMouse = true;
    float lastX = 0.0f;
    float lastY = 0.0f;
    bool mousePressed = false;
    
    // Field data
    std::vector<FieldLine> fieldLines;
    
    // Simulation reference
    const Simulation* simulation = nullptr;
    
    // Settings
    VisualizationSettings settings;
    
    // UI callback
    UICallback uiCallback = nullptr;
    
    // Help sidebar state
    bool showHelpSidebar = true;
    
    // Initialize OpenGL
    bool initializeGL() {
        // Set GLFW error callback
        glfwSetErrorCallback(glfwErrorCallback);
        
        // Initialize GLFW
        if (!glfwInit()) {
            std::cerr << "Failed to initialize GLFW" << std::endl;
            return false;
        }
        
        // Configure GLFW
        glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 4);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 6);
        glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
        glfwWindowHint(GLFW_SAMPLES, 4); // Anti-aliasing
        
        // Create window
        window = glfwCreateWindow(width, height, title.c_str(), nullptr, nullptr);
        if (!window) {
            std::cerr << "Failed to create GLFW window" << std::endl;
            glfwTerminate();
            return false;
        }
        
        // Set context
        glfwMakeContextCurrent(window);
        
        // Initialize GLAD
        if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress)) {
            std::cerr << "Failed to initialize GLAD" << std::endl;
            return false;
        }
        
        // Set viewport
        glViewport(0, 0, width, height);
        
        // Enable depth testing
        glEnable(GL_DEPTH_TEST);
        
        // Enable anti-aliasing
        glEnable(GL_MULTISAMPLE);
        
        // Enable blending
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        
        // Enable line smoothing
        glEnable(GL_LINE_SMOOTH);
        
        // Set callbacks
        glfwSetWindowUserPointer(window, this);
        
        glfwSetFramebufferSizeCallback(window, [](GLFWwindow* window, int width, int height) {
            Impl* impl = static_cast<Impl*>(glfwGetWindowUserPointer(window));
            impl->width = width;
            impl->height = height;
            glViewport(0, 0, width, height);
        });
        
        glfwSetMouseButtonCallback(window, [](GLFWwindow* window, int button, int action, int mods) {
            Impl* impl = static_cast<Impl*>(glfwGetWindowUserPointer(window));
            if (button == GLFW_MOUSE_BUTTON_LEFT) {
                if (action == GLFW_PRESS) {
                    impl->mousePressed = true;
                    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
                } else if (action == GLFW_RELEASE) {
                    impl->mousePressed = false;
                    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                }
            }
        });
        
        glfwSetCursorPosCallback(window, [](GLFWwindow* window, double xpos, double ypos) {
            Impl* impl = static_cast<Impl*>(glfwGetWindowUserPointer(window));
            
            if (!impl->mousePressed) return;
            
            if (impl->firstMouse) {
                impl->lastX = static_cast<float>(xpos);
                impl->lastY = static_cast<float>(ypos);
                impl->firstMouse = false;
                return;
            }
            
            float xoffset = static_cast<float>(xpos - impl->lastX);
            float yoffset = static_cast<float>(impl->lastY - ypos);
            impl->lastX = static_cast<float>(xpos);
            impl->lastY = static_cast<float>(ypos);
            
            // Adjust sensitivity
            const float sensitivity = 0.1f;
            xoffset *= sensitivity;
            yoffset *= sensitivity;
            
            // Update camera angles
            impl->cameraYaw += xoffset;
            impl->cameraPitch += yoffset;
            
            // Clamp pitch to avoid flipping
            impl->cameraPitch = std::max(-89.0f, std::min(89.0f, impl->cameraPitch));
            
            // Update camera position
            glm::vec3 front;
            front.x = cos(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
            front.y = sin(glm::radians(impl->cameraPitch));
            front.z = sin(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
            glm::vec3 direction = glm::normalize(front);
            impl->cameraPosition = impl->cameraTarget - direction * impl->cameraDistance;
        });
        
        glfwSetScrollCallback(window, [](GLFWwindow* window, double xoffset, double yoffset) {
            Impl* impl = static_cast<Impl*>(glfwGetWindowUserPointer(window));
            impl->cameraDistance -= static_cast<float>(yoffset) * 0.5f;
            impl->cameraDistance = std::max(1.0f, std::min(20.0f, impl->cameraDistance));
            
            // Update camera position
            glm::vec3 front;
            front.x = cos(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
            front.y = sin(glm::radians(impl->cameraPitch));
            front.z = sin(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
            glm::vec3 direction = glm::normalize(front);
            impl->cameraPosition = impl->cameraTarget - direction * impl->cameraDistance;
        });
        
        // Add key callback for handling keyboard input
        glfwSetKeyCallback(window, [](GLFWwindow* window, int key, int scancode, int action, int mods) {
            Impl* impl = static_cast<Impl*>(glfwGetWindowUserPointer(window));
            
            if (action == GLFW_PRESS || action == GLFW_REPEAT) {
                switch (key) {
                    case GLFW_KEY_ESCAPE:
                        glfwSetWindowShouldClose(window, GLFW_TRUE);
                        break;
                    case GLFW_KEY_R:
                        // Reset camera
                        impl->cameraDistance = 5.0f;
                        impl->cameraYaw = -90.0f;
                        impl->cameraPitch = 0.0f;
                        impl->cameraTarget = glm::vec3(0.0f);
                        
                        // Update camera position
                        glm::vec3 front;
                        front.x = cos(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
                        front.y = sin(glm::radians(impl->cameraPitch));
                        front.z = sin(glm::radians(impl->cameraYaw)) * cos(glm::radians(impl->cameraPitch));
                        glm::vec3 direction = glm::normalize(front);
                        impl->cameraPosition = impl->cameraTarget - direction * impl->cameraDistance;
                        break;
                    case GLFW_KEY_G:
                        // Toggle grid
                        impl->settings.showGrid = !impl->settings.showGrid;
                        break;
                    case GLFW_KEY_A:
                        // Toggle axes
                        impl->settings.showAxes = !impl->settings.showAxes;
                        break;
                    case GLFW_KEY_H:
                        // Toggle help sidebar
                        impl->showHelpSidebar = !impl->showHelpSidebar;
                        break;
                }
            }
        });
        
        // Create shaders
        lineShaderProgram = createShaderProgram(lineVertexShaderSrc, lineFragmentShaderSrc);
        solidShaderProgram = createShaderProgram(solidVertexShaderSrc, solidFragmentShaderSrc);
        gridShaderProgram = createShaderProgram(gridVertexShaderSrc, gridFragmentShaderSrc);
        textShaderProgram = createShaderProgram(textVertexShaderSrc, textFragmentShaderSrc);
        
        // Initialize grid
        initializeGrid();
        
        // Initialize sidebar
        initializeSidebar();
        
        return true;
    }
    
    // Initialize grid
    void initializeGrid() {
        // Create grid data
        const float size = 10.0f;
        const int divs = 20;
        std::vector<float> gridVertices = {
            -size, 0.0f, -size,
            -size, 0.0f, size,
            size, 0.0f, -size,
            size, 0.0f, size
        };
        
        // Create buffers
        glGenVertexArrays(1, &gridVAO);
        glGenBuffers(1, &gridVBO);
        
        glBindVertexArray(gridVAO);
        glBindBuffer(GL_ARRAY_BUFFER, gridVBO);
        glBufferData(GL_ARRAY_BUFFER, gridVertices.size() * sizeof(float), gridVertices.data(), GL_STATIC_DRAW);
        
        // Set vertex attributes
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 3 * sizeof(float), (void*)0);
        glEnableVertexAttribArray(0);
        
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        glBindVertexArray(0);
    }
    
    // Initialize sidebar
    void initializeSidebar() {
        // Create a simple quad in the top-right corner for the sidebar background
        float sidebarVertices[] = {
            // positions        // texture coords
             0.7f,  1.0f,       0.0f, 0.0f,  // top right
             0.7f,  0.0f,       0.0f, 1.0f,  // bottom right
             1.0f,  0.0f,       1.0f, 1.0f,  // bottom left
             1.0f,  1.0f,       1.0f, 0.0f   // top left
        };
        
        // Create buffers
        glGenVertexArrays(1, &sidebarVAO);
        glGenBuffers(1, &sidebarVBO);
        
        glBindVertexArray(sidebarVAO);
        glBindBuffer(GL_ARRAY_BUFFER, sidebarVBO);
        glBufferData(GL_ARRAY_BUFFER, sizeof(sidebarVertices), sidebarVertices, GL_STATIC_DRAW);
        
        // Position attribute
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(float), (void*)0);
        glEnableVertexAttribArray(0);
        
        // Texture coordinate attribute
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(float), (void*)(2 * sizeof(float)));
        glEnableVertexAttribArray(1);
        
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        glBindVertexArray(0);
    }
    
    // Update field line buffers
    void updateFieldLineBuffers() {
        // Generate line data
        lineData.clear();
        
        for (const auto& line : fieldLines) {
            if (line.size() < 2) continue;
            
            // Find min/max magnitude for color mapping
            float minMag = line[0].magnitude;
            float maxMag = line[0].magnitude;
            
            if (settings.fieldLines.autoRange) {
                for (const auto& point : line) {
                    minMag = std::min(minMag, point.magnitude);
                    maxMag = std::max(maxMag, point.magnitude);
                }
            } else {
                minMag = settings.fieldLines.minMagnitude;
                maxMag = settings.fieldLines.maxMagnitude;
            }
            
            // Ensure we don't divide by zero
            if (maxMag - minMag < 1e-6f) {
                maxMag = minMag + 1e-6f;
            }
            
            // Add line segments
            for (size_t i = 0; i < line.size() - 1; ++i) {
                // First point
                lineData.push_back(line[i].position.x());
                lineData.push_back(line[i].position.y());
                lineData.push_back(line[i].position.z());
                
                // Color for first point
                if (settings.fieldLines.colorByMagnitude) {
                    float t = (line[i].magnitude - minMag) / (maxMag - minMag);
                    glm::vec3 color = glm::mix(
                        glm::vec3(settings.fieldLines.minColor.x(), settings.fieldLines.minColor.y(), settings.fieldLines.minColor.z()),
                        glm::vec3(settings.fieldLines.maxColor.x(), settings.fieldLines.maxColor.y(), settings.fieldLines.maxColor.z()),
                        t
                    );
                    lineData.push_back(color.r);
                    lineData.push_back(color.g);
                    lineData.push_back(color.b);
                } else {
                    // Default color (white)
                    lineData.push_back(1.0f);
                    lineData.push_back(1.0f);
                    lineData.push_back(1.0f);
                }
                
                // Second point
                lineData.push_back(line[i+1].position.x());
                lineData.push_back(line[i+1].position.y());
                lineData.push_back(line[i+1].position.z());
                
                // Color for second point
                if (settings.fieldLines.colorByMagnitude) {
                    float t = (line[i+1].magnitude - minMag) / (maxMag - minMag);
                    glm::vec3 color = glm::mix(
                        glm::vec3(settings.fieldLines.minColor.x(), settings.fieldLines.minColor.y(), settings.fieldLines.minColor.z()),
                        glm::vec3(settings.fieldLines.maxColor.x(), settings.fieldLines.maxColor.y(), settings.fieldLines.maxColor.z()),
                        t
                    );
                    lineData.push_back(color.r);
                    lineData.push_back(color.g);
                    lineData.push_back(color.b);
                } else {
                    // Default color (white)
                    lineData.push_back(1.0f);
                    lineData.push_back(1.0f);
                    lineData.push_back(1.0f);
                }
            }
        }
        
        // Create line buffers if needed
        if (lineVAO == 0) {
            glGenVertexArrays(1, &lineVAO);
            glGenBuffers(1, &lineVBO);
        }
        
        // Update buffer data
        glBindVertexArray(lineVAO);
        glBindBuffer(GL_ARRAY_BUFFER, lineVBO);
        
        // Allocate buffer
        glBufferData(GL_ARRAY_BUFFER, lineData.size() * sizeof(float), lineData.data(), GL_DYNAMIC_DRAW);
        
        // Set vertex attributes
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), (void*)0);
        glEnableVertexAttribArray(0);
        
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), (void*)(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        glBindVertexArray(0);
    }
    
    // Render function
    void render() {
        // Clear buffers
        glClearColor(
            settings.backgroundColor.x(),
            settings.backgroundColor.y(),
            settings.backgroundColor.z(),
            1.0f
        );
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        
        // Update camera view matrix
        glm::mat4 view = glm::lookAt(
            glm::vec3(cameraPosition.x(), cameraPosition.y(), cameraPosition.z()),
            glm::vec3(cameraTarget.x(), cameraTarget.y(), cameraTarget.z()),
            glm::vec3(cameraUp.x(), cameraUp.y(), cameraUp.z())
        );
        
        // Create projection matrix
        glm::mat4 projection = glm::perspective(
            glm::radians(settings.camera.fov),
            static_cast<float>(width) / static_cast<float>(height),
            settings.camera.nearPlane,
            settings.camera.farPlane
        );
        
        // Render grid if enabled
        if (settings.showGrid) {
            renderGrid(view, projection);
        }
        
        // Render field lines
        renderFieldLines(view, projection);
        
        // Draw help sidebar if enabled
        if (showHelpSidebar) {
            renderHelpSidebar();
        }
        
        // Swap buffers and poll events
        glfwSwapBuffers(window);
        glfwPollEvents();
    }
    
    // Render grid
    void renderGrid(const glm::mat4& view, const glm::mat4& projection) {
        glUseProgram(gridShaderProgram);
        
        // Set uniforms
        GLint viewLoc = glGetUniformLocation(gridShaderProgram, "view");
        GLint projLoc = glGetUniformLocation(gridShaderProgram, "projection");
        GLint gridColorLoc = glGetUniformLocation(gridShaderProgram, "gridColor");
        GLint gridSizeLoc = glGetUniformLocation(gridShaderProgram, "gridSize");
        GLint gridSpacingLoc = glGetUniformLocation(gridShaderProgram, "gridSpacing");
        
        glUniformMatrix4fv(viewLoc, 1, GL_FALSE, glm::value_ptr(view));
        glUniformMatrix4fv(projLoc, 1, GL_FALSE, glm::value_ptr(projection));
        glUniform3f(gridColorLoc, settings.gridColor.x(), settings.gridColor.y(), settings.gridColor.z());
        glUniform1f(gridSizeLoc, settings.gridSize);
        glUniform1f(gridSpacingLoc, settings.gridSpacing);
        
        // Draw grid
        glBindVertexArray(gridVAO);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        glBindVertexArray(0);
    }
    
    // Render field lines
    void renderFieldLines(const glm::mat4& view, const glm::mat4& projection) {
        if (lineData.empty()) return;
        
        glUseProgram(lineShaderProgram);
        
        // Set uniforms
        GLint modelLoc = glGetUniformLocation(lineShaderProgram, "model");
        GLint viewLoc = glGetUniformLocation(lineShaderProgram, "view");
        GLint projLoc = glGetUniformLocation(lineShaderProgram, "projection");
        GLint opacityLoc = glGetUniformLocation(lineShaderProgram, "opacity");
        
        glm::mat4 model = glm::mat4(1.0f);
        
        glUniformMatrix4fv(modelLoc, 1, GL_FALSE, glm::value_ptr(model));
        glUniformMatrix4fv(viewLoc, 1, GL_FALSE, glm::value_ptr(view));
        glUniformMatrix4fv(projLoc, 1, GL_FALSE, glm::value_ptr(projection));
        glUniform1f(opacityLoc, settings.fieldLines.lineOpacity);
        
        // Set line width
        glLineWidth(settings.fieldLines.lineWidth);
        
        // Draw lines
        glBindVertexArray(lineVAO);
        glDrawArrays(GL_LINES, 0, static_cast<GLsizei>(lineData.size() / 6));
        glBindVertexArray(0);
    }
    
    // Render help sidebar
    void renderHelpSidebar() {
        // Disable depth testing for 2D overlay
        glDisable(GL_DEPTH_TEST);
        
        // Use text shader
        glUseProgram(textShaderProgram);
        
        // Draw sidebar background
        glBindVertexArray(sidebarVAO);
        
        // Set uniform for the background color (semi-transparent black)
        glUniform3f(glGetUniformLocation(textShaderProgram, "textColor"), 0.0f, 0.0f, 0.0f);
        
        // Draw the background quad with transparency
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        
        float backgroundVertices[] = {
            0.7f, 1.0f,       0.0f, 0.0f,  // top right
            0.7f, 0.3f,       0.0f, 1.0f,  // bottom right
            1.0f, 0.3f,       1.0f, 1.0f,  // bottom left
            1.0f, 1.0f,       1.0f, 0.0f   // top left
        };
        
        glBindBuffer(GL_ARRAY_BUFFER, sidebarVBO);
        glBufferSubData(GL_ARRAY_BUFFER, 0, sizeof(backgroundVertices), backgroundVertices);
        glDrawArrays(GL_TRIANGLE_FAN, 0, 4);
        
        // Draw header
        drawTextRect(0.72f, 0.95f, 0.98f, 0.90f, glm::vec3(0.2f, 0.6f, 1.0f));
        
        // Define the controls to display
        struct ControlInfo {
            std::string key;
            std::string action;
        };
        
        std::vector<ControlInfo> controls = {
            {"LMB + Drag", "Rotate Camera"},
            {"Scroll", "Zoom In/Out"},
            {"R", "Reset Camera"},
            {"G", "Toggle Grid"},
            {"A", "Toggle Axes"},
            {"H", "Toggle Help"},
            {"ESC", "Exit"}
        };
        
        // Draw the control labels
        const float startY = 0.87f;
        const float lineHeight = 0.08f;
        const float keyWidth = 0.15f;
        
        for (size_t i = 0; i < controls.size(); i++) {
            float y = startY - i * lineHeight;
            
            // Draw key box (blue)
            drawTextRect(0.72f, y, 0.72f + keyWidth, y - 0.06f, glm::vec3(0.3f, 0.3f, 0.8f));
            
            // Draw action box (light gray)
            drawTextRect(0.72f + keyWidth + 0.01f, y, 0.98f, y - 0.06f, glm::vec3(0.7f, 0.7f, 0.7f));
        }
        
        // Re-enable depth testing
        glEnable(GL_DEPTH_TEST);
        glBindVertexArray(0);
    }
    
    // Helper function to draw a text rectangle with label
    void drawTextRect(float x1, float y1, float x2, float y2, const glm::vec3& color) {
        // Set text color
        glUniform3f(glGetUniformLocation(textShaderProgram, "textColor"), color.r, color.g, color.b);
        
        // Draw rectangle
        float vertices[] = {
            x1, y1,       0.0f, 0.0f,
            x1, y2,       0.0f, 1.0f,
            x2, y2,       1.0f, 1.0f,
            x2, y1,       1.0f, 0.0f
        };
        
        glBindBuffer(GL_ARRAY_BUFFER, sidebarVBO);
        glBufferSubData(GL_ARRAY_BUFFER, 0, sizeof(vertices), vertices);
        glDrawArrays(GL_TRIANGLE_FAN, 0, 4);
    }
    
    // Cleanup resources
    void cleanup() {
        if (lineVAO) glDeleteVertexArrays(1, &lineVAO);
        if (lineVBO) glDeleteBuffers(1, &lineVBO);
        if (gridVAO) glDeleteVertexArrays(1, &gridVAO);
        if (gridVBO) glDeleteBuffers(1, &gridVBO);
        
        if (lineShaderProgram) glDeleteProgram(lineShaderProgram);
        if (solidShaderProgram) glDeleteProgram(solidShaderProgram);
        if (gridShaderProgram) glDeleteProgram(gridShaderProgram);
        if (textShaderProgram) glDeleteProgram(textShaderProgram);
        
        if (sidebarVAO) glDeleteVertexArrays(1, &sidebarVAO);
        if (sidebarVBO) glDeleteBuffers(1, &sidebarVBO);
        
        if (window) {
            glfwDestroyWindow(window);
            window = nullptr;
        }
        
        glfwTerminate();
    }
};

Renderer::Renderer(int width, int height, const std::string& title)
    : pImpl(std::make_unique<Impl>()) {
    pImpl->width = width;
    pImpl->height = height;
    pImpl->title = title;
}

Renderer::~Renderer() {
    pImpl->cleanup();
}

bool Renderer::initialize() {
    return pImpl->initializeGL();
}

void Renderer::setSimulation(const Simulation* simulation) {
    pImpl->simulation = simulation;
}

void Renderer::updateFieldLines() {
    // This would be called when the simulation field lines change
    if (pImpl->simulation) {
        // Code to get field lines from simulation would go here
    }
}

void Renderer::setFieldLines(const std::vector<FieldLine>& fieldLines) {
    pImpl->fieldLines = fieldLines;
    pImpl->updateFieldLineBuffers();
}

void Renderer::setSettings(const VisualizationSettings& settings) {
    pImpl->settings = settings;
    
    // Update camera settings
    pImpl->cameraPosition = glm::vec3(
        settings.camera.position.x(),
        settings.camera.position.y(),
        settings.camera.position.z()
    );
    
    pImpl->cameraTarget = glm::vec3(
        settings.camera.target.x(),
        settings.camera.target.y(),
        settings.camera.target.z()
    );
    
    pImpl->cameraUp = glm::vec3(
        settings.camera.up.x(),
        settings.camera.up.y(),
        settings.camera.up.z()
    );
    
    // Calculate distance
    glm::vec3 diff = pImpl->cameraPosition - pImpl->cameraTarget;
    pImpl->cameraDistance = glm::length(diff);
    
    // Calculate angles
    if (diff.x != 0 || diff.z != 0) {
        pImpl->cameraYaw = glm::degrees(std::atan2(diff.z, diff.x));
    }
    
    float horizontalDist = std::sqrt(diff.x * diff.x + diff.z * diff.z);
    if (horizontalDist != 0) {
        pImpl->cameraPitch = glm::degrees(std::atan2(diff.y, horizontalDist));
    }
    
    // Update field line buffers
    pImpl->updateFieldLineBuffers();
}

const VisualizationSettings& Renderer::getSettings() const {
    return pImpl->settings;
}

void Renderer::setUICallback(UICallback callback) {
    pImpl->uiCallback = std::move(callback);
}

void Renderer::run() {
    if (!pImpl->window) {
        throw std::runtime_error("Renderer not initialized");
    }
    
    // Main loop
    while (!glfwWindowShouldClose(pImpl->window)) {
        pImpl->render();
    }
}

bool Renderer::takeScreenshot(const std::string& filename) {
    // Placeholder for screenshot functionality
    return false;
}

bool Renderer::shouldClose() const {
    return pImpl->window ? glfwWindowShouldClose(pImpl->window) : true;
}

void Renderer::close() {
    if (pImpl->window) {
        glfwSetWindowShouldClose(pImpl->window, GLFW_TRUE);
    }
}

void Renderer::renderFrame() {
    if (pImpl->window) {
        pImpl->render();
    }
}

void Renderer::setWindowSize(int width, int height) {
    pImpl->width = width;
    pImpl->height = height;
    
    if (pImpl->window) {
        glfwSetWindowSize(pImpl->window, width, height);
        glViewport(0, 0, width, height);
    }
}

int Renderer::getWidth() const {
    return pImpl->width;
}

int Renderer::getHeight() const {
    return pImpl->height;
}

} // namespace visualization
} // namespace magnetsim 