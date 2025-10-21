# Examples
set(EXAMPLES
    dipole_field
    wire_field
    multiple_sources
)

# Create executables for each example
foreach(example ${EXAMPLES})
    add_executable(${example} ${example}.cpp)
    target_link_libraries(${example} PRIVATE magnetsim)
    set_target_properties(${example} PROPERTIES
        CXX_STANDARD 20
        CXX_STANDARD_REQUIRED ON
    )
    install(TARGETS ${example} DESTINATION bin)
endforeach() 