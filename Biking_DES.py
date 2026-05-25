from functools import partial
from pprint import pprint
from dataclasses import dataclass, field
from typing import Callable
import pandas as pd
import numpy as np
from heapq import heappush
import scipy.stats as stats
import matplotlib.pyplot as plt


# Event Class from sample code
@dataclass(order=True)
class Event:
    t: float
    f: Callable = field(compare=False)

# FEV Class from sample code
class FutureEventList:
    def __init__(self):
        self.events = []

    def __iter__(self):
        return self

    def __next__(self) -> Event:
        from heapq import heappop
        if self.events:
            return heappop(self.events)
        raise StopIteration

    def __repr__(self) -> str:
        from pprint import pformat
        return pformat(self.events)

# Class for Biking DES
class BikeSimulator:
    def __init__(self, stations_csv, start_probs_csv, trip_stats_csv, 
                 bikes_per_station=10, arrival_rate=1.85*60, 
                 mu=2.26, sigma=0.81, runtime=60):
        # Initialize given variables
        self.T = runtime
        self.now = 0.0
        self.arrival_rate = arrival_rate
        self.mu = mu
        self.sigma = sigma
        self.fev = FutureEventList()
        
        # Transform CSVs into lists and dictionaries
        stations_df = pd.read_csv(stations_csv, dtype={'station_id': str})
        self.stations = stations_df['station_id'].tolist()
        self.station_names = stations_df.set_index('station_id')['station_name'].to_dict()


        start_probs_df = pd.read_csv(start_probs_csv, dtype={'start_station_id': str})
        self.p = start_probs_df.set_index('start_station_id')['probability'].to_dict()

        trip_stats_df = pd.read_csv(trip_stats_csv, dtype={'start': str, 'end': str})
        trip_stats_df['probability'] = trip_stats_df.groupby('start')['count'].transform(lambda x: x / x.sum()) # Probabilities for chosing an end station are calculated by dividing the count of trip occurances by the total number of trips from a start station
        self.q = trip_stats_df.groupby('start').agg({'end': list, 'probability': list}).to_dict('index')
        
        # Initialize state of each station as a dictionary with bikes and 0 people in the queue: {station_id: [bikes, queue]}
        self.state = {s: [bikes_per_station, 0] for s in self.stations}

    
        # Initialize empty statistic dictionaries for analytics
        self.wait_entries = {s: [] for s in self.stations} # Timestamps of entry
        self.wait_durations = {s: [] for s in self.stations} # List of durations
        self.max_queue_recorded = {s: 0 for s in self.stations}

    # Schedule function from sample code
    def schedule(self, e: Event):
        heappush(self.fev.events, e)

    # Set time function from sample code
    def set_time(self, t_new=0):
        self.now = t_new
        return self.now

    # Arrived event that picks which station a rider arrives at, places them in the queue, and begins their biking event if a bike is available
    def arrived(self):
        stations_list = list(self.p.keys())
        weights = list(self.p.values())
        start_station = np.random.choice(stations_list, p=weights)

        if self.state[start_station][0] > 0:
            self.state[start_station][0] -= 1
            # Using partial ensures biking is called correctly within the class context
            self.schedule(Event(self.now, partial(self.biking, start_station=start_station)))
        else:
            self.state[start_station][1] += 1
            self.wait_entries[start_station].append(self.now)
            # Track max queue
            self.max_queue_recorded[start_station] = max(self.max_queue_recorded[start_station], self.state[start_station][1])

    # Biking event that decides the travel time and end stations
    def biking(self, start_station):
        lookup = self.q.get(start_station)
        if lookup:
            end_station = np.random.choice(lookup['end'], p=lookup['probability'])
            travel_time = np.random.lognormal(self.mu, self.sigma)
            self.schedule(Event(self.now + travel_time, partial(self.dropped_off, end_station=end_station)))

    # Last event when bikers drop off a bike which will trigger the biking event if someone at that end station is waiting
    def dropped_off(self, end_station):
        self.state[end_station][0] += 1
        if self.state[end_station][1] > 0:
            self.state[end_station][1] -= 1
            entry_time = self.wait_entries[end_station].pop(0)
            self.wait_durations[end_station].append(self.now - entry_time)
            self.state[end_station][0] -= 1
            self.schedule(Event(self.now, partial(self.biking, start_station=end_station)))

    # Modified simulate function from the sample code
    def simulate(self, verbose=True):
        # Pre-schedule the arrivals
        self.set_time(0)
        while self.now < self.T:
            arrival_time = np.random.exponential(1/self.arrival_rate) + self.now
            if arrival_time < self.T:
                self.schedule(Event(arrival_time, self.arrived))
            self.set_time(arrival_time)

        # Run through the schedule of events
        self.set_time(0)
        # Note: We must pop from self.fev.events directly if iterating manually
        while self.fev.events:
            e = self.fev.__next__() # Using your custom iterator
            if e.t > self.T:
                break
            self.set_time(e.t)
            
            # Since we used partial/self.arrived, e.f() handles everything internally
            e.f() 
            
            if verbose: 
                # Print just the state or specific station changes
                func_name = e.f.func.__name__ if isinstance(e.f, partial) else e.f.__name__
                print(f"[t={e.t:.2f}] event: {func_name}")
        
        return self.get_run_summary()

    # Analytics functions that calculates and returns average waiting times, average queue length, and which stations bikers had to wait
    def get_run_summary(self):
        waiting_stations = []
        for s in self.stations:
            if self.max_queue_recorded[s] > 0:
                avg_w = np.mean(self.wait_durations[s]) if self.wait_durations[s] else 0
                waiting_stations.append({
                    'id': s,
                    'station_name': self.station_names.get(s,),
                    'xi_s': self.max_queue_recorded[s],
                    'wi_s': avg_w
                })
        
        if not waiting_stations:
            return {'avg_xi': 0, 'avg_wi': 0, 'stations': []}
        
        avg_xi = np.mean([s['xi_s'] for s in waiting_stations])
        avg_wi = np.mean([s['wi_s'] for s in waiting_stations])
        return {'avg_xi': avg_xi, 'avg_wi': avg_wi, 'stations': waiting_stations}



# Code to run the multiple iterations of the DES
all_runs = []
station_history = {}

print("--- Simulation Results ---")
for i in range(10):
    sim = BikeSimulator("stations.csv", "start_station_probs.csv", "trip_stats.csv")
    summary = sim.simulate(verbose=False)
    all_runs.append(summary)
    
    # Print each run's analytics
    print(f"Run {i+1} Complete:")
    print(f"  Average Max Queue Length: {summary['avg_xi']:.2f}")
    print(f"  Average Waiting Time: {summary['avg_wi']:.2f} mins")
    
    # Update historical statistics
    for s_data in summary['stations']:
        s_id = s_data['id']
        if s_id not in station_history:
            station_history[s_id] = {'station_name': s_data['station_name'], 'runs': 0, 'max_qs': [], 'waits': []}
        station_history[s_id]['station_name'] = s_data['station_name']
        station_history[s_id]['runs'] += 1
        station_history[s_id]['max_qs'].append(s_data['xi_s'])
        station_history[s_id]['waits'].append(s_data['wi_s'])


# Compute and print the confidence intervals
xi_values = [r['avg_xi'] for r in all_runs]
wi_values = [r['avg_wi'] for r in all_runs]

def get_ci(data, confidence=0.90):
    n = len(data)
    m, se = np.mean(data), stats.sem(data)
    # Using n-1 degrees of freedom for the t-distribution
    h = se * stats.t.ppf((1 + confidence) / 2., n-1)
    return m, m-h, m+h

mean_xi, xi_low, xi_high = get_ci(xi_values)
mean_wi, wi_low, wi_high = get_ci(wi_values)

print("\n--- Confidence Intervals ---")
print(f"90% CI for Average Max Waiting Riders: ({xi_low:.2f}, {xi_high:.2f})")
print(f"90% CI for Average Waiting Time: ({wi_low:.2f}, {wi_high:.2f} mins)")

# Plot the results in a box plot
fig, axes = plt.subplots(1, 2, figsize=(10, 5))

# Plot the average max queue length (xi_values)
axes[0].boxplot(xi_values, patch_artist=True,boxprops=dict(facecolor='#ADD8E6', color='#00008B'), medianprops=dict(color='red', linewidth=2))
axes[0].set_title('Avg Max Queue Length ($\overline{x}_i$)')
axes[0].set_ylabel('Number of Riders')
axes[0].set_xticks([1])
axes[0].set_xticklabels(['10 Simulation Runs'])
axes[0].grid(axis='y', linestyle='--', alpha=0.7)

# Plot the average waiting time (wi_values)
axes[1].boxplot(wi_values, patch_artist=True, boxprops=dict(facecolor='#90EE90', color='#006400'), medianprops=dict(color='red', linewidth=2))
axes[1].set_title('Avg Waiting Time ($\overline{w}_i$)')
axes[1].set_ylabel('Minutes')
axes[1].set_xticks([1])
axes[1].set_xticklabels(['10 Simulation Runs'])
axes[1].grid(axis='y', linestyle='--', alpha=0.7)

plt.suptitle('Distribution of Bike-Share Simulation Metrics (10 Runs)', fontsize=14, fontweight='bold')

# Save the plot to a file so you can put it in your report
plt.savefig('boxplots.png', dpi=300)

# Save stations that users had to wait at and their stats to a CSV
hist_waiting_stations = []

for s_id, data in station_history.items():
    if data['runs'] > 1:
        hist_waiting_stations.append({
            'station_id': s_id,
            'station_name': data['station_name'],
            'num_runs_with_queue': data['runs'],
            'avg_max_queue': round(np.mean(data['max_qs']), 2),
            'avg_wait_time': round(np.mean(data['waits']), 2)
        })

if hist_waiting_stations:
    df_bottlenecks = pd.DataFrame(hist_waiting_stations)
    
    df_bottlenecks.to_csv("historical_waiting_stations.csv", index=False)
    print(f"\n--- CSV Export Complete ---")
    print(f"Saved {len(hist_waiting_stations)} persistent waiting stations to 'historical_waiting_stations.csv'")