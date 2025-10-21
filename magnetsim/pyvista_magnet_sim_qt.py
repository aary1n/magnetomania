import numpy as np
import pandas as pd
import pyvista as pv
import subprocess
import os
import time
import sys
import threading
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                           QSlider, QPushButton, QLabel, QRadioButton, QButtonGroup, QCheckBox,
                           QProgressBar, QMessageBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread

# Custom worker class for threading
class SimulationWorker(QObject):
    finished = pyqtSignal()
    progress = pyqtSignal(int)
    error = pyqtSignal(str)
    
    def __init__(self, dipoles, seed_radius, seed_count, limit):
        super().__init__()
        self.dipoles = dipoles.copy()  # Make a copy to avoid thread issues
        self.seed_radius = seed_radius
        self.seed_count = seed_count
        self.limit = limit
        
    def create_simulation_file(self, filename):
        with open(filename, 'w') as f:
            f.write('''#include "magnetsim/core/simulation.hpp"

#include <iostream>
#include <vector>
#include <cmath>
#include <fstream>
#include <sstream>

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
            
            # For colored field lines by dipole, we need to trace separately for each dipole
            # This requires more work in the C++ code
            f.write(f'''    // Open file for writing
    std::ofstream outFile("field_lines.csv");
    if (!outFile.is_open()) {{
        std::cerr << "Failed to open output file." << std::endl;
        return 1;
    }}
    
    // Write header
    outFile << "line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude,dipole_id" << std::endl;
    
    // Trace field lines for each dipole
    FieldLineTracingOptions options;
    options.maxLength = {self.limit * 4}; // Longer max length to avoid premature termination
    options.maxSteps = 2000;
    options.terminationThreshold = 1e-6;
    
    int totalSeedCount = {self.seed_count};
    int dipolesCount = sim.get_dipole_count();
    int seedsPerDipole = totalSeedCount / dipolesCount;
    if (seedsPerDipole < 5) seedsPerDipole = 5; // Minimum seeds per dipole
    
    // For each dipole, generate seeds near that dipole and trace field lines
    for (int dipole_id = 0; dipole_id < dipolesCount; dipole_id++) {{
        // Get the dipole position
        Vector3d dipole_pos = sim.get_dipole_position(dipole_id);
        
        // Generate seeds around this dipole
        auto seeds = sim.seed_sphere({{dipole_pos[0], dipole_pos[1], dipole_pos[2]}}, {self.seed_radius}, seedsPerDipole);
        
        // Trace field lines for these seeds
        auto field_lines = sim.trace_field_lines(seeds, options);
        
        // Write these field lines to CSV with the dipole ID
        int line_id = 0;
        for (const auto& line : field_lines) {{
            int point_id = 0;
            for (const auto& point : line) {{
                Vector3d field = sim.calculate_field(point);
                double magnitude = field.norm();
                
                outFile << line_id << "," << point_id << "," 
                       << point.x() << "," << point.y() << "," << point.z() << ","
                       << field.x() << "," << field.y() << "," << field.z() << ","
                       << magnitude << "," << dipole_id << std::endl;
                       
                point_id++;
            }}
            line_id++;
        }}
    }}
    
    // Also generate some field lines from the center for overall field visualization
    auto center_seeds = sim.seed_sphere({center_str}, {self.seed_radius}, totalSeedCount / 3);
    auto center_field_lines = sim.trace_field_lines(center_seeds, options);
    
    // Write these center field lines with a special dipole_id (-1)
    int line_id_offset = dipolesCount * 100; // Offset to avoid overlap
    int line_id = 0;
    for (const auto& line : center_field_lines) {{
        int point_id = 0;
        for (const auto& point : line) {{
            Vector3d field = sim.calculate_field(point);
            double magnitude = field.norm();
            
            outFile << (line_id + line_id_offset) << "," << point_id << "," 
                   << point.x() << "," << point.y() << "," << point.z() << ","
                   << field.x() << "," << field.y() << "," << field.z() << ","
                   << magnitude << "," << -1 << std::endl;
                   
            point_id++;
        }}
        line_id++;
    }}
    
    outFile.close();
    std::cout << "Field line data written to field_lines.csv" << std::endl;
    
    // Return success
    return 0;
}}
''')
    
    def run_simulation(self):
        try:
            # Create the simulation file
            self.create_simulation_file('custom_simulation.cpp')
            self.progress.emit(10)
            
            # Copy the simulation file into the build directory
            import shutil
            shutil.copy('custom_simulation.cpp', 'build-basic/custom_simulation.cpp')
            self.progress.emit(20)
            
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
            self.progress.emit(30)
            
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
            
            self.progress.emit(50)
            
            if result.returncode != 0:
                # Try alternative compiler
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
                    self.error.emit("Compilation failed. Using fallback Python implementation.")
                    self.simulate_field_lines()
                    return
            
            # Run the simulation
            self.progress.emit(70)
            run_cmd = 'cd build-basic && bin\\Release\\custom_simulation.exe'
            
            run_result = subprocess.run(
                run_cmd, 
                shell=True,
                capture_output=True,
                text=True
            )
            
            if run_result.returncode != 0:
                self.error.emit("Runtime error. Using fallback Python implementation.")
                self.simulate_field_lines()
                return
                
            self.progress.emit(90)
            
            # Remove any existing field_lines.csv in the main directory 
            # and copy the one from build-basic
            if os.path.exists('field_lines.csv'):
                os.remove('field_lines.csv')
                
            if os.path.exists('build-basic/field_lines.csv'):
                shutil.copy('build-basic/field_lines.csv', 'field_lines.csv')
                # Clean/validate the CSV if needed
                self.clean_field_lines_csv('field_lines.csv')
            else:
                self.error.emit("No field_lines.csv found. Using fallback Python implementation.")
                self.simulate_field_lines()
                return
            
            self.progress.emit(100)
            self.finished.emit()
            
        except Exception as e:
            self.error.emit(f"Error: {str(e)}")
            self.simulate_field_lines()
    
    def clean_field_lines_csv(self, filename):
        """Clean and validate field line data to prevent visualization issues"""
        try:
            # Read the CSV
            df = pd.read_csv(filename)
            
            # Check if we have the dipole_id column, add it if not
            if 'dipole_id' not in df.columns:
                df['dipole_id'] = 0
            
            # Limit the number of field lines to a reasonable number per dipole
            max_lines_per_dipole = 25
            
            # Group by dipole_id first
            dipole_groups = df.groupby('dipole_id')
            
            # Create a new empty dataframe with the same columns
            new_df = pd.DataFrame(columns=df.columns)
            
            # Process each dipole group
            for dipole_id, group in dipole_groups:
                # For each dipole, limit the number of lines
                line_ids = group['line_id'].unique()
                if len(line_ids) > max_lines_per_dipole:
                    # Keep only the first max_lines_per_dipole line_ids
                    keep_ids = line_ids[:max_lines_per_dipole]
                    group = group[group['line_id'].isin(keep_ids)]
                
                # Ensure coordinates are within reasonable bounds
                view_limit = self.limit * 3
                group = group[
                    (group['x'].abs() <= view_limit) & 
                    (group['y'].abs() <= view_limit) & 
                    (group['z'].abs() <= view_limit)
                ]
                
                # Append to our new dataframe
                new_df = pd.concat([new_df, group])
            
            # Ensure each line has a minimum number of points
            min_points = 5
            line_counts = new_df.groupby(['dipole_id', 'line_id']).size()
            valid_lines = line_counts[line_counts >= min_points].reset_index()[['dipole_id', 'line_id']]
            
            # Filter to keep only valid lines
            new_df = pd.merge(
                new_df, 
                valid_lines, 
                on=['dipole_id', 'line_id'], 
                how='inner'
            )
            
            # Write back to file
            new_df.to_csv(filename, index=False)
            
        except Exception as e:
            print(f"Error cleaning field lines CSV: {e}")
            # If cleaning fails, create a minimal valid CSV
            with open(filename, 'w') as f:
                f.write('line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude,dipole_id\n')
                f.write('0,0,0,0,0,0,0,1,1,0\n')
                f.write('0,1,0,0,0.1,0,0,1,1,0\n')
    
    def simulate_field_lines(self):
        """Fallback method to simulate field lines in Python if C++ compilation fails"""
        self.progress.emit(50)
        
        # Create a field simulator
        simulator = MagneticFieldSimulator()
        
        # Add all dipoles to the simulator
        for pos, moment, _ in self.dipoles:
            simulator.add_dipole(pos, moment)
        
        # Get center of all dipoles
        all_positions = np.array([pos for pos, _, _ in self.dipoles])
        center = np.mean(all_positions, axis=0)
        
        self.progress.emit(70)
        
        # Open the CSV file for writing field lines
        with open('field_lines.csv', 'w') as f:
            # Write header - now with dipole_id column
            f.write('line_id,point_id,x,y,z,field_x,field_y,field_z,magnitude,dipole_id\n')
            
            # Calculate seeds per dipole
            total_seeds = min(self.seed_count, 100)  # Cap at 100 total seeds
            seeds_per_dipole = max(5, total_seeds // len(self.dipoles))  # At least 5 seeds per dipole
            
            # For each dipole, generate seeds around it and trace field lines
            for dipole_id, (dipole_pos, _, _) in enumerate(self.dipoles):
                # Generate field lines from around this dipole
                forward_lines, forward_magnitudes, backward_lines, backward_magnitudes = \
                    simulator.generate_field_lines(dipole_pos, self.seed_radius, seeds_per_dipole)
                
                # Write forward lines for this dipole
                for i, (line, magnitudes) in enumerate(zip(forward_lines, forward_magnitudes)):
                    # Limit to a reasonable number per dipole
                    if i >= 25:
                        break
                        
                    # Unique line_id for this dipole (use dipole_id * 100 + i to ensure uniqueness)
                    line_id = dipole_id * 100 + i
                    
                    for j, (point, mag) in enumerate(zip(line, magnitudes)):
                        # Skip points that are too far from center
                        if np.linalg.norm(point) > self.limit * 3:
                            continue
                            
                        # Calculate field direction
                        if mag > 0:
                            field = simulator.calculate_field(point)
                            field_norm = np.linalg.norm(field)
                            if field_norm > 0:
                                field = field / field_norm * mag
                            else:
                                field = np.zeros(3)
                        else:
                            field = np.zeros(3)
                        
                        f.write(f'{line_id},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag},{dipole_id}\n')
                
                # Write backward lines for this dipole
                for i, (line, magnitudes) in enumerate(zip(backward_lines, backward_magnitudes)):
                    # Limit to a reasonable number per dipole
                    if i >= 25:
                        break
                        
                    # Continue line_id numbering
                    line_id = dipole_id * 100 + i + 50  # offset to distinguish from forward lines
                    
                    for j, (point, mag) in enumerate(zip(line, magnitudes)):
                        # Skip points that are too far from center
                        if np.linalg.norm(point) > self.limit * 3:
                            continue
                            
                        # Calculate field direction
                        if mag > 0:
                            field = simulator.calculate_field(point)
                            field_norm = np.linalg.norm(field)
                            if field_norm > 0:
                                field = field / field_norm * mag
                            else:
                                field = np.zeros(3)
                        else:
                            field = np.zeros(3)
                        
                        f.write(f'{line_id},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag},{dipole_id}\n')
            
            # Also generate some field lines from the center for overall field visualization
            center_forward_lines, center_forward_mags, center_backward_lines, center_backward_mags = \
                simulator.generate_field_lines(center, self.seed_radius, total_seeds // 3)
            
            # Write center field lines with special dipole_id (-1)
            center_dipole_id = -1
            line_id_offset = len(self.dipoles) * 100  # To avoid overlap
            
            # Forward center lines
            for i, (line, magnitudes) in enumerate(zip(center_forward_lines, center_forward_mags)):
                if i >= 15:  # Limit center lines
                    break
                    
                line_id = line_id_offset + i
                
                for j, (point, mag) in enumerate(zip(line, magnitudes)):
                    if np.linalg.norm(point) > self.limit * 3:
                        continue
                        
                    if mag > 0:
                        field = simulator.calculate_field(point)
                        field_norm = np.linalg.norm(field)
                        if field_norm > 0:
                            field = field / field_norm * mag
                        else:
                            field = np.zeros(3)
                    else:
                        field = np.zeros(3)
                    
                    f.write(f'{line_id},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag},{center_dipole_id}\n')
            
            # Backward center lines
            for i, (line, magnitudes) in enumerate(zip(center_backward_lines, center_backward_mags)):
                if i >= 15:  # Limit center lines
                    break
                    
                line_id = line_id_offset + 50 + i  # Offset for backward lines
                
                for j, (point, mag) in enumerate(zip(line, magnitudes)):
                    if np.linalg.norm(point) > self.limit * 3:
                        continue
                        
                    if mag > 0:
                        field = simulator.calculate_field(point)
                        field_norm = np.linalg.norm(field)
                        if field_norm > 0:
                            field = field / field_norm * mag
                        else:
                            field = np.zeros(3)
                    else:
                        field = np.zeros(3)
                    
                    f.write(f'{line_id},{j},{point[0]},{point[1]},{point[2]},{field[0]},{field[1]},{field[2]},{mag},{center_dipole_id}\n')
        
        self.progress.emit(100)
        self.finished.emit()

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
        self.simulation_running = False
        
        # Create the plotter in a separate window
        self.plotter = pv.Plotter(window_size=[800, 600])
        
        # Setup PyQt UI
        self.init_ui()
        
        # Add the first dipole
        self.add_dipole([0, 0, 0], [0, 0, 1], 'red')
        
        # Update the dipole controls
        self.update_control_values()
        
        # Setup the plot initially
        self.setup_plot()
        
        # Show the window
        self.show()

        # Show the plotter window separately and initialize
        self.plotter.show(interactive_update=True)
        
        # Update the plot after showing
        self.update_plot()
        
    def init_ui(self):
        # Main layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QVBoxLayout(self.central_widget)
        
        # Title
        title_label = QLabel("MagnetSim Controls")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        main_layout.addWidget(title_label)
        
        # Status bar
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignCenter)
        status_layout = QHBoxLayout()
        status_layout.addWidget(self.status_label)
        main_layout.addLayout(status_layout)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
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
        
        main_layout.addLayout(dipole_group_layout)
        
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
        
        main_layout.addLayout(position_group)
        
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
        
        main_layout.addLayout(moment_group)
        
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
        
        main_layout.addLayout(sim_group)
        
        # Auto-update checkbox
        auto_update_layout = QHBoxLayout()
        self.auto_update_checkbox = QCheckBox("Auto-update")
        self.auto_update_checkbox.stateChanged.connect(self.toggle_auto_update)
        auto_update_layout.addWidget(self.auto_update_checkbox)
        main_layout.addLayout(auto_update_layout)
        
        # Run and Reset buttons
        run_button_layout = QHBoxLayout()
        self.run_button = QPushButton("Run Simulation")
        self.run_button.clicked.connect(self.run_simulation)
        self.run_button.setStyleSheet("font-size: 12pt; font-weight: bold; padding: 8px;")
        
        # Add Reset button
        self.reset_button = QPushButton("Reset View")
        self.reset_button.clicked.connect(self.reset_visualization)
        self.reset_button.setStyleSheet("font-size: 12pt; padding: 8px;")
        
        run_button_layout.addWidget(self.run_button)
        run_button_layout.addWidget(self.reset_button)
        main_layout.addLayout(run_button_layout)
        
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
        self.resize(400, 650)
    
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
        value_label.setMinimumWidth(40)
        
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
        # Set up the camera
        self.plotter.camera_position = [(2, 2, 2), (0, 0, 0), (0, 0, 1)]
        
        # Set up axes
        self.plotter.add_axes()
        
        # Set up bounds
        self.plotter.show_bounds(grid=True, bounds=[-self.limit, self.limit, 
                                -self.limit, self.limit, 
                                -self.limit, self.limit])
    
    def toggle_auto_update(self, state):
        self.auto_update = state == Qt.Checked
        if self.auto_update and not self.simulation_running:
            self.status_label.setText("Auto-update enabled")
            QTimer.singleShot(100, lambda: self.run_simulation())
    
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
            
            # Update the plot - use a timer to prevent UI blockage
            # For sliders, we want quick visual feedback without full redraw
            if hasattr(self, 'update_timer'):
                self.update_timer.stop()
            
            self.update_timer = QTimer()
            self.update_timer.setSingleShot(True)
            self.update_timer.timeout.connect(self.update_plot)
            self.update_timer.start(50)  # Short delay for smoothness
            
            # Run simulation if auto-update is enabled
            if self.auto_update and not self.simulation_running:
                # Debounce simulation runs to prevent too frequent updates
                if hasattr(self, 'sim_timer'):
                    self.sim_timer.stop()
                
                self.sim_timer = QTimer()
                self.sim_timer.setSingleShot(True)
                self.sim_timer.timeout.connect(self.run_simulation)
                self.sim_timer.start(500)  # Longer delay for simulation
    
    def update_view_range(self, value):
        self.limit = value / 100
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
        # Use a timer to process Qt events while updating the plot
        # This prevents UI freezing during visualization updates
        QApplication.processEvents()
        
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
        
        # Define field line colors - distinct from dipole colors
        field_line_colors = ['cyan', 'magenta', 'yellow', 'lime', 'orange', 'violet', 'gold', 'turquoise', 'coral', 'indigo']
        
        # Add each dipole object (keep visualization efficient)
        for i, (pos, moment, color) in enumerate(self.dipoles):
            # Create a sphere for the dipole (simplified geometry)
            sphere = pv.Sphere(radius=0.03, center=pos, phi_resolution=10, theta_resolution=10)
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
                highlight_sphere = pv.Sphere(radius=0.05, center=pos, phi_resolution=10, theta_resolution=10)
                self.plotter.add_mesh(highlight_sphere, color=color, style='wireframe', line_width=2)
        
        # Plot seed sphere with lower resolution for better performance
        seed_sphere = pv.Sphere(radius=self.seed_radius, center=center, 
                               phi_resolution=10, theta_resolution=10)
        self.plotter.add_mesh(seed_sphere, color='lightgray', opacity=0.1, style='wireframe')
        
        # Allow UI updates before processing field lines
        QApplication.processEvents()
                
        # Load and plot field lines if they exist
        if os.path.exists('field_lines.csv'):
            try:
                # Check if the file is empty or malformed
                file_size = os.path.getsize('field_lines.csv')
                
                if file_size == 0:
                    self.status_label.setText("Field lines file is empty")
                    return
                
                # Read the data with pandas for better data handling
                try:
                    # Use pandas to read and validate the CSV file
                    df = pd.read_csv('field_lines.csv')
                    
                    # Check if we have dipole_id column, add it if not
                    if 'dipole_id' not in df.columns:
                        df['dipole_id'] = 0  # Assume all are from dipole 0
                    
                    # Create a mapping of dipole_id to field line color
                    # This ensures each dipole gets its own distinct color for field lines
                    field_line_color_map = {}
                    
                    # First get all unique dipole_ids
                    unique_dipole_ids = sorted(df['dipole_id'].unique())
                    
                    # Map each dipole_id to a field line color (different from dipole color)
                    for idx, dipole_id in enumerate(unique_dipole_ids):
                        if dipole_id == -1:  # Center field lines
                            field_line_color_map[dipole_id] = 'white'  # Keep center lines white
                        else:
                            # Ensure each dipole gets a unique color, cycling through the available colors
                            color_idx = idx % len(field_line_colors)
                            field_line_color_map[dipole_id] = field_line_colors[color_idx]
                    
                    # Group by dipole_id and line_id
                    # This gives us one group per field line per dipole
                    groups = df.groupby(['dipole_id', 'line_id'])
                    
                    # Max lines per dipole for performance
                    max_lines_per_dipole = 25
                    
                    # Track lines per dipole
                    lines_per_dipole = {}
                    
                    # Add legend labels for field line colors
                    legend_entries = []
                    
                    # Process each group (one field line)
                    for (dipole_id, line_id), line_data in groups:
                        # Skip if we've reached max lines for this dipole
                        lines_per_dipole[dipole_id] = lines_per_dipole.get(dipole_id, 0) + 1
                        if lines_per_dipole[dipole_id] > max_lines_per_dipole:
                            continue
                        
                        # Limit points per line for performance
                        max_points_per_line = 200
                        if len(line_data) > max_points_per_line:
                            skip = len(line_data) // max_points_per_line
                            line_data = line_data.iloc[::skip, :]
                        
                        # Skip if too few points
                        if len(line_data) < 2:
                            continue
                        
                        # Extract points and magnitudes
                        points = line_data[['x', 'y', 'z']].values
                        magnitudes = line_data['magnitude'].values
                        
                        # Validate points (avoid NaN or inf values)
                        bad_points = np.any(np.isnan(points) | np.isinf(points), axis=1)
                        if np.any(bad_points):
                            points = points[~bad_points]
                            magnitudes = magnitudes[~bad_points]
                        
                        # Skip if too few points after filtering
                        if len(points) < 2:
                            continue
                        
                        try:
                            # Create spline through points
                            points = points.astype(np.float32)
                            spline = pv.Spline(points, len(points))
                            
                            # Get the color for this dipole from our map
                            if dipole_id in field_line_color_map:
                                color = field_line_color_map[dipole_id]
                            else:
                                # Fallback to a default color
                                color = 'gray'
                            
                            # Center field lines (dipole_id = -1) get colored by magnitude
                            if dipole_id == -1:
                                # Normalize magnitudes for coloring
                                if np.max(magnitudes) > np.min(magnitudes):
                                    normalized_mags = (magnitudes - np.min(magnitudes)) / (np.max(magnitudes) - np.min(magnitudes))
                                else:
                                    normalized_mags = np.ones_like(magnitudes) * 0.5
                                
                                self.plotter.add_mesh(spline, scalars=normalized_mags, line_width=2,
                                                      cmap='plasma', opacity=0.7, render_lines_as_tubes=False,
                                                      scalar_bar_args={'title': 'Field Strength'})
                                
                                # Add legend entry for center fields if not already added
                                if -1 not in legend_entries:
                                    legend_entries.append(-1)
                            else:
                                # Use the assigned color for this dipole
                                self.plotter.add_mesh(spline, color=color, line_width=2, 
                                                      opacity=0.7, render_lines_as_tubes=False)
                                
                                # Add legend entry for this dipole if not already added
                                if dipole_id not in legend_entries:
                                    legend_entries.append(dipole_id)
                            
                        except Exception as e:
                            print(f"Error creating spline for line {line_id}: {e}")
                        
                        # Allow UI to process events occasionally
                        if lines_per_dipole[dipole_id] % 5 == 0:
                            QApplication.processEvents()
                    
                    # Add a legend to show which color corresponds to which dipole
                    if len(legend_entries) > 0:
                        legend_labels = []
                        legend_colors = []
                        
                        for dipole_id in legend_entries:
                            if dipole_id == -1:
                                label = "Center Fields"
                                color = 'white'
                            else:
                                # Use 1-based index for user-friendly labeling
                                label = f"Dipole {dipole_id+1} Fields"
                                color = field_line_color_map[dipole_id]
                                
                            legend_labels.append(label)
                            legend_colors.append(color)
                        
                        # Add the legend
                        self.plotter.add_legend(labels=legend_labels, colors=legend_colors, size=(0.15, 0.15), 
                                              loc='upper right', face=None, bcolor=None)
                    
                except Exception as e:
                    print(f"Error processing field lines with pandas: {e}")
                    self.status_label.setText(f"Error with field lines: {str(e)[:50]}")
                    
                    # Fallback to simpler line-by-line processing if pandas fails
                    try:
                        # Read the data in chunks for better performance
                        line_id_groups = {}
                        dipole_id_map = {}  # Map line_id to dipole_id
                        
                        with open('field_lines.csv', 'r') as f:
                            # Check for header with dipole_id
                            header = next(f).strip().split(',')
                            has_dipole_id = 'dipole_id' in header
                            dipole_id_index = header.index('dipole_id') if has_dipole_id else -1
                            
                            for line in f:
                                try:
                                    parts = line.strip().split(',')
                                    if len(parts) >= 9:  # Ensure line has enough data
                                        line_id = int(parts[0])
                                        
                                        # Get dipole_id if available
                                        dipole_id = int(parts[dipole_id_index]) if has_dipole_id and dipole_id_index < len(parts) else 0
                                        
                                        # Store mapping
                                        dipole_id_map[line_id] = dipole_id
                                        
                                        if line_id not in line_id_groups:
                                            line_id_groups[line_id] = []
                                        
                                        line_id_groups[line_id].append(line)
                                except:
                                    # Skip invalid lines
                                    pass
                        
                        # Create color mapping for dipole_ids
                        unique_dipole_ids = set(dipole_id_map.values())
                        field_line_color_map = {}
                        
                        # Assign colors to dipole_ids
                        for idx, dipole_id in enumerate(sorted(unique_dipole_ids)):
                            if dipole_id == -1:  # Center field lines
                                field_line_color_map[dipole_id] = 'white'
                            else:
                                # Ensure each dipole gets a unique color
                                color_idx = idx % len(field_line_colors)
                                field_line_color_map[dipole_id] = field_line_colors[color_idx]
                        
                        # Count lines per dipole
                        lines_per_dipole = {}
                        for line_id in line_id_groups:
                            dipole_id = dipole_id_map.get(line_id, 0)
                            lines_per_dipole[dipole_id] = lines_per_dipole.get(dipole_id, 0) + 1
                        
                        # Process groups but limit by dipole
                        processed_lines = 0
                        legend_entries = []
                        
                        for line_id, lines in line_id_groups.items():
                            dipole_id = dipole_id_map.get(line_id, 0)
                            
                            # Skip if too many lines for this dipole
                            if lines_per_dipole.get(dipole_id, 0) > max_lines_per_dipole:
                                continue
                            
                            # Limit points per line
                            if len(lines) > 200:
                                # Sample every n-th point
                                skip = len(lines) // 200
                                lines = lines[::skip]
                            
                            points = []
                            magnitudes = []
                            
                            for line in lines:
                                try:
                                    parts = line.strip().split(',')
                                    x, y, z = float(parts[2]), float(parts[3]), float(parts[4])
                                    magnitude = float(parts[8])
                                    
                                    # Skip invalid or distant points
                                    if (np.isnan(x) or np.isnan(y) or np.isnan(z) or
                                        np.isinf(x) or np.isinf(y) or np.isinf(z) or
                                        max(abs(x), abs(y), abs(z)) > self.limit * 4):
                                        continue
                                    
                                    points.append([x, y, z])
                                    magnitudes.append(magnitude)
                                except:
                                    # Skip invalid entries
                                    pass
                            
                            # Skip if too few points
                            if len(points) < 2:
                                continue
                            
                            try:
                                # Create the spline
                                points_array = np.array(points, dtype=np.float32)
                                spline = pv.Spline(points_array, len(points_array))
                                
                                # Get color for this dipole from the color map
                                if dipole_id in field_line_color_map:
                                    color = field_line_color_map[dipole_id]
                                else:
                                    color = 'gray'  # Default
                                
                                # Center field lines (dipole_id = -1) get colored by magnitude
                                if dipole_id == -1:
                                    # Color by magnitude
                                    if max(magnitudes) > min(magnitudes):
                                        normalized_mags = (np.array(magnitudes) - min(magnitudes)) / (max(magnitudes) - min(magnitudes))
                                    else:
                                        normalized_mags = np.ones_like(magnitudes) * 0.5
                                    
                                    self.plotter.add_mesh(spline, scalars=normalized_mags, line_width=2,
                                                          cmap='plasma', opacity=0.7, render_lines_as_tubes=False,
                                                          scalar_bar_args={'title': 'Field Strength'})
                                    
                                    # Add legend entry for center fields
                                    if -1 not in legend_entries:
                                        legend_entries.append(-1)
                                else:
                                    # Other field lines get colored by their dipole
                                    self.plotter.add_mesh(spline, color=color, line_width=2, 
                                                          opacity=0.7, render_lines_as_tubes=False)
                                    
                                    # Add legend entry for this dipole
                                    if dipole_id not in legend_entries:
                                        legend_entries.append(dipole_id)
                                
                                processed_lines += 1
                                
                            except Exception as e:
                                print(f"Error creating spline for line {line_id}: {e}")
                            
                            # Give UI a chance to process events
                            if processed_lines % 5 == 0:
                                QApplication.processEvents()
                            
                            # Limit total number of lines
                            if processed_lines >= 100:
                                break
                        
                        # Add a legend to show which color corresponds to which dipole
                        if len(legend_entries) > 0:
                            legend_labels = []
                            legend_colors = []
                            
                            for dipole_id in legend_entries:
                                if dipole_id == -1:
                                    label = "Center Fields"
                                    color = 'white'
                                else:
                                    # Use 1-based index for user-friendly labeling
                                    label = f"Dipole {dipole_id+1} Fields"
                                    color = field_line_color_map[dipole_id]
                                    
                                legend_labels.append(label)
                                legend_colors.append(color)
                            
                            # Add the legend
                            self.plotter.add_legend(labels=legend_labels, colors=legend_colors, size=(0.15, 0.15), 
                                                  loc='upper right', face=None, bcolor=None)
                                
                    except Exception as e:
                        self.status_label.setText(f"Error with field lines: {str(e)[:50]}")
                        print(f"Error with fallback field line processing: {e}")
            
            except Exception as e:
                self.status_label.setText(f"Error loading field lines: {str(e)[:50]}")
                print(f"Error loading field lines: {e}")
        
        # Reset camera and render
        self.plotter.reset_camera()
        
        # Set fixed camera position
        self.plotter.camera_position = [(2, 2, 2), (0, 0, 0), (0, 0, 1)]
        
        # Use render instead of update for better compatibility
        self.plotter.render()
    
    def run_simulation(self):
        # Don't do anything if there are no dipoles
        if len(self.dipoles) == 0:
            self.status_label.setText("No dipoles to simulate")
            return
            
        # Check if simulation is already running
        if self.simulation_running:
            self.status_label.setText("Simulation already in progress")
            return
            
        # Set state to running
        self.simulation_running = True
        self.run_button.setEnabled(False)
        self.status_label.setText("Running simulation...")
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        
        # Create worker
        self.worker = SimulationWorker(
            self.dipoles, 
            self.seed_radius, 
            int(self.field_lines_slider.value()),
            self.limit
        )
        
        # Create thread
        self.thread = QThread()
        self.worker.moveToThread(self.thread)
        
        # Connect signals
        self.thread.started.connect(self.worker.run_simulation)
        self.worker.finished.connect(self.simulation_complete)
        self.worker.progress.connect(self.update_progress)
        self.worker.error.connect(self.simulation_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        
        # Start the thread
        self.thread.start()
    
    def update_progress(self, value):
        self.progress_bar.setValue(value)
    
    def simulation_error(self, message):
        self.status_label.setText(message)
    
    def simulation_complete(self):
        self.simulation_running = False
        self.run_button.setEnabled(True)
        self.status_label.setText("Simulation complete")
        self.progress_bar.setVisible(False)
        
        # Update the plot with the new field lines
        QTimer.singleShot(100, self.update_plot)

    def reset_visualization(self):
        """Reset the visualization to default state without affecting dipoles"""
        try:
            # Delete any existing field line data file
            if os.path.exists('field_lines.csv'):
                try:
                    os.remove('field_lines.csv')
                except:
                    pass
            
            # Reset view limits
            self.limit = 0.5
            self.view_range_slider.setValue(int(self.limit * 100))
            
            # Reset seed count and radius
            self.seed_count = 40
            self.field_lines_slider.setValue(self.seed_count)
            
            self.seed_radius = 0.15
            self.seed_radius_slider.setValue(int(self.seed_radius * 100))
            
            # Update status
            self.status_label.setText("Visualization reset to default")
            
            # Clear and update the plot
            self.plotter.clear()
            self.setup_plot()  # Reset axes and bounds
            self.update_plot() # Redraw dipoles without field lines
            
            # Reset camera to default position
            self.plotter.camera_position = [(2, 2, 2), (0, 0, 0), (0, 0, 1)]
            self.plotter.reset_camera()
            self.plotter.render()
            
        except Exception as e:
            self.status_label.setText(f"Error during reset: {str(e)[:50]}")
            print(f"Error during reset: {e}")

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