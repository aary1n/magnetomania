cmake_minimum_required(VERSION 3.15)

# Project options
option(USE_CUDA "Enable CUDA support" OFF)
option(ENABLE_VISUALIZATION "Enable visualization components (requires OpenGL/GLFW/GLM/GLAD)" ON)
option(BUILD_TESTS "Build test suite" ON)
option(BUILD_PYTHON_BINDINGS "Build Python bindings" OFF)
option(BUILD_EXAMPLES "Build example applications" ON)

# Check for CUDA before project() to ensure proper detection
if(USE_CUDA)
    find_package(CUDAToolkit QUIET)
    if(CUDAToolkit_FOUND)
        message(STATUS "CUDA Toolkit found. Enabling CUDA support.")
        project(MagnetSim VERSION 0.1.0 LANGUAGES CXX CUDA)
        # CUDA settings
        set(CMAKE_CUDA_STANDARD 17)
        set(CMAKE_CUDA_STANDARD_REQUIRED ON)
        set(CMAKE_CUDA_ARCHITECTURES 75 80 86)  # For RTX 30/40 series
        add_definitions(-DUSE_CUDA)
    else()
        message(WARNING "CUDA requested but not found. Disabling CUDA support.")
        set(USE_CUDA OFF)
        project(MagnetSim VERSION 0.1.0 LANGUAGES CXX)
    endif()
else()
    project(MagnetSim VERSION 0.1.0 LANGUAGES CXX)
endif()

# C++20 standard
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Output directories
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)

# Add cmake modules path
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

# Find packages
find_package(OpenGL REQUIRED)

# Add our local deps directory to the search path
list(APPEND CMAKE_PREFIX_PATH "${CMAKE_CURRENT_SOURCE_DIR}/deps")

if(USE_CUDA)
    find_package(CUDAToolkit QUIET)
    if(NOT CUDAToolkit_FOUND)
        message(WARNING "CUDA requested but not found. Disabling CUDA support.")
        set(USE_CUDA OFF)
    endif()
endif()

# We'll attempt to directly include the conan-generated config files if they exist
# Otherwise, we'll try to use standard CMake find_package
foreach(DIR_TO_CHECK
    "${CMAKE_BINARY_DIR}"
    "${CMAKE_BINARY_DIR}/build/generators"
    "${CMAKE_BINARY_DIR}/generators")
    if(EXISTS "${DIR_TO_CHECK}")
        list(APPEND CMAKE_PREFIX_PATH "${DIR_TO_CHECK}")
    endif()
endforeach()

# Initialize package variables
set(GLFW_FOUND FALSE)
set(GLM_FOUND FALSE)
set(EIGEN_FOUND FALSE)
set(GLAD_FOUND FALSE)
set(FMT_FOUND FALSE)
set(SPDLOG_FOUND FALSE)
set(GTEST_FOUND FALSE)

# Try to find required packages
message(STATUS "Attempting to find required packages...")
find_package(OpenGL REQUIRED)

# Local paths to our dependencies
set(LOCAL_GLFW_PATH "${CMAKE_CURRENT_SOURCE_DIR}/deps/glfw-3.3.8.bin.WIN64")
set(LOCAL_GLM_PATH "${CMAKE_CURRENT_SOURCE_DIR}/deps/glm")
set(LOCAL_GLAD_PATH "${CMAKE_CURRENT_SOURCE_DIR}/deps/glad-master")
set(LOCAL_EIGEN_PATH "${CMAKE_CURRENT_SOURCE_DIR}/deps/eigen-header")

# Skip find_package for these, just set them directly
set(GLFW_FOUND TRUE)
set(GLFW_INCLUDE_DIRS "${LOCAL_GLFW_PATH}/include")
if(WIN32)
    set(GLFW_LIBRARIES "${LOCAL_GLFW_PATH}/lib-vc2022/glfw3.lib")
endif()

set(GLM_FOUND TRUE)
set(GLM_INCLUDE_DIRS "${LOCAL_GLM_PATH}")

set(GLAD_FOUND TRUE)
set(GLAD_INCLUDE_DIRS "${LOCAL_GLAD_PATH}/include")
set(GLAD_SOURCES "${LOCAL_GLAD_PATH}/src/glad.c")

set(EIGEN_FOUND TRUE)
set(EIGEN3_INCLUDE_DIRS "${LOCAL_EIGEN_PATH}")

# Include directories
include_directories(
    ${CMAKE_CURRENT_SOURCE_DIR}/include
    ${OPENGL_INCLUDE_DIR}
    ${GLFW_INCLUDE_DIRS}
    ${GLM_INCLUDE_DIRS}
    ${EIGEN3_INCLUDE_DIRS}
    ${GLAD_INCLUDE_DIRS}
)

if(USE_CUDA)
    include_directories(${CUDAToolkit_INCLUDE_DIRS})
endif()

# Pass options as definitions
if(ENABLE_VISUALIZATION)
    add_definitions(-DENABLE_VISUALIZATION)
endif()

# Core library
add_subdirectory(src)

# Tests (only if Google Test was found)
if(BUILD_TESTS AND GTEST_FOUND)
    enable_testing()
    add_subdirectory(test)
endif()

# Python bindings
if(BUILD_PYTHON_BINDINGS)
    add_subdirectory(python)
endif()

# Examples
if(BUILD_EXAMPLES)
    add_subdirectory(examples)
endif()

# Install targets
install(DIRECTORY include/ DESTINATION include)

# Package configuration
include(CMakePackageConfigHelpers)
write_basic_package_version_file(
    "${CMAKE_CURRENT_BINARY_DIR}/MagnetSimConfigVersion.cmake"
    VERSION ${PROJECT_VERSION}
    COMPATIBILITY SameMajorVersion
)

install(
    FILES 
        "${CMAKE_CURRENT_BINARY_DIR}/MagnetSimConfig.cmake"
        "${CMAKE_CURRENT_BINARY_DIR}/MagnetSimConfigVersion.cmake"
    DESTINATION lib/cmake/MagnetSim
) 