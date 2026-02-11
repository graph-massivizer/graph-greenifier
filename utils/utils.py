import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import json

from utils.policies import getPolicies

def generate_execution_plans(name, path_to_workload, path_to_topology, carbon_trace, number_of_simulations=4):
    experiment_text = {
        "name": name,
        "topologies": [
            {
                "pathToFile": path_to_topology
            }
        ],
        "workloads": [
            {
                "pathToFile": path_to_workload,
                "type": "GreenifierWorkload"
            }
        ],
        "allocationPolicies": getPolicies(number_of_simulations),
        "exportModels": [
            {
                "exportInterval": 600,
                "printFrequency": 60,
                "filesToExport": [
                    "host",
                    "powerSource",
                    "service",
                    "task"
                ]
            }
        ]
    }
    
    with open(f'experiments/{name}.json', 'w') as f:
        json.dump(experiment_text, f, indent=4)
        
def getTotalRuntime(df_service):
    return pd.to_timedelta(df_service.timestamp.max() - df_service.timestamp.min(), unit="ms")

def getMeanUtilization(df_host):
    return df_host.cpu_utilization.mean() * 100

def getTotalEnergyUsage(df_powerSource, unit="joule"):
    if unit == "joule":
        return df_powerSource.energy_usage.sum()
    if unit == "kWh":
        return df_powerSource.energy_usage.sum() / 3_600_000
    
    raise ValueError(f"incorrect unit: {unit}. Allowed units are joule and kWh")

def getTotalCarbonEmission(df_powerSource, unit="g"):
    if unit == "g":
        return df_powerSource["carbon_emission"].sum()
    if unit == "kg":
        return df_powerSource["carbon_emission"].sum() / 1000
    if unit == "ton":
        return df_powerSource["carbon_emission"].sum() / 1_000_000
    
    raise ValueError(f"incorrect unit: {unit}. Allowed units are g, kg and ton")


def getTotalCarbonEmissions(df_host, unit="kg"):
    if unit == "kg":
        return df_host.energy_usage.sum() * 1000
    if unit == "g":
        return df_host["carbon_emission"].sum()
    
    raise ValueError(f"incorrect unit: {unit}. Allowed units are joule and kWh")


def plotService(df_service, column, label=""):
    plt.plot(df_service["timestamp"]/1000/60/60, df_service[column], label=label)
    plt.xlabel("Timestamp (h)")
    plt.ylabel(f"{column}")
    plt.legend()

def plotHosts(df_host, column, aggregation_method, label, window_size=1000):
    if aggregation_method not in ["mean", "sum"]:
        raise ValueError(f"incorrect aggregation method provided: {aggregation_method}, please pick on of [mean, sum]")

    df_agg = df_host.groupby("timestamp")[[column]].agg(aggregation_method)

    plt.plot(df_agg.index/1000/60/60, df_agg.rolling(window_size, min_periods=1).mean(), label=label)
    plt.xlabel("timestamp (h)")
    plt.ylabel(column)

    plt.legend()

def plotWaitTimesHist(df_task, label):
    waitTimes = []

    for task_name, series in df_task.groupby("task_name"):
        waitTimes.append(series.host_id.isnull().sum()*300_000/1000/60/60)

    plt.hist(waitTimes, alpha=0.8, label=label)
    plt.legend()
    plt.xlabel("wait time (h)")
    plt.ylabel("frequency")


def get_task(workload_json, task_id):
    for task in workload_json["tasks"]:
        if task["id"] == task_id or task["id"] == str(task_id) or task["id"] == int(task_id):
            return task

def get_task_info(df_powerSource,df_task, workload_json, task_name):
    # Get their starting time
    df_task_task = df_task[df_task.task_name == task_name]

    # filter to when the task has a host
    df_task_task_with_host = df_task_task[df_task_task.host_name.notnull()]

    df_task_task_with_host

    # # Get the row with the first timestamp
    last_row = df_task_task_with_host[df_task_task_with_host.timestamp == df_task_task_with_host.timestamp.max()]

    host_name = last_row["host_name"].item()
    
    schedule_time = int(last_row["schedule_time"].item())
    finish_time = int(last_row["finish_time"].item())

    run_time = finish_time - schedule_time
    
    workload_task = get_task(workload_json, task_name)
    
    CI = df_powerSource.carbon_intensity.mean()
    
    dependencies = workload_task["dependencies"]
    energy_usage = workload_task["energyConsumption"][host_name] * 10_000 / 3_600_000

    carbon_emission = float(energy_usage * CI / 1000)
    
    return {"id": task_name, "name": workload_task["name"], "host": host_name, "dependencies": dependencies, "scheduleTime": schedule_time, 
            "makeSpan": run_time, "energyUsage": energy_usage, "operationalCarbonEmissions": carbon_emission}


def get_output(df_host, df_powerSource, df_service, df_task, id=""):

    output = {}
    
    output["id"] = id
    
    output["makespan"] = int(df_service["timestamp"].max() / 1000)

    output["energyUsage"] = float(df_powerSource["energy_usage"].sum() / 3_600_000)

    output["operationalCarbonEmissions"] = float(df_powerSource["carbon_emission"].sum())

    output["embodiedCarbonEmissions"] = float(df_host["embodied_carbon"].sum())

    output["amortizedSustainabilityCost"] = float(output["operationalCarbonEmissions"] + output["embodiedCarbonEmissions"])
    
    output["sustainabilityCostRate"] = float(output["amortizedSustainabilityCost"] / output["makespan"])
    
    output["average CPU utilization"] = float(df_host["cpu_utilization"].mean())
    
    # Get task names
    task_names = list(df_task.task_name.unique())
    task_info = []
    
    with open("workloadTraces/optimizer_output/workload.json", "r") as f:
        workload_json = json.load(f)

    for task_name in task_names:
        task_info.append(get_task_info(df_powerSource, df_task, workload_json, task_name))
    
    task_info.sort(key=lambda x: x["scheduleTime"])
    output["bgos"] = task_info

    return output

def convert_to_json(df_hosts, df_powerSources, df_services, df_tasks, save=False, exportName=""):
    execution_plans = []
    for i in range(len(df_hosts)):
        output = get_output(df_hosts[i], df_powerSources[i], df_services[i], df_tasks[i], id=i)
        execution_plans.append(output)
    
    output = {"execution_plans": execution_plans}
    
    if save: 
        with open(f"output/{exportName}", "w") as wf:
            json.dump(output, wf, indent = 4) 
            
            
def plotNumberOfActiveTasks(df_services, num_experiments):
    for i in range(num_experiments):
        plt.plot(df_services[i]["timestamp"]/1000/3600, df_services[i]["tasks_active"], label=f"Execution Plan {i}")

    plt.ylim(0, None)

    plt.xlabel("Time [Hours]")
    plt.ylabel("Active Tasks")
    plt.title("Active Tasks over Time for Different Execution Plans")

    plt.legend()

    plt.show()
    
def plotPowerDraw(df_powerSources, num_experiments):
    for i in range(num_experiments):
        # Calculate windowed average of power_draw
        window_size = 5  # Adjust window size as needed
        df_powerSources[i]['power_draw_avg'] = df_powerSources[i]['power_draw'].rolling(window=window_size, min_periods=1).mean()
        
        plt.plot(df_powerSources[i]["timestamp"]/1000/60, df_powerSources[i]["power_draw_avg"], label=f"Execution Plan {i}")

    plt.ylim(0, None)

    plt.xlabel("Time [Minutes]")
    plt.ylabel("Power Draw [W]")
    plt.title("Power Draw over Time for Different Execution Plans")

    plt.legend()
    plt.show()