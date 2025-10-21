import pandas as pd
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import numpy as np

# Load the field lines data
print("Loading field line data...")
data = pd.read_csv('field_lines.csv')

# Get unique line IDs
line_ids = data['line_id'].unique()
print(f"Found {len(line_ids)} field lines.")

# Create a 3D plot
fig = plt.figure(figsize=(10, 8))
ax = fig.add_subplot(111, projection='3d')

# Plot each field line with a different color
print("Plotting field lines...")
for line_id in line_ids:
    line_data = data[data['line_id'] == line_id]
    
    # Get coordinates
    x = line_data['x'].values
    y = line_data['y'].values
    z = line_data['z'].values
    
    # Get field magnitudes for coloring
    magnitudes = line_data['magnitude'].values
    
    # Plot the line with color based on field magnitude
    points = np.array([x, y, z]).T.reshape(-1, 1, 3)
    segments = np.concatenate([points[:-1], points[1:]], axis=1)
    
    # Plot as a simple line (for efficiency)
    ax.plot(x, y, z, '-', linewidth=1.5, alpha=0.8)
    
# Plot a small sphere at the origin to represent the dipole
u = np.linspace(0, 2 * np.pi, 20)
v = np.linspace(0, np.pi, 20)
r = 0.05
x = r * np.outer(np.cos(u), np.sin(v))
y = r * np.outer(np.sin(u), np.sin(v))
z = r * np.outer(np.ones(np.size(u)), np.cos(v))
ax.plot_surface(x, y, z, color='red', alpha=0.7)

# Add an arrow to represent the dipole moment (in z-direction)
arrow_length = 0.2
ax.quiver(0, 0, 0, 0, 0, arrow_length, color='red', arrow_length_ratio=0.3, linewidth=3)

# Set labels and title
ax.set_xlabel('X')
ax.set_ylabel('Y')
ax.set_zlabel('Z')
ax.set_title('Magnetic Field Lines of a Dipole')

# Set equal aspect ratio
ax.set_box_aspect([1, 1, 1])

# Set axis limits
limit = 0.4
ax.set_xlim(-limit, limit)
ax.set_ylim(-limit, limit)
ax.set_zlim(-limit, limit)

print("Saving visualization to 'field_lines_3d.png'...")
plt.savefig('field_lines_3d.png', dpi=300)

print("Showing interactive plot... (close the window to exit)")
plt.show() 