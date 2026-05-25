# Bike-Share Discrete Event Simulation (DES)

## Overview
I worked individually on this project which implements a stochastic Discrete Event Simulation (DES) to model a city wide bike-sharing network. The full analysis of the results cant be found in Report.pdf.

## Running the Code
To run the code, clone the repo onto into your directory and unpack the trip_stats.csv.zip file. Open tbe folder in the terminal and then run 'python Biking_DES.py' and the results will be printed in the terminal. Other results, like the box plots and excel file of waiting stations statisitcs, will be saved into your directory.

## Project Architecture
The codebase is organized into three main structural components:
1. **Core Simulation Infrastructure:** Data structures from the in class sample code to handle the progression of time and the priority queue of events.
2. **The Simulation Engine (`BikeSimulator`):** A class defining the state of the bike network and the logic for all state changing events.
3. **Analytics:** The last portion of the code that runs multiple simulation iterations, calculates confidence intervals, generates box plots, and exports data on the stations that bikers had to wait at.

## Class Definitions & Core Functions

### 1. `Event`
A data class from the sample code that represents a single occurrence in the simulation.
* **`t` (float):** The specific simulation time the event is scheduled to occur.
* **`f` (Callable):** The function or method to be executed at time `t`. 

### 2. `FutureEventList`
A custom iterator from the sample code that acts as the priority queue for the simulation engine. It uses `heapq` to ensure that events are always processed in chronological order. 
* **`__next__`:** Pops and returns the event with the smallest `t` value.

### 3. `BikeSimulator`
The primary engine handling the initialization, state tracking, and event logic for the bike-sharing network.

#### **Initialization & Setup**
* **`__init__`:** * Initializes all necessary variables and parameters.
    * Reads and processes the three required CSV files (`stations.csv`, `start_station_probs.csv`, `trip_stats.csv`) into dictionaries.
    * Initializes each station with a starting inventory of bikes and a starting queue of 0.
    * Prepares empty dictionaries to track analytics.

#### **Time & Event Management**
* **`schedule`:** Pushes a new `Event` into the `FutureEventList`.
* **`set_time`:** Updates the global simulation clock (`self.now`).

#### **Core Event Logic**
* **`arrived`:** Determines which station a new rider arrives at based on historical probabilities. If a bike is available, it immediately schedules a `biking` event. If the station is empty, the rider is added to the queue, and their arrival timestamp is logged.
* **`biking`:** Handles the transit phase. It determines the rider's destination based on origin-destination transition probabilities, calculates a log-normal travel time, and schedules a `dropped_off` event in the future.
* **`dropped_off`:** Increments the bike inventory at the destination station. Crucially, it checks if any riders are currently waiting in the queue at that station. If so, it calculates the rider's total wait time and schedules a new `biking` event for them.

#### **Execution & Reporting**
* **`simulate`:** The main execution loop for the DES. It first calculates the arrival times of all bikers for the entire runtime. It then continuously pops events from the `FutureEventList`, updating the clock and executing the corresponding event logic until the maximum runtime is reached.
* **`get_run_summary`:** Aggregates the raw data at the end of a run. It calculates the average maximum queue length ($\bar{x}_i$) and the average waiting time ($\bar{w}_i$) for stations that experienced shortages, returning a clean dictionary for the analytics pipeline.

## Running Multiple Simulations
1.  **Batch Processing:** 10 iterations of the bike-sharing simulation is run, collecting the summary data from each run while printing per-run statistics.
2.  **Confidence Intervals:** Utilizes `scipy.stats` to compute 90% confidence intervals for both the overall average maximum queue length and the overall average waiting time.
3.  **Data Visualization:** Uses `matplotlib` to generate side-by-side box plots (`boxplots.png`) displaying the variance and distribution of the queue lengths and wait times across all iterations.
4.  **Bottleneck Export:** Identifies stations that experienced bike shortages in more than one run and exports their aggregate statistics to `historical_waiting_stations.csv`.
