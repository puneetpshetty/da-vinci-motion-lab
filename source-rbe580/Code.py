import csv
import pandas as pd
import os
import glob
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import numpy as np

# Function to process the entire CSV file
def process_csv(file_path):
    positions = []
    orientations = []
    times = []
    first_timestamp = None

    with open(file_path, 'r') as csvfile:
        csv_reader = csv.reader(csvfile)
        for row in csv_reader:
            if row:  # Check if the row is not empty
                try:
                    # Process the row and extract the data
                    clean_data = row[0].strip().rstrip(',') # Remove whitespace and trailing comma
                    parsed_data = list(map(float, clean_data.split(',')))  # Split and convert to floats
                    position = parsed_data[0:3]
                    orientation = parsed_data[3:6]
                    timestamp = parsed_data[6]
                    
                    # Normalize the first timestamp to zero
                    if first_timestamp is None:
                        first_timestamp = timestamp
                    normalized_timestamp = timestamp - first_timestamp
                    
                    # Store the processed data
                    positions.append(position)
                    orientations.append(orientation)
                    times.append(normalized_timestamp)

                except ValueError as e:
                    # Handle rows that cannot be converted to float
                    print(f"Skipping row due to error: {e}")

    # Create a DataFrame from the extracted data
    processed_data = pd.DataFrame({
        'Position_X': [pos[0] for pos in positions],
        'Position_Y': [pos[1] for pos in positions],
        'Position_Z': [pos[2] for pos in positions],
        'Orientation_Z': [ori[0] for ori in orientations],
        'Orientation_Y': [ori[1] for ori in orientations],
        'Orientation_X': [ori[2] for ori in orientations],
        'Time': times
    })

    return processed_data

def create_datasets(data_directory):
    paired_datasets = {}

    # Get a list of all 'measure' CSV files
    measure_files = glob.glob(os.path.join(data_directory, 'measure*.csv'))

    for measure_file in measure_files:
        # Get the base name and construct the corresponding 'setpoint' filename
        base_name = os.path.basename(measure_file)  # Gets the filename without the path
        identifier = base_name.replace('measure', '').replace('.csv', '')  # Isolate the identifier
        setpoint_file = os.path.join(data_directory, 'setpoint' + identifier + '.csv')

        # Check if the corresponding 'setpoint' file exists
        if os.path.exists(setpoint_file):
            # Process and merge the 'measure' and 'setpoint' data
            print(f"Processing {measure_file} and {setpoint_file}")
            measure_data = process_csv(measure_file)
            setpoint_data = process_csv(setpoint_file)
            merged_data = pd.merge(measure_data, setpoint_data, on='Time', how='inner', suffixes=('_measure', '_setpoint'))
            columns = [col for col in merged_data.columns if col != 'Time'] + ['Time']
            merged_data = merged_data[columns]
            merged_data.name = identifier  # Assign the common identifier to the merged DataFrame
            
            # Store the merged DataFrame in the dictionary with its identifier
            paired_datasets[identifier] = merged_data
        else:
            print(f"No matching setpoint file for {measure_file}")

    return paired_datasets

def plot_rmse_over_time(paired_datasets):
    for identifier, dataset in paired_datasets.items():
        # Prepare the data directory for saving plots
        os.makedirs('Plots', exist_ok=True)

        # Initialize the first figure for line graphs
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(14, 6))
        fig.suptitle(f'RMSE over Time for {identifier}', fontsize=16)

        position_rmses = []
        orientation_rmses = []

        # Plot settings for line graphs
        position_colors = ['blue', 'green', 'red']
        orientation_colors = ['crimson', 'mediumseagreen', 'slateblue']

        # For each axis in position (X, Y, Z)
        for i, axis in enumerate(['X', 'Y', 'Z']):
            measure_col = f'Position_{axis}_measure'
            setpoint_col = f'Position_{axis}_setpoint'
            rmse = np.sqrt((dataset[measure_col] - dataset[setpoint_col]) ** 2)
            position_rmses.append(rmse)
            axes[0].plot(dataset['Time'], rmse, label=f'Position {axis}', color=position_colors[i])
        
        axes[0].set_title('Position RMSE')
        axes[0].set_xlabel('Time')
        axes[0].set_ylabel('RMSE')
        axes[0].legend()

        # For each axis in orientation (Z, Y, X)
        for i, axis in enumerate(['Z', 'Y', 'X']):
            measure_col = f'Orientation_{axis}_measure'
            setpoint_col = f'Orientation_{axis}_setpoint'
            rmse = np.sqrt((dataset[measure_col] - dataset[setpoint_col]) ** 2)
            orientation_rmses.append(rmse)
            axes[1].plot(dataset['Time'], rmse, label=f'Orientation {axis}', color=orientation_colors[i])

        axes[1].set_title('Orientation RMSE')
        axes[1].set_xlabel('Time')
        axes[1].set_ylabel('RMSE')
        axes[1].legend()

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        plt.savefig(f'Plots/{identifier}_RMSE.png')
        plt.close(fig)  # Close the figure to free up memory

        # Initialize the second figure for mean RMSE bar graphs
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(12, 6))
        fig.suptitle(f'Mean RMSE for {identifier}', fontsize=16)

        # Plot mean RMSE for Position
        mean_position_rmses = [np.mean(rmse) for rmse in position_rmses]
        axes[0].bar(['X', 'Y', 'Z'], mean_position_rmses, color=position_colors)
        axes[0].set_title('Mean Position RMSE')
        axes[0].set_ylabel('RMSE')

        # Plot mean RMSE for Orientation
        mean_orientation_rmses = [np.mean(rmse) for rmse in orientation_rmses]
        axes[1].bar(['Z', 'Y', 'X'], mean_orientation_rmses, color=orientation_colors)
        axes[1].set_title('Mean Orientation RMSE')
        axes[1].set_ylabel('RMSE')

        plt.tight_layout()
        plt.savefig(f'Plots/{identifier}_RMSE_mean.png')
        plt.close(fig)  # Close the figure to free up memory

def plot_rmse_comparisons(paired_datasets):
    # Ensure the Plots directory exists
    os.makedirs('Plots', exist_ok=True)

    for identifier, dataset in paired_datasets.items():
        # Extract position and orientation data
        positions = [dataset[f'Position_{axis}_setpoint'] - dataset[f'Position_{axis}_measure'] for axis in ['X', 'Y', 'Z']]
        orientations = [dataset[f'Orientation_{axis}_setpoint'] - dataset[f'Orientation_{axis}_measure'] for axis in ['Z', 'Y', 'X']]
        timestamps = dataset['Time']

        # Setup figure for position RMSEs
        pos_figure, pos_axes = plt.subplots(1, 3, figsize=(20, 5))
        pos_figure.suptitle(f"Position RMSE Comparisons for {identifier}", fontsize=16, fontweight='bold')

        # Position comparisons
        for ax, diff, axis_label in zip(pos_axes, positions, ['X', 'Y', 'Z']):
            rmse = np.sqrt(diff ** 2)
            max_rmse = np.max(rmse)
            ax.plot(timestamps, rmse, label=f'{axis_label} Axis', color='dodgerblue', linewidth=2)
            ax.set_title(f"{axis_label} Position RMSE")
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("RMSE (units)")
            ax.legend()
            ax.grid(True)
            ax.set_facecolor('whitesmoke')
            ax.set_ylim([-max_rmse, max_rmse])  # Symmetric y-limits around zero

        plt.tight_layout()
        plt.savefig(f'Plots/{identifier}_Position_RMSE.png')
        plt.close(pos_figure)

        # Setup figure for orientation RMSEs
        orient_figure, orient_axes = plt.subplots(1, 3, figsize=(20, 5))
        orient_figure.suptitle(f"Orientation RMSE Comparisons for {identifier}", fontsize=16, fontweight='bold')

        # Orientation comparisons
        for ax, diff, axis_label in zip(orient_axes, orientations, ['Yaw (Z)', 'Pitch (Y)', 'Roll (X)']):
            rmse = np.sqrt(diff ** 2)
            max_rmse = np.max(rmse)
            ax.plot(timestamps, rmse, label=f'{axis_label}', color='tomato', linewidth=2)
            ax.set_title(f"{axis_label} RMSE")
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("RMSE (radians)")
            ax.legend()
            ax.grid(True)
            ax.set_facecolor('whitesmoke')
            ax.set_ylim([-max_rmse, max_rmse])  # Symmetric y-limits around zero

        plt.tight_layout()
        plt.savefig(f'Plots/{identifier}_Orientation_RMSE.png')
        plt.close(orient_figure)


def plot_trajectories(paired_datasets):
    # Ensure the Plots directory exists
    os.makedirs('Plots', exist_ok=True)

    for identifier, dataset in paired_datasets.items():
        # Initialize the figure for 3D trajectory plots
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, projection='3d')

        # Set the background color for the plot
        ax.set_facecolor('whitesmoke')  # Light grey background for better contrast

        # Disable the grid background
        ax.xaxis.pane.fill = False  # Disable the background pane for x-axis
        ax.yaxis.pane.fill = False  # Disable the background pane for y-axis
        ax.zaxis.pane.fill = False  # Disable the background pane for z-axis

        ax.grid(True, linestyle='--', linewidth=1, color='grey', alpha=0.5)  # Grey dashed grid lines

        # Plot the setpoint trajectory
        ax.plot(dataset['Position_X_setpoint'], dataset['Position_Y_setpoint'], dataset['Position_Z_setpoint'],
                label='Setpoint Trajectory', color='tomato', linewidth=2, alpha=0.6)

        # Plot the measured trajectory
        ax.plot(dataset['Position_X_measure'], dataset['Position_Y_measure'], dataset['Position_Z_measure'],
                label='Measured Trajectory', color='springgreen', linewidth=2, alpha=0.6)

        # Set plot labels and title
        ax.set_title(f'Trajectory Comparison for {identifier}')
        ax.set_xlabel('X Position')
        ax.set_ylabel('Y Position')
        ax.set_zlabel('Z Position')
        ax.legend()

        plt.tight_layout()
        plt.savefig(f'Plots/{identifier}_Trajectory.png')
        plt.close(fig)



# Example usage:
data_directory = 'Data'
datasets = create_datasets(data_directory)
# plot_rmse_over_time(datasets)
# plot_trajectories(datasets)
# plot_rmse_comparisons(datasets)
print(datasets[''].head())



