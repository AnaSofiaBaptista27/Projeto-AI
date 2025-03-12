import random
import math

def read_dat_file():
    seed = str(input("Choose a seed: "))
    min_s = str(input("Choose a number of minor specializations: "))
    filename = "instances/s" + seed + "m" + min_s + ".dat"
    data = {}
    try:
        with open(filename, "r") as f:
            data["seed"] = int(f.readline().split(":")[1])
            data["m"] = int(f.readline().split(":")[1])
            data["weight_overtime"] = float(f.readline().split(":")[1])
            data["weight_undertime"] = float(f.readline().split(":")[1])
            data["weight_delay"] = float(f.readline().split(":")[1])
            data["days"] = int(f.readline().split(":")[1])
            data["specialism_number"] = int(f.readline().split(":")[1])
            data["specialisms"] = []
            for _ in range(data["specialism_number"]):
                line = f.readline().strip()
                if line:
                    specialism_id, workload_scaling_factor, available_ot_time_per_day = line.split()
                    data["specialisms"].append({
                        "specialism_id": specialism_id,
                        "workload_scaling_factor": float(workload_scaling_factor),
                        "available_ot_time_per_day": [int(x) for x in available_ot_time_per_day.split(";")]
                    })

            data["wards"] = int(f.readline().split(":")[1])
            data["ward_details"] = []
            for _ in range(data["wards"]):
                ward_id, bed_capacity, workload_capacity, major_specialisation, minor_specialisations, carryover_patients, carryover_workload = f.readline().split()
                data["ward_details"].append({
                    "ward_id": ward_id,
                    "bed_capacity": int(bed_capacity),
                    "workload_capacity": float(workload_capacity),
                    "major_specialisation": major_specialisation,
                    "minor_specialisations": minor_specialisations.split(";"),
                    "carryover_patients": [int(x) for x in carryover_patients.split(";")],
                    "carryover_workload": [float(x) for x in carryover_workload.split(";")]
                })

            data["patient_number"] = int(f.readline().split(":")[1])
            data["patients"] = []
            for _ in range(data["patient_number"]):
                patient_id, specialisation, earliest_admission, latest_admission, length_of_stay, surgery_duration, workload_per_day = f.readline().split()
                data["patients"].append({
                    "patient_id": patient_id,
                    "specialisation": specialisation,
                    "earliest_admission": int(earliest_admission),
                    "latest_admission": int(latest_admission),
                    "length_of_stay": int(length_of_stay),
                    "surgery_duration": int(surgery_duration),
                    "workload_per_day": [float(x) for x in workload_per_day.split(";")]
                })
        return data
    except FileNotFoundError:
        print(f"Error: File '{filename}' not found.")
        return None
    except Exception as e:
        print(f"An error occurred while processing '{filename}': {e}")
        return None

def initialize_schedule(data):
    schedule = {}
    for patient in data["patients"]:
        available_wards = get_available_wards(data, patient)
        if available_wards:
            ward_id = random.choice(available_wards)
            day = random.randint(patient["earliest_admission"],
                                 patient["latest_admission"])
            schedule[patient["patient_id"]] = (ward_id, day)
        else:
            schedule[patient["patient_id"]] = None
    return schedule

def get_available_wards(data, patient):
    available_wards = []
    for ward in data["ward_details"]:
        if ward["major_specialisation"] == patient["specialisation"] or \
           patient["specialisation"] in ward["minor_specialisations"]:
            available_wards.append(ward["ward_id"])
    return available_wards

def fitness_function(data, schedule):
    attended_patients = 0
    operational_cost = 0
    workload_imbalance = 0

    # 1. Calculate attended patients
    for assignment in schedule.values():
        if assignment is not None:
            attended_patients += 1

    # 2. Calculate Operational Cost (simplified)
    operational_cost = calculate_operational_cost(data, schedule)

    # 3. Calculate Workload Imbalance (simplified)
    workload_imbalance = calculate_workload_imbalance(data, schedule)

    # Combine objectives (example: weighted sum)
    weight_attended = 1.0
    weight_operational_cost = -0.5
    weight_workload_imbalance = -0.5

    fitness = (weight_attended * attended_patients +
               weight_operational_cost * operational_cost +
               weight_workload_imbalance * workload_imbalance)

    return fitness

def calculate_operational_cost(data, schedule):
    total_delay = 0
    for patient in data["patients"]:
        assignment = schedule.get(patient["patient_id"])
        if assignment:
            assigned_day = assignment[1]
            delay = assigned_day - patient["earliest_admission"]
            total_delay += max(0, delay)
    return total_delay

def calculate_workload_imbalance(data, schedule):
    daily_counts = [0] * data["days"]
    for assignment in schedule.values():
        if assignment:
            day = assignment[1]
            daily_counts[day - 1] += 1

    mean_count = sum(daily_counts) / data["days"]
    variance = sum([(count - mean_count) ** 2 for count in daily_counts]) / data["days"]
    return variance

def get_neighbor(data, schedule):
    neighbor = schedule.copy()
    patient_id = random.choice(list(neighbor.keys()))
    patient = next(p for p in data["patients"] if p["patient_id"] == patient_id)
    
    available_wards = get_available_wards(data, patient)
    if available_wards:
        new_ward = random.choice(available_wards)
        new_day = random.randint(patient["earliest_admission"],
                                 patient["latest_admission"])
        neighbor[patient_id] = (new_ward, new_day)
    return neighbor

def simulated_annealing(data, initial_temperature, cooling_rate,
                         iterations):
    current_schedule = initialize_schedule(data)
    best_schedule = current_schedule.copy()
    current_fitness = fitness_function(data, current_schedule)
    best_fitness = current_fitness

    temperature = initial_temperature

    for i in range(iterations):
        neighbor_schedule = get_neighbor(data, current_schedule)
        neighbor_fitness = fitness_function(data, neighbor_schedule)

        if neighbor_fitness > current_fitness:
            current_schedule = neighbor_schedule
            current_fitness = neighbor_fitness

            if current_fitness > best_fitness:
                best_schedule = current_schedule
                best_fitness = current_fitness
        else:
            probability = math.exp((neighbor_fitness - current_fitness) / temperature)
            if random.random() < probability:
                current_schedule = neighbor_schedule
                current_fitness = neighbor_fitness

        temperature *= cooling_rate
        print(f"Iteration {i + 1}: Best Fitness = {best_fitness}, Temperature = {temperature}")

        if temperature < 1:
            break

    print("\n---Simulated Annealing Results---")
    print("Best Fitness:", best_fitness)
    print("Best Schedule:", best_schedule)
    return best_schedule

if __name__ == "__main__":
    # Load data using the parser
    data = read_dat_file()

    if data:
        # Simulated Annealing parameters
        initial_temperature = 1000
        cooling_rate = 0.95
        iterations = 10000

        # Run Simulated Annealing
        best_schedule_sa = simulated_annealing(data, initial_temperature,
                                               cooling_rate, iterations)