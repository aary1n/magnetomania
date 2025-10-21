import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.widgets import Button, Slider, TextBox
from mpl_toolkits.mplot3d import Axes3D
import subprocess
import os
import time

class InteractiveMagnetSim:
    def __init__(self):
        self.dipoles = []  # List of dipoles: (position, moment, color)
        self.current_dipole = None  # Currently selected dipole index
        
        # Default limits for visualization
        self.limit = 0.5
        
        # Set up the figure and axes
        self.fig = plt.figure(figsize=(12, 8))
        self.ax = self.fig.add_subplot(121, projection='3d')
        self.control_ax = self.fig.add_subplot(122)
        
        # Set up the plot
        self.setup_plot()
        
        # Set up the controls
        self.setup_controls()
        
        # Add the first dipole
        self.add_dipole([0, 0, 0], [0, 0, 1], 'red')
        
        # Update the plot
        self.update_plot()
        
    def setup_plot(self):
        # Configure the 3D axes
        self.ax.set_xlabel('X')
        self.ax.set_ylabel('Y')
        self.ax.set_zlabel('Z')
        self.ax.set_title('Magnetic Field Lines')
        
        # Set equal aspect ratio
        self.ax.set_box_aspect([1, 1, 1])
        
        # Set axis limits
        self.ax.set_xlim(-self.limit, self.limit)
        self.ax.set_ylim(-self.limit, self.limit)
        self.ax.set_zlim(-self.limit, self.limit)
        
        # Hide the control axes
        self.control_ax.axis('off')
    
    def setup_controls(self):
        # Remove existing controls
        for widget in self.fig.axes:
            if widget != self.ax and widget != self.control_ax:
                self.fig.delaxes(widget)
        
        # UI section title
        props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
        self.control_ax.text(0.5, 0.95, "Magnetic Dipole Controls", 
                 transform=self.control_ax.transAxes, ha="center",
                 va="top", fontsize=12, bbox=props)
        
        # Current dipole selector
        dipole_ax = plt.axes([0.65, 0.85, 0.25, 0.05])
        if len(self.dipoles) > 0:
            dipole_options = [f"Dipole {i+1}" for i in range(len(self.dipoles))]
            self.dipole_selector = plt.matplotlib.widgets.RadioButtons(
                dipole_ax, dipole_options, active=self.current_dipole or 0)
            self.dipole_selector.on_clicked(self.select_dipole)
        
        # Add dipole button
        add_button_ax = plt.axes([0.65, 0.77, 0.12, 0.05])
        self.add_button = Button(add_button_ax, 'Add Dipole')
        self.add_button.on_clicked(self.on_add_dipole)
        
        # Remove dipole button
        remove_button_ax = plt.axes([0.78, 0.77, 0.12, 0.05])
        self.remove_button = Button(remove_button_ax, 'Remove')
        self.remove_button.on_clicked(self.on_remove_dipole)
        
        # Position controls
        pos_x_ax = plt.axes([0.65, 0.67, 0.25, 0.03])
        pos_y_ax = plt.axes([0.65, 0.62, 0.25, 0.03])
        pos_z_ax = plt.axes([0.65, 0.57, 0.25, 0.03])
        
        self.control_ax.text(0.65, 0.71, "Position:", transform=self.control_ax.transAxes)
        self.pos_x_slider = Slider(pos_x_ax, 'X', -0.5, 0.5, valinit=0)
        self.pos_y_slider = Slider(pos_y_ax, 'Y', -0.5, 0.5, valinit=0)
        self.pos_z_slider = Slider(pos_z_ax, 'Z', -0.5, 0.5, valinit=0)
        
        self.pos_x_slider.on_changed(self.update_dipole_properties)
        self.pos_y_slider.on_changed(self.update_dipole_properties)
        self.pos_z_slider.on_changed(self.update_dipole_properties)
        
        # Moment controls
        mom_x_ax = plt.axes([0.65, 0.47, 0.25, 0.03])
        mom_y_ax = plt.axes([0.65, 0.42, 0.25, 0.03])
        mom_z_ax = plt.axes([0.65, 0.37, 0.25, 0.03])
        
        self.control_ax.text(0.65, 0.51, "Magnetic Moment:", transform=self.control_ax.transAxes)
        self.mom_x_slider = Slider(mom_x_ax, 'X', -1, 1, valinit=0)
        self.mom_y_slider = Slider(mom_y_ax, 'Y', -1, 1, valinit=0)
        self.mom_z_slider = Slider(mom_z_ax, 'Z', -1, 1, valinit=1)
        
        self.mom_x_slider.on_changed(self.update_dipole_properties)
        self.mom_y_slider.on_changed(self.update_dipole_properties)
        self.mom_z_slider.on_changed(self.update_dipole_properties)
        
        # Simulation controls
        sim_ax = plt.axes([0.65, 0.27, 0.25, 0.03])
        seed_ax = plt.axes([0.65, 0.22, 0.25, 0.03])
        seed_radius_ax = plt.axes([0.65, 0.17, 0.25, 0.03])
        
        self.control_ax.text(0.65, 0.31, "Simulation Settings:", transform=self.control_ax.transAxes)
        self.sim_slider = Slider(sim_ax, 'View Range', 0.1, 1.0, valinit=0.5)
        self.seed_slider = Slider(seed_ax, 'Field Lines', 10, 100, valinit=40, valstep=5)
        self.seed_radius_slider = Slider(seed_radius_ax, 'Seed Radius', 0.05, 0.3, valinit=0.15)
        
        self.sim_slider.on_changed(self.update_view_range)
        
        # Auto-update checkbox
        auto_update_ax = plt.axes([0.65, 0.12, 0.25, 0.03])
        self.auto_update_checkbox = plt.matplotlib.widgets.CheckButtons(
            auto_update_ax, ['Auto-update'], [False])
        self.auto_update_checkbox.on_clicked(self.toggle_auto_update)
        
        # Buttons for running the simulation
        run_button_ax = plt.axes([0.65, 0.06, 0.25, 0.05])
        self.run_button = Button(run_button_ax, 'Run Simulation')
        self.run_button.on_clicked(self.run_simulation)
        
        # Update sliders based on current dipole
        self.update_control_values()
        
        # Auto-update flag
        self.auto_update = False
    
    def toggle_auto_update(self, event):
        self.auto_update = not self.auto_update
        if self.auto_update:
            self.run_simulation(None)
    
    def select_dipole(self, label):
        # Extract the dipole number from the label
        dipole_num = int(label.split()[-1]) - 1
        self.current_dipole = dipole_num
        self.update_control_values()
        self.update_plot()
    
    def update_control_values(self):
        if self.current_dipole is not None and self.current_dipole < len(self.dipoles):
            pos, moment, _ = self.dipoles[self.current_dipole]
            
            # Update position sliders
            self.pos_x_slider.set_val(pos[0])
            self.pos_y_slider.set_val(pos[1])
            self.pos_z_slider.set_val(pos[2])
            
            # Update moment sliders
            self.mom_x_slider.set_val(moment[0])
            self.mom_y_slider.set_val(moment[1])
            self.mom_z_slider.set_val(moment[2])
    
    def update_dipole_properties(self, val):
        if self.current_dipole is not None and len(self.dipoles) > 0:
            # Get current values
            pos = [
                self.pos_x_slider.val,
                self.pos_y_slider.val,
                self.pos_z_slider.val
            ]
            
            moment = [
                self.mom_x_slider.val,
                self.mom_y_slider.val,
                self.mom_z_slider.val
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
                self.run_simulation(None)
    
    def update_view_range(self, val):
        self.limit = val
        self.ax.set_xlim(-self.limit, self.limit)
        self.ax.set_ylim(-self.limit, self.limit)
        self.ax.set_zlim(-self.limit, self.limit)
        self.fig.canvas.draw_idle()
    
    def on_add_dipole(self, event):
        # Generate a new color
        colors = ['red', 'blue', 'green', 'orange', 'purple', 'brown', 'pink', 'gray', 'olive', 'cyan']
        color = colors[len(self.dipoles) % len(colors)]
        
        # Add a new dipole at a random position near the origin
        pos = [np.random.uniform(-0.2, 0.2) for _ in range(3)]
        moment = [0, 0, 1]  # Default to z-direction
        self.add_dipole(pos, moment, color)
        
        # Select the new dipole
        self.current_dipole = len(self.dipoles) - 1
        
        # Refresh controls and plot
        self.setup_controls()
        self.update_control_values()
        self.update_plot()
        
        # Run simulation if auto-update is enabled
        if self.auto_update:
            self.run_simulation(None)
    
    def on_remove_dipole(self, event):
        if self.current_dipole is not None and len(self.dipoles) > 1:
            # Remove the current dipole
            self.dipoles.pop(self.current_dipole)
            
            # Update current dipole selection
            if self.current_dipole >= len(self.dipoles):
                self.current_dipole = len(self.dipoles) - 1
            
            # Refresh controls and plot
            self.setup_controls()
            self.update_control_values()
            self.update_plot()
            
            # Run simulation if auto-update is enabled
            if self.auto_update:
                self.run_simulation(None)
    
    def add_dipole(self, position, moment, color):
        self.dipoles.append((position, moment, color))
    
    def update_plot(self):
        # Clear the plot
        self.ax.clear()
        
        # Set up the axes again
        self.ax.set_xlabel('X')
        self.ax.set_ylabel('Y')
        self.ax.set_zlabel('Z')
        self.ax.set_title('Magnetic Field Lines')
        
        # Set equal aspect ratio
        self.ax.set_box_aspect([1, 1, 1])
        
        # Set axis limits
        self.ax.set_xlim(-self.limit, self.limit)
        self.ax.set_ylim(-self.limit, self.limit)
        self.ax.set_zlim(-self.limit, self.limit)
        
        # Get center of all dipoles
        if len(self.dipoles) > 0:
            all_positions = np.array([pos for pos, _, _ in self.dipoles])
            center = np.mean(all_positions, axis=0)
        else:
            center = np.array([0, 0, 0])
        
        # Plot dipoles
        for i, (pos, moment, color) in enumerate(self.dipoles):
            # Plot a small sphere at the dipole position
            u = np.linspace(0, 2 * np.pi, 20)
            v = np.linspace(0, np.pi, 20)
            r = 0.03
            x = r * np.outer(np.cos(u), np.sin(v)) + pos[0]
            y = r * np.outer(np.sin(u), np.sin(v)) + pos[1]
            z = r * np.outer(np.ones(np.size(u)), np.cos(v)) + pos[2]
            self.ax.plot_surface(x, y, z, color=color, alpha=0.7)
            
            # Calculate normalized moment for the arrow
            arrow_length = 0.1  # Base length
            arrow_x = moment[0] * arrow_length
            arrow_y = moment[1] * arrow_length
            arrow_z = moment[2] * arrow_length
            
            # Add an arrow to represent the dipole moment
            self.ax.quiver(pos[0], pos[1], pos[2], 
                          arrow_x, arrow_y, arrow_z, 
                          color=color, arrow_length_ratio=0.3, linewidth=3)
            
            # Add label
            self.ax.text(pos[0] + 0.05, pos[1] + 0.05, pos[2] + 0.05, f"D{i+1}", color=color)
            
            # Highlight the selected dipole
            if i == self.current_dipole:
                # Add a larger, translucent sphere around the selected dipole
                r_highlight = 0.05
                x = r_highlight * np.outer(np.cos(u), np.sin(v)) + pos[0]
                y = r_highlight * np.outer(np.sin(u), np.sin(v)) + pos[1]
                z = r_highlight * np.outer(np.ones(np.size(u)), np.cos(v)) + pos[2]
                self.ax.plot_surface(x, y, z, color=color, alpha=0.2)
        
        # Plot seed sphere (where field lines start)
        seed_radius = self.seed_radius_slider.val
        u = np.linspace(0, 2 * np.pi, 20)
        v = np.linspace(0, np.pi, 20)
        x = seed_radius * np.outer(np.cos(u), np.sin(v)) + center[0]
        y = seed_radius * np.outer(np.sin(u), np.sin(v)) + center[1]
        z = seed_radius * np.outer(np.ones(np.size(u)), np.cos(v)) + center[2]
        self.ax.plot_surface(x, y, z, color='lightgray', alpha=0.1)
                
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
                    
                    # Get field magnitudes for coloring
                    magnitudes = line_data['magnitude'].values
                    
                    # Normalize for coloring
                    if len(magnitudes) > 0:
                        norm = plt.Normalize(magnitudes.min(), magnitudes.max())
                        colors = plt.cm.plasma(norm(magnitudes))
                        
                        # Plot the line with gradient coloring
                        for i in range(len(x)-1):
                            self.ax.plot([x[i], x[i+1]], [y[i], y[i+1]], [z[i], z[i+1]], 
                                      color=colors[i], linewidth=1.5, alpha=0.7)
                    else:
                        # Fallback to simple line if no magnitudes
                        self.ax.plot(x, y, z, '-', linewidth=1.0, alpha=0.6)
            except Exception as e:
                print(f"Error loading field lines: {e}")
        
        self.fig.canvas.draw_idle()
    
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
            seed_count = int(self.seed_slider.val)
            seed_radius = self.seed_radius_slider.val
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
    
    def run_simulation(self, event):
        # Don't do anything if there are no dipoles
        if len(self.dipoles) == 0:
            print("No dipoles to simulate.")
            return
            
        # Create the simulation file
        self.create_simulation_file('custom_simulation.cpp')
        
        # Copy and compile the simulation file into the build directory
        import shutil
        shutil.copy('custom_simulation.cpp', 'build-basic/custom_simulation.cpp')
        
        # Compile the simulation
        try:
            print("Compiling simulation...")
            compile_cmd = (
                "cd build-basic && "
                "g++ -std=c++20 custom_simulation.cpp -o bin/Release/custom_simulation.exe "
                "-I../include -L./lib/Release -lmagnetsim"
            )
            
            result = subprocess.run(
                compile_cmd, 
                shell=True, 
                capture_output=True, 
                text=True
            )
            
            if result.returncode != 0:
                print(f"Compilation error: {result.stderr}")
                # Try with msvc
                msvc_cmd = (
                    "cd build-basic && "
                    "cl.exe /std:c++20 /EHsc /I..\\include custom_simulation.cpp "
                    "/link /LIBPATH:lib\\Release magnetsim.lib /OUT:bin\\Release\\custom_simulation.exe"
                )
                result = subprocess.run(
                    msvc_cmd, 
                    shell=True, 
                    capture_output=True, 
                    text=True
                )
                if result.returncode != 0:
                    print(f"MSVC compilation error: {result.stderr}")
                    return
            
            # Run the simulation
            print("Running simulation...")
            run_result = subprocess.run(
                "cd build-basic && bin\\Release\\custom_simulation.exe", 
                shell=True,
                capture_output=True,
                text=True
            )
            
            if run_result.returncode != 0:
                print(f"Runtime error: {run_result.stderr}")
                return
                
            print("Simulation completed - updating visualization")
            
            # Remove any existing field_lines.csv in the main directory 
            # and copy the one from build-basic
            if os.path.exists('field_lines.csv'):
                os.remove('field_lines.csv')
                
            if os.path.exists('build-basic/field_lines.csv'):
                shutil.copy('build-basic/field_lines.csv', 'field_lines.csv')
            
            # Update the plot after the simulation runs
            time.sleep(0.5)  # Wait a moment for file operations to complete
            self.update_plot()
            
        except Exception as e:
            print(f"Error running simulation: {e}")
    
    def show(self):
        plt.tight_layout()
        plt.show()

if __name__ == "__main__":
    sim = InteractiveMagnetSim()
    sim.show() 