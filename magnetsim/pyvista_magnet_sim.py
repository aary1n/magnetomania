import numpy as np
import pandas as pd
import pyvista as pv
import subprocess
import os
import time
import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                           QSlider, QPushButton, QLabel, QRadioButton, QButtonGroup, QCheckBox)
from PyQt5.QtCore import Qt, QTimer
from pyvistaqt import QtInteractor

class InteractiveMagnetSim(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.dipoles = []  # List of dipoles: (position, moment, color)
        self.current_dipole = None  # Currently selected dipole index
        
        # Default limits for visualization
        self.limit = 0.5
        
        # Default settings
        self.seed_count = 40
        self.seed_radius = 0.15
        self.auto_update = False
        
        # Setup UI
        self.init_ui()
        
        # Add the first dipole
        self.add_dipole([0, 0, 0], [0, 0, 1], 'red')
        
        # Set up the plot
        self.setup_plot()
        
        # Update the dipole controls
        self.update_control_values()
        
        # Show the window
        self.show()
        
    def init_ui(self):
        # Main layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QHBoxLayout(self.central_widget)
        
        # PyVista plot widget (using QtInteractor)
        self.plotter = QtInteractor(self.central_widget)
        main_layout.addWidget(self.plotter, 2)  # 2:1 ratio
        
        # Control panel
        control_panel = QWidget()
        control_layout = QVBoxLayout(control_panel)
        main_layout.addWidget(control_panel, 1)  # 1:2 ratio
        
        # Dipole selection
        dipole_group_layout = QVBoxLayout()
        dipole_label = QLabel("Select Dipole:")
        dipole_group_layout.addWidget(dipole_label)
        
        self.dipole_group = QButtonGroup(self)
        self.dipole_radio_layout = QHBoxLayout()
        dipole_group_layout.addLayout(self.dipole_radio_layout)
        
        # Add/Remove buttons
        button_layout = QHBoxLayout()
        add_button = QPushButton("Add Dipole")
        add_button.clicked.connect(self.on_add_dipole)
        remove_button = QPushButton("Remove")
        remove_button.clicked.connect(self.on_remove_dipole)
        button_layout.addWidget(add_button)
        button_layout.addWidget(remove_button)
        dipole_group_layout.addLayout(button_layout)
        
        control_layout.addLayout(dipole_group_layout)
        
        # Position sliders
        position_group = QVBoxLayout()
        position_label = QLabel("Position:")
        position_group.addWidget(position_label)
        
        self.pos_x_slider = self.create_slider(-0.5, 0.5, 0.01, 0)
        self.pos_y_slider = self.create_slider(-0.5, 0.5, 0.01, 0)
        self.pos_z_slider = self.create_slider(-0.5, 0.5, 0.01, 0)
        
        position_group.addLayout(self.create_labeled_slider(self.pos_x_slider, "X:"))
        position_group.addLayout(self.create_labeled_slider(self.pos_y_slider, "Y:"))
        position_group.addLayout(self.create_labeled_slider(self.pos_z_slider, "Z:"))
        
        control_layout.addLayout(position_group)
        
        # Moment sliders
        moment_group = QVBoxLayout()
        moment_label = QLabel("Magnetic Moment:")
        moment_group.addWidget(moment_label)
        
        self.mom_x_slider = self.create_slider(-1.0, 1.0, 0.01, 0)
        self.mom_y_slider = self.create_slider(-1.0, 1.0, 0.01, 0)
        self.mom_z_slider = self.create_slider(-1.0, 1.0, 0.01, 1)
        
        moment_group.addLayout(self.create_labeled_slider(self.mom_x_slider, "X:"))
        moment_group.addLayout(self.create_labeled_slider(self.mom_y_slider, "Y:"))
        moment_group.addLayout(self.create_labeled_slider(self.mom_z_slider, "Z:"))
        
        control_layout.addLayout(moment_group)
        
        # Simulation controls
        sim_group = QVBoxLayout()
        sim_label = QLabel("Simulation Settings:")
        sim_group.addWidget(sim_label)
        
        self.view_range_slider = self.create_slider(0.1, 1.0, 0.01, 0.5)
        self.field_lines_slider = self.create_slider(10, 100, 5, 40)
        self.seed_radius_slider = self.create_slider(0.05, 0.3, 0.01, 0.15)
        
        sim_group.addLayout(self.create_labeled_slider(self.view_range_slider, "View Range:"))
        sim_group.addLayout(self.create_labeled_slider(self.field_lines_slider, "Field Lines:"))
        sim_group.addLayout(self.create_labeled_slider(self.seed_radius_slider, "Seed Radius:"))
        
        control_layout.addLayout(sim_group)
        
        # Auto-update checkbox
        auto_update_layout = QHBoxLayout()
        self.auto_update_checkbox = QCheckBox("Auto-update")
        self.auto_update_checkbox.stateChanged.connect(self.toggle_auto_update)
        auto_update_layout.addWidget(self.auto_update_checkbox)
        control_layout.addLayout(auto_update_layout)
        
        # Run button
        run_button_layout = QVBoxLayout()
        run_button = QPushButton("Run Simulation")
        run_button.clicked.connect(self.run_simulation)
        run_button_layout.addWidget(run_button)
        control_layout.addLayout(run_button_layout)
        
        # Connect sliders to update functions
        self.pos_x_slider.valueChanged.connect(self.update_dipole_properties)
        self.pos_y_slider.valueChanged.connect(self.update_dipole_properties)
        self.pos_z_slider.valueChanged.connect(self.update_dipole_properties)
        
        self.mom_x_slider.valueChanged.connect(self.update_dipole_properties)
        self.mom_y_slider.valueChanged.connect(self.update_dipole_properties)
        self.mom_z_slider.valueChanged.connect(self.update_dipole_properties)
        
        self.view_range_slider.valueChanged.connect(self.update_view_range)
        self.field_lines_slider.valueChanged.connect(self.update_field_lines_count)
        self.seed_radius_slider.valueChanged.connect(self.update_seed_radius)
        
        # Window settings
        self.setWindowTitle("PyVista Magnetic Field Simulator")
        self.resize(1200, 800)
    
    def create_slider(self, min_val, max_val, step, initial):
        slider = QSlider(Qt.Horizontal)
        slider.setMinimum(int(min_val * 100))
        slider.setMaximum(int(max_val * 100))
        slider.setSingleStep(int(step * 100))
        slider.setValue(int(initial * 100))
        return slider
    
    def create_labeled_slider(self, slider, label_text):
        layout = QHBoxLayout()
        label = QLabel(label_text)
        value_label = QLabel(f"{slider.value() / 100:.2f}")
        
        # Update value label when slider changes
        slider.valueChanged.connect(lambda v: value_label.setText(f"{v / 100:.2f}"))
        
        layout.addWidget(label)
        layout.addWidget(slider)
        layout.addWidget(value_label)
        
        return layout
    
    def update_dipole_radio_buttons(self):
        # Clear existing radio buttons
        while self.dipole_radio_layout.count():
            item = self.dipole_radio_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Recreate radio buttons
        if len(self.dipoles) > 0:
            for i in range(len(self.dipoles)):
                radio = QRadioButton(f"D{i+1}")
                self.dipole_radio_layout.addWidget(radio)
                self.dipole_group.addButton(radio, i)
                
                # Check if this is the current dipole
                if i == (self.current_dipole or 0):
                    radio.setChecked(True)
            
            # Connect the button group to the select function
            self.dipole_group.buttonClicked.connect(self.select_dipole)
    
    def setup_plot(self):
        # Clear the plotter
        self.plotter.clear()
        
        # Set up the camera
        self.plotter.camera_position = [(2, 2, 2), (0, 0, 0), (0, 0, 1)]
        
        # Set up axes
        self.plotter.add_axes()
        
        # Set up bounds
        self.plotter.show_bounds(grid=True, bounds=[-self.limit, self.limit, 
                                -self.limit, self.limit, 
                                -self.limit, self.limit])
        
        # Initial update of the plot
        self.update_plot()
    
    def toggle_auto_update(self, state):
        self.auto_update = state == Qt.Checked
        if self.auto_update:
            self.run_simulation()
    
    def select_dipole(self, button):
        # Get the index from the dipole group
        self.current_dipole = self.dipole_group.id(button)
        
        # Update the controls and plot
        self.update_control_values()
        self.update_plot()
    
    def update_control_values(self):
        if self.current_dipole is not None and self.current_dipole < len(self.dipoles):
            pos, moment, _ = self.dipoles[self.current_dipole]
            
            # Update position sliders
            self.pos_x_slider.setValue(int(pos[0] * 100))
            self.pos_y_slider.setValue(int(pos[1] * 100))
            self.pos_z_slider.setValue(int(pos[2] * 100))
            
            # Update moment sliders
            self.mom_x_slider.setValue(int(moment[0] * 100))
            self.mom_y_slider.setValue(int(moment[1] * 100))
            self.mom_z_slider.setValue(int(moment[2] * 100))
    
    def update_dipole_properties(self):
        if self.current_dipole is not None and len(self.dipoles) > 0:
            # Get current values
            pos = [
                self.pos_x_slider.value() / 100,
                self.pos_y_slider.value() / 100,
                self.pos_z_slider.value() / 100
            ]
            
            moment = [
                self.mom_x_slider.value() / 100,
                self.mom_y_slider.value() / 100,
                self.mom_z_slider.value() / 100
            ]
            
            # Normalize moment if it's not zero
            moment_magnitude = np.sqrt(moment[0]**2 + moment[1]**2 + moment[2]**2)
            if moment_magnitude > 0:
                moment = [m / moment_magnitude for m in moment]
            
            # Update the dipole
            _, _, color = self.dipoles[self.current_dipole]
            self.dipoles[self.current_dipole] = (pos, moment, color)
            
            # Update the plot
            self.update_plot()
            
            # Run simulation if auto-update is enabled
            if self.auto_update:
                self.run_simulation()
    
    def update_view_range(self, value):
        self.limit = value / 100
        self.plotter.show_bounds(grid=True, bounds=[-self.limit, self.limit, 
                                -self.limit, self.limit, 
                                -self.limit, self.limit])
        self.update_plot()
    
    def update_field_lines_count(self, value):
        self.seed_count = value
        if self.auto_update:
            self.run_simulation()
    
    def update_seed_radius(self, value):
        self.seed_radius = value / 100
        self.update_plot()
        if self.auto_update:
            self.run_simulation()
    
    def on_add_dipole(self):
        # Generate a new color
        colors = ['red', 'blue', 'green', 'orange', 'purple', 'brown', 'pink', 'gray', 'olive', 'cyan']
        color = colors[len(self.dipoles) % len(colors)]
        
        # Add a new dipole at a random position near the origin
        pos = [np.random.uniform(-0.2, 0.2) for _ in range(3)]
        moment = [0, 0, 1]  # Default to z-direction
        self.add_dipole(pos, moment, color)
        
        # Select the new dipole
        self.current_dipole = len(self.dipoles) - 1
        
        # Update radio buttons and controls
        self.update_dipole_radio_buttons()
        self.update_control_values()
        self.update_plot()
        
        # Run simulation if auto-update is enabled
        if self.auto_update:
            self.run_simulation()
    
    def on_remove_dipole(self):
        if self.current_dipole is not None and len(self.dipoles) > 1:
            # Remove the current dipole
            self.dipoles.pop(self.current_dipole)
            
            # Update current dipole selection
            if self.current_dipole >= len(self.dipoles):
                self.current_dipole = len(self.dipoles) - 1
            
            # Update radio buttons and controls
            self.update_dipole_radio_buttons()
            self.update_control_values()
            self.update_plot()
            
            # Run simulation if auto-update is enabled
            if self.auto_update:
                self.run_simulation()
    
    def add_dipole(self, position, moment, color):
        self.dipoles.append((position, moment, color))
        self.update_dipole_radio_buttons()
    
    def update_plot(self):
        # Clear all actors
        self.plotter.clear()
        
        # Reset plot settings
        self.plotter.add_axes()
        self.plotter.show_bounds(grid=True, bounds=[-self.limit, self.limit, 
                                -self.limit, self.limit, 
                                -self.limit, self.limit])
        
        # Get center of all dipoles
        if len(self.dipoles) > 0:
            all_positions = np.array([pos for pos, _, _ in self.dipoles])
            center = np.mean(all_positions, axis=0)
        else:
            center = np.array([0, 0, 0])
        
        # Plot dipoles
        for i, (pos, moment, color) in enumerate(self.dipoles):
            # Create a sphere for the dipole
            sphere = pv.Sphere(radius=0.03, center=pos)
            self.plotter.add_mesh(sphere, color=color, opacity=0.7)
            
            # Add an arrow to represent the dipole moment
            arrow_length = 0.1
            arrow = pv.Arrow(start=pos, direction=moment, scale=arrow_length)
            self.plotter.add_mesh(arrow, color=color)
            
            # Add label
            self.plotter.add_point_labels([pos], [f"D{i+1}"], font_size=14, shape=None, 
                                        point_color=color, point_size=0)
            
            # Highlight the selected dipole
            if i == self.current_dipole:
                highlight_sphere = pv.Sphere(radius=0.05, center=pos)
                self.plotter.add_mesh(highlight_sphere, color=color, style='wireframe', line_width=2)
        
        # Plot seed sphere
        seed_sphere = pv.Sphere(radius=self.seed_radius, center=center)
        self.plotter.add_mesh(seed_sphere, color='lightgray', opacity=0.1, style='wireframe')
                
        # Load and plot field lines if they exist
        if os.path.exists('field_lines.csv'):
            try:
                data = pd.read_csv('field_lines.csv')
                line_ids = data['line_id'].unique()
                
                for line_id in line_ids:
                    line_data = data[data['line_id'] == line_id]
                    
                    # Get coordinates
                    x = line_data['x'].values
                    y = line_data['y'].values
                    z = line_data['z'].values
                    
                    # Skip if no points
                    if len(x) < 2:
                        continue
                    
                    # Get field magnitudes for coloring
                    magnitudes = line_data['magnitude'].values
                    
                    # Create points array
                    points = np.column_stack((x, y, z))
                    
                    # Create spline through points
                    spline = pv.Spline(points, len(points))
                    
                    # Add the field line with coloring by magnitude
                    if len(magnitudes) > 0:
                        # Normalize for coloring
                        normalized_mags = (magnitudes - magnitudes.min()) / (magnitudes.max() - magnitudes.min() + 1e-10)
                        self.plotter.add_mesh(spline, scalars=normalized_mags, line_width=2, 
                                            cmap='plasma', opacity=0.8, render_lines_as_tubes=True,
                                            scalar_bar_args={'title': 'Field Strength'})
                    else:
                        # Fallback to simple line if no magnitudes
                        self.plotter.add_mesh(spline, color='white', line_width=1.5, opacity=0.6)
                
            except Exception as e:
                print(f"Error loading field lines: {e}")
        
        # Reset camera and render
        self.plotter.reset_camera()
        self.plotter.camera_position = [(2, 2, 2), (0, 0, 0), (0, 0, 1)]
        self.plotter.update()
    
    def create_simulation_file(self, filename):
        with open(filename, 'w') as f:
            f.write('''#include "magnetsim/core/simulation.hpp"

#include <iostream>
#include <vector>
#include <cmath>

using namespace magnetsim;

int main() {
    // Create a new simulation
    Simulation sim;
    
''')
            # Add each dipole to the simulation
            for i, (pos, moment, _) in enumerate(self.dipoles):
                pos_str = f"{{{pos[0]}, {pos[1]}, {pos[2]}}}"
                moment_str = f"{{{moment[0]}, {moment[1]}, {moment[2]}}}"
                f.write(f"    // Add dipole {i+1}\n")
                f.write(f"    sim.add_dipole({pos_str}, {moment_str});\n\n")
            
            # Calculate center of dipoles for field line generation
            if len(self.dipoles) > 0:
                all_positions = np.array([pos for pos, _, _ in self.dipoles])
                center = np.mean(all_positions, axis=0)
                center_str = f"{{{center[0]}, {center[1]}, {center[2]}}}"
            else:
                center_str = "{0, 0, 0}"
            
            # Add the rest of the simulation code
            seed_count = int(self.field_lines_slider.value())
            seed_radius = self.seed_radius
            f.write(f'''    // Generate seed points on a sphere around the center of dipoles
    auto seeds = sim.seed_sphere({center_str}, {seed_radius}, {seed_count});
    
    // Trace field lines
    FieldLineTracingOptions options;
    options.maxLength = {self.limit * 4}; // Longer max length to avoid premature termination
    options.maxSteps = 2000;
    options.terminationThreshold = 1e-6;
    sim.trace_field_lines(seeds, options);
    
    // Export field lines to CSV
    if (!sim.export_field_lines("field_lines.csv")) {{
        std::cerr << "Failed to export field lines to CSV" << std::endl;
    }}
    
    // Return success
    return 0;
}}
''')
    
    def run_simulation(self):
        # Don't do anything if there are no dipoles
        if len(self.dipoles) == 0:
            print("No dipoles to simulate.")
            return
            
        # Create the simulation file
        self.create_simulation_file('custom_simulation.cpp')
        
        # Copy the simulation file into the build directory
        try:
            import shutil
            shutil.copy('custom_simulation.cpp', 'build-basic/custom_simulation.cpp')
            
            # Attempt to get the C++ environment
            print("Setting up build environment...")
            
            # Check if we're on Windows and need to use Visual Studio environment
            setup_env_cmd = ""
            use_msvc = False
            
            if os.name == 'nt':  # Windows
                # Try to detect VS developer command prompt environment
                if 'VCINSTALLDIR' not in os.environ:
                    # Look for Visual Studio installation
                    program_files = os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)')
                    vs_paths = [
                        os.path.join(program_files, "Microsoft Visual Studio", "2022", "Community", "VC", "Auxiliary", "Build"),
                        os.path.join(program_files, "Microsoft Visual Studio", "2022", "Professional", "VC", "Auxiliary", "Build"),
                        os.path.join(program_files, "Microsoft Visual Studio", "2022", "Enterprise", "VC", "Auxiliary", "Build"),
                        os.path.join(program_files, "Microsoft Visual Studio", "2019", "Community", "VC", "Auxiliary", "Build"),
                        os.path.join(program_files, "Microsoft Visual Studio", "2019", "Professional", "VC", "Auxiliary", "Build"),
                        os.path.join(program_files, "Microsoft Visual Studio", "2019", "Enterprise", "VC", "Auxiliary", "Build")
                    ]
                    
                    for vs_path in vs_paths:
                        if os.path.exists(os.path.join(vs_path, "vcvarsall.bat")):
                            setup_env_cmd = f'call "{os.path.join(vs_path, "vcvarsall.bat")}" x64 && '
                            use_msvc = True
                            break
            
            # Compile the simulation
            print("Compiling simulation...")
            
            if use_msvc:
                # Use MSVC compiler
                compile_cmd = (
                    f'cd build-basic && {setup_env_cmd}'
                    'cl.exe /std:c++20 /EHsc /I..\\include custom_simulation.cpp '
                    '/link /LIBPATH:lib\\Release magnetsim.lib /OUT:bin\\Release\\custom_simulation.exe'
                )
            else:
                # Use GCC compiler
                compile_cmd = (
                    'cd build-basic && '
                    'g++ -std=c++20 custom_simulation.cpp -o bin/Release/custom_simulation.exe '
                    '-I../include -L./lib/Release -lmagnetsim'
                )
            
            result = subprocess.run(
                compile_cmd, 
                shell=True, 
                capture_output=True, 
                text=True
            )
            
            if result.returncode != 0:
                print(f"Compilation error: {result.stderr}")
                print("Attempting alternative compiler...")
                
                # If the first compiler failed, try the other one
                if use_msvc:
                    # Try GCC instead
                    compile_cmd = (
                        'cd build-basic && '
                        'g++ -std=c++20 custom_simulation.cpp -o bin/Release/custom_simulation.exe '
                        '-I../include -L./lib/Release -lmagnetsim'
                    )
                else:
                    # Try MSVC instead
                    compile_cmd = (
                        'cd build-basic && '
                        'cl.exe /std:c++20 /EHsc /I..\\include custom_simulation.cpp '
                        '/link /LIBPATH:lib\\Release magnetsim.lib /OUT:bin\\Release\\custom_simulation.exe'
                    )
                
                result = subprocess.run(
                    compile_cmd, 
                    shell=True, 
                    capture_output=True, 
                    text=True
                )
                
                if result.returncode != 0:
                    print(f"Second compilation attempt failed: {result.stderr}")
                    print("Using fallback method...")
                    self.simulate_field_lines()
                    return
            
            # Run the simulation
            print("Running simulation...")
            run_cmd = 'cd build-basic && bin\\Release\\custom_simulation.exe'
            
            run_result = subprocess.run(
                run_cmd, 
                shell=True,
                capture_output=True,
                text=True
            )
            
            if run_result.returncode != 0:
                print(f"Runtime error: {run_result.stderr}")
                print("Using fallback method...")
                self.simulate_field_lines()
                return
                
            print("Simulation completed - updating visualization")
            
            # Remove any existing field_lines.csv in the main directory 
            # and copy the one from build-basic
            if os.path.exists('field_lines.csv'):
                os.remove('field_lines.csv')
                
            if os.path.exists('build-basic/field_lines.csv'):
                shutil.copy('build-basic/field_lines.csv', 'field_lines.csv')
                print("Field lines data loaded successfully")
            else:
                print("Warning: No field_lines.csv found in build-basic")
                self.simulate_field_lines()
                return
            
            # Update the plot after the simulation runs
            QTimer.singleShot(500, self.update_plot)  # Wait a moment for file operations to complete
            
        except Exception as e:
            print(f"Error running simulation: {e}")
            print("Using fallback method...")
            self.simulate_field_lines()
    
    def simulate_field_lines(self):
        """Fallback method to simulate field lines in Python if C++ compilation fails"""
        print("Simulating field lines in Python (simplified physics)...")
        
        # Create a field simulator
        simulator = MagneticFieldSimulator()
        
        # Add all dipoles to the simulator
        for pos, moment, _ in self.dipoles:
            simulator.add_dipole(pos, moment)
        
        # Get center of all dipoles
        all_positions = np.array([pos for pos, _, _ in self.dipoles])
        center = np.mean(all_positions, axis=0)
        
        # Generate field lines
        forward_lines, forward_magnitudes, backward_lines, backward_magnitudes = \
            simulator.generate_field_lines(center, self.seed_radius, int(self.field_lines_slider.value()))
        
        # Save field lines to CSV for visualization
        # This format matches what the C++ code produces
        with open('field_lines.csv', 'w') as f:
            f.write('line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude\n')
            
            # Forward lines
            for i, (line, magnitudes) in enumerate(zip(forward_lines, forward_magnitudes)):
                for j, (point, mag) in enumerate(zip(line, magnitudes)):
                    # Calculate a simple field direction (normalized position vector from center)
                    if mag > 0:
                        field_dir = (point - center) / np.linalg.norm(point - center)
                        field = field_dir * mag
                    else:
                        field = np.zeros(3)
                    
                    f.write(f'{i},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag}\n')
            
            # Backward lines
            for i, (line, magnitudes) in enumerate(zip(backward_lines, backward_magnitudes)):
                line_id = i + len(forward_lines)  # Continue numbering from forward lines
                for j, (point, mag) in enumerate(zip(line, magnitudes)):
                    # Calculate a simple field direction (normalized position vector from center)
                    if mag > 0:
                        field_dir = (point - center) / np.linalg.norm(point - center)
                        field = field_dir * mag
                    else:
                        field = np.zeros(3)
                    
                    f.write(f'{line_id},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag}\n')
        
        print("Field lines simulated and saved to field_lines.csv")
        
        # Update the plot
        QTimer.singleShot(100, self.update_plot)

# Add the MagneticDipole and MagneticFieldSimulator classes for the fallback option
class MagneticDipole:
    """Simplified magnetic dipole model for field calculations"""
    def __init__(self, position, moment):
        self.position = np.array(position, dtype=float)
        self.moment = np.array(moment, dtype=float)
        # Normalize moment
        moment_mag = np.linalg.norm(self.moment)
        if moment_mag > 0:
            self.moment = self.moment / moment_mag
    
    def calculate_field(self, point):
        """Calculate the magnetic field at a given point"""
        r = point - self.position
        r_mag = np.linalg.norm(r)
        
        if r_mag < 1e-10:  # Avoid division by zero
            return np.zeros(3)
        
        r_norm = r / r_mag
        
        # B = μ0/4π * (3(m·r̂)r̂ - m) / r³
        # Simplified coefficient (μ0/4π = 1 for visualization)
        coeff = 1.0 / (r_mag**3)
        m_dot_r = np.dot(self.moment, r_norm)
        
        return coeff * (3 * m_dot_r * r_norm - self.moment)

class MagneticFieldSimulator:
    """Calculates magnetic fields from multiple dipoles"""
    def __init__(self):
        self.dipoles = []
    
    def add_dipole(self, position, moment):
        """Add a dipole to the simulation"""
        self.dipoles.append(MagneticDipole(position, moment))
    
    def clear_dipoles(self):
        """Remove all dipoles"""
        self.dipoles = []
    
    def calculate_field(self, point):
        """Calculate the total magnetic field at a point"""
        field = np.zeros(3)
        for dipole in self.dipoles:
            field += dipole.calculate_field(point)
        return field
    
    def trace_field_line(self, seed_point, max_steps=1000, step_size=0.02, 
                       direction=1, min_magnitude=1e-5):
        """Trace a magnetic field line from a seed point"""
        points = [seed_point]
        magnitudes = [np.linalg.norm(self.calculate_field(seed_point))]
        
        for _ in range(max_steps):
            current_point = points[-1]
            field = self.calculate_field(current_point)
            magnitude = np.linalg.norm(field)
            
            if magnitude < min_magnitude:
                break  # Field too weak
                
            # Normalize field vector for step direction
            field_norm = field / magnitude if magnitude > 0 else np.zeros(3)
            
            # Take a step along the field line
            next_point = current_point + direction * step_size * field_norm
            
            # Calculate magnitude at the new point
            next_field = self.calculate_field(next_point)
            next_magnitude = np.linalg.norm(next_field)
            
            # Store the point and magnitude
            points.append(next_point)
            magnitudes.append(next_magnitude)
            
            # Check if we've gone too far from origin (limit the field line length)
            if np.linalg.norm(next_point) > 10.0:
                break
        
        return np.array(points), np.array(magnitudes)
    
    def generate_field_lines(self, center, radius, count):
        """Generate field lines from points on a sphere"""
        # Generate points on a sphere
        phi = np.linspace(0, 2 * np.pi, int(np.sqrt(count)))
        theta = np.linspace(0, np.pi, int(np.sqrt(count)))
        phi, theta = np.meshgrid(phi, theta)
        phi = phi.flatten()[:count]
        theta = theta.flatten()[:count]
        
        x = radius * np.sin(theta) * np.cos(phi) + center[0]
        y = radius * np.sin(theta) * np.sin(phi) + center[1]
        z = radius * np.cos(theta) + center[2]
        
        seed_points = np.column_stack((x, y, z))
        
        # Trace field lines in both directions
        forward_lines = []
        backward_lines = []
        forward_magnitudes = []
        backward_magnitudes = []
        
        for seed in seed_points:
            # Forward direction
            points_f, magnitudes_f = self.trace_field_line(seed, direction=1)
            forward_lines.append(points_f)
            forward_magnitudes.append(magnitudes_f)
            
            # Backward direction
            points_b, magnitudes_b = self.trace_field_line(seed, direction=-1)
            backward_lines.append(points_b)
            backward_magnitudes.append(magnitudes_b)
        
        return forward_lines, forward_magnitudes, backward_lines, backward_magnitudes

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = InteractiveMagnetSim()
    sys.exit(app.exec_()) 