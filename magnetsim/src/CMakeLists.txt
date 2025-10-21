set(LIBRARY_NAME magnetsim)

# Collect source files
set(CORE_SOURCES
    core/magnetic_dipole.cpp
    core/wire_segment.cpp
    core/field_solver.cpp
    core/simulation.cpp
)

# GPU sources only if CUDA is enabled and found
if(USE_CUDA AND CUDAToolkit_FOUND)
    message(STATUS "Configuring CUDA GPU acceleration")
    set(GPU_SOURCES
        gpu/cuda_field_solver.cu
    )
    # Set properties for CUDA files
    set_source_files_properties(${GPU_SOURCES} PROPERTIES LANGUAGE CUDA)
else()
    message(STATUS "CUDA disabled or not found, using CPU-only implementation")
    # Use CPU-only implementation when CUDA is disabled
    set(GPU_SOURCES
        # Add CPU fallback implementation here if needed
    )
    # Make sure USE_CUDA is not defined
    remove_definitions(-DUSE_CUDA)
    set(USE_CUDA OFF)
endif()

# Visualization sources only if enabled
if(USE_VISUALIZATION)
    message(STATUS "Building with visualization components")
    set(VISUALIZATION_SOURCES
        visualization/renderer.cpp
    )
else()
    message(STATUS "Visualization disabled - building core components only")
    set(VISUALIZATION_SOURCES
        # Empty for now
    )
endif()

# Create library
add_library(${LIBRARY_NAME}
    ${CORE_SOURCES}
    ${GPU_SOURCES}
    ${VISUALIZATION_SOURCES}
)

# Include directories
target_include_directories(${LIBRARY_NAME} PUBLIC
    ${CMAKE_SOURCE_DIR}/include
)

# Find and link OpenGL
target_link_libraries(${LIBRARY_NAME} PUBLIC OpenGL::GL)

# Handle each dependency separately based on whether it was found
# GLFW
if(TARGET glfw)
    target_link_libraries(${LIBRARY_NAME} PUBLIC glfw)
elseif(TARGET glfw::glfw)
    target_link_libraries(${LIBRARY_NAME} PUBLIC glfw::glfw)
else()
    # Try to find GLFW directly or link a system version
    find_package(glfw3 QUIET)
    if(glfw3_FOUND)
        target_link_libraries(${LIBRARY_NAME} PUBLIC glfw)
    else()
        message(WARNING "GLFW not found, you will need to provide it manually to build the project")
    endif()
endif()

# Eigen
if(TARGET Eigen3::Eigen)
    target_link_libraries(${LIBRARY_NAME} PUBLIC Eigen3::Eigen)
else()
    find_package(Eigen3 QUIET)
    if(Eigen3_FOUND)
        target_link_libraries(${LIBRARY_NAME} PUBLIC Eigen3::Eigen)
    else()
        # Try to include Eigen headers from a system location
        message(STATUS "Eigen3 not found as a target, attempting to include headers")
        find_path(EIGEN3_INCLUDE_DIR Eigen/Core)
        if(EIGEN3_INCLUDE_DIR)
            target_include_directories(${LIBRARY_NAME} PUBLIC ${EIGEN3_INCLUDE_DIR})
        else()
            message(WARNING "Eigen3 not found, you'll need to provide it manually")
        endif()
    endif()
endif()

# GLM
if(TARGET glm::glm)
    target_link_libraries(${LIBRARY_NAME} PUBLIC glm::glm)
else()
    find_package(glm QUIET)
    if(glm_FOUND)
        target_link_libraries(${LIBRARY_NAME} PUBLIC glm::glm)
    else()
        # Try to include GLM headers from a system location
        message(STATUS "GLM not found as a target, attempting to include headers")
        find_path(GLM_INCLUDE_DIR glm/glm.hpp)
        if(GLM_INCLUDE_DIR)
            target_include_directories(${LIBRARY_NAME} PUBLIC ${GLM_INCLUDE_DIR})
        else()
            message(WARNING "GLM not found, you'll need to provide it manually")
        endif()
    endif()
endif()

# glad
if(TARGET glad::glad)
    target_link_libraries(${LIBRARY_NAME} PUBLIC glad::glad)
else()
    # Try to find glad
    find_package(glad QUIET)
    if(glad_FOUND)
        target_link_libraries(${LIBRARY_NAME} PUBLIC glad::glad)
    else()
        message(WARNING "glad not found, will try to continue without it")
    endif()
endif()

# Add CUDA libraries if enabled
if(USE_CUDA AND CUDAToolkit_FOUND)
    target_link_libraries(${LIBRARY_NAME} PUBLIC CUDA::cudart)
    message(STATUS "Linked CUDA runtime library")
endif()

# Set target properties
set_target_properties(${LIBRARY_NAME} PROPERTIES
    CXX_STANDARD 20
    CXX_STANDARD_REQUIRED ON
    POSITION_INDEPENDENT_CODE ON
)

if(USE_CUDA)
    set_target_properties(${LIBRARY_NAME} PROPERTIES
        CUDA_STANDARD 17
        CUDA_STANDARD_REQUIRED ON
    )
endif()

# Install the library
install(TARGETS ${LIBRARY_NAME}
    EXPORT ${LIBRARY_NAME}Targets
    LIBRARY DESTINATION lib
    ARCHIVE DESTINATION lib
)

# Add subdirectories
add_subdirectory(core)
add_subdirectory(gpu)
add_subdirectory(visualization) 