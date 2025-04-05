"""
Module with implementations of optimization algorithms for the hospital scheduler.
"""

import random
import math
import copy
from data_utils import get_available_wards
from evaluation import fitness_function

def initialize_valid_schedule(data):
    """
    Creates an initial valid schedule where each patient is assigned to a compatible ward
    within their admission time window.
    
    Returns:
        A dictionary mapping patient_id to (ward_id, admission_day)
    """
    schedule = {}
    ward_occupancy = {ward["ward_id"]: [0] * data["days"] for ward in data["ward_details"]}
    ward_bed_capacity = {ward["ward_id"]: ward["bed_capacity"] for ward in data["ward_details"]}
    
    patients = sorted(data["patients"], key=lambda p: p["earliest_admission"])
    
    for patient in patients:
        valid_allocations = []
        compatible_wards = get_available_wards(data, patient)
        for ward in compatible_wards:
            for day in range(patient["earliest_admission"], patient["latest_admission"] + 1):
                if all(ward_occupancy[ward][d] < ward_bed_capacity[ward] for d in range(day, min(day + patient["length_of_stay"], data["days"]))):
                    valid_allocations.append((ward, day))
        
        if valid_allocations:
            chosen_ward, chosen_day = random.choice(valid_allocations)
            schedule[patient["patient_id"]] = (chosen_ward, chosen_day)
            for d in range(chosen_day, min(chosen_day + patient["length_of_stay"], data["days"])):
                ward_occupancy[chosen_ward][d] += 1
        else:
            schedule[patient["patient_id"]] = None
    
    return schedule

def validate_schedule(schedule, data):
    """
    Validates a schedule against all constraints in the data:
    1. Patients are scheduled within earliest and latest admission dates
    2. Patients are assigned to wards matching their specialization
    3. Ward capacity constraints are respected
    4. Workload constraints are met

    Args:
        schedule (dict): {patient_id: (ward_id, admission_day)}
        data (dict): The problem data dictionary

    Returns:
        tuple: (is_valid, detailed_report)
    """
    days = data["days"]
    validation_report = {
        "date_constraints_met": True,
        "specialization_constraints_met": True,
        "bed_capacity_violated": [],
        "workload_capacity_violated": [],
        "detailed_issues": []
    }
    
    ward_bed_usage = {}
    ward_workload = {}
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(days)]
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(days)]
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        
        if patient_id not in schedule or schedule[patient_id] is None:
            validation_report["detailed_issues"].append(
                f"Patient {patient_id} not scheduled")
            continue
            
        ward_id, admission_day = schedule[patient_id]
        
        if admission_day < patient["earliest_admission"] or admission_day > patient["latest_admission"]:
            validation_report["date_constraints_met"] = False
            validation_report["detailed_issues"].append(
                f"Patient {patient_id}: Scheduled on day {admission_day}, but allowed range is " +
                f"{patient['earliest_admission']}-{patient['latest_admission']}")
        
        specialization_ok = False
        assigned_ward = None
        for ward in data["ward_details"]:
            if ward["ward_id"] == ward_id:
                assigned_ward = ward
                if ward["major_specialisation"] == patient["specialisation"]:
                    specialization_ok = True
                elif patient["specialisation"] in ward["minor_specialisations"] and ward["minor_specialisations"][0] != "NONE":
                    specialization_ok = True
                break
        
        if not specialization_ok:
            validation_report["specialization_constraints_met"] = False
            validation_report["detailed_issues"].append(
                f"Patient {patient_id}: Specialization {patient['specialisation']} doesn't match ward {ward_id}")
        
        for day_offset in range(patient["length_of_stay"]):
            current_day = admission_day + day_offset
            if current_day < days:
                ward_bed_usage[ward_id][current_day] += 1
                
                workload_factor = 1.0
                if assigned_ward["major_specialisation"] != patient["specialisation"]:
                    for specialism in data["specialisms"]:
                        if specialism["specialism_id"] == patient["specialisation"]:
                            workload_factor = specialism["workload_scaling_factor"]
                            break
                
                ward_workload[ward_id][current_day] += patient["workload_per_day"][day_offset] * workload_factor
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        bed_capacity = ward["bed_capacity"]
        
        for day in range(days):
            if ward_bed_usage[ward_id][day] > bed_capacity:
                validation_report["bed_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_bed_usage[ward_id][day]} beds used, capacity is {bed_capacity}")
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        workload_capacity = ward["workload_capacity"]
        
        for day in range(days):
            if ward_workload[ward_id][day] > workload_capacity:
                validation_report["workload_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_workload[ward_id][day]:.2f} workload, capacity is {workload_capacity}")
    
    is_valid = (
        validation_report["date_constraints_met"] and
        validation_report["specialization_constraints_met"] and
        len(validation_report["bed_capacity_violated"]) == 0 and
        len(validation_report["workload_capacity_violated"]) == 0
    )
    
    validation_report["daily_bed_usage"] = ward_bed_usage
    validation_report["daily_workload"] = ward_workload

    return is_valid, validation_report

def initialize_population(data, population_size):
    """
    Creates an initial population of random solutions.
    Each solution is a schedule: {patient_id: (wardid, day)}
    """
    population = []
    for _ in range(population_size):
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
        population.append(schedule)
    return population

def get_neighbor(data, schedule):
    """
    Generates a neighboring solution using various modification strategies.
    
    Args:
        data: Problem data
        schedule: Current schedule
        
    Returns:
        A new neighboring schedule
    """
    neighbor = schedule.copy()
    patient_id = random.choice(list(neighbor.keys()))
    patient = next(p for p in data["patients"] if p["patient_id"] == patient_id)
    available_wards = get_available_wards(data, patient)
    if available_wards:
        new_ward = random.choice(available_wards)
        new_day = random.randint(patient["earliest_admission"], patient["latest_admission"])
        neighbor[patient_id] = (new_ward, new_day)
    return neighbor

def generate_neighbors(data, schedule, num_neighbors=10):
    """
    Generates multiple neighboring solutions using various modification strategies.
    
    Args:
        data: Problem data
        schedule: Current schedule
        num_neighbors: Number of neighbors to generate
        
    Returns:
        List of neighboring schedules
    """
    neighbors = []
    
    for _ in range(num_neighbors):
        move_type = random.choice(["reassign_ward", "reassign_day", "swap_patients"])
        
        if move_type == "reassign_ward":
            neighbor = copy.deepcopy(schedule)
            
            patient_ids = list(neighbor.keys())
            if not patient_ids:
                continue
                
            patient_id = random.choice(patient_ids)
            patient_data = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
            
            if patient_data and neighbor[patient_id]:
                current_ward, admission_day = neighbor[patient_id]
                available_wards = get_available_wards(data, patient_data)
                
                if current_ward in available_wards and len(available_wards) > 1:
                    available_wards.remove(current_ward)
                
                if available_wards:
                    new_ward = random.choice(available_wards)
                    
                    neighbor[patient_id] = (new_ward, admission_day)
                    neighbors.append(neighbor)
        
        elif move_type == "reassign_day":
            neighbor = copy.deepcopy(schedule)
            
            patient_ids = list(neighbor.keys())
            if not patient_ids:
                continue
                
            patient_id = random.choice(patient_ids)
            patient_data = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
            
            if patient_data and neighbor[patient_id]:
                current_ward, current_day = neighbor[patient_id]
                earliest = patient_data["earliest_admission"]
                latest = patient_data["latest_admission"]
                
                possible_days = [d for d in range(earliest, latest + 1) if d != current_day]
                
                if possible_days:
                    new_day = random.choice(possible_days)
                    
                    neighbor[patient_id] = (current_ward, new_day)
                    neighbors.append(neighbor)
        
        elif move_type == "swap_patients":
            neighbor = copy.deepcopy(schedule)
            
            patient_ids = list(neighbor.keys())
            if len(patient_ids) < 2:
                continue
                
            p1_id = random.choice(patient_ids)
            p2_id = random.choice([p for p in patient_ids if p != p1_id])
            
            if neighbor[p1_id] and neighbor[p2_id]:
                neighbor[p1_id], neighbor[p2_id] = neighbor[p2_id], neighbor[p1_id]
                neighbors.append(neighbor)
    
    valid_neighbors = []
    for neighbor in neighbors:
        is_valid, _ = validate_schedule(neighbor, data)
        if is_valid:
            valid_neighbors.append(neighbor)
    
    return valid_neighbors if valid_neighbors else neighbors

def reassign_ward_move(data, schedule):
    """
    Reassigns a patient to a different ward.
    """
    new_schedule = copy.deepcopy(schedule)
    
    patient_keys = list(schedule.keys())
    if not patient_keys:
        return new_schedule
        
    patient_id = random.choice(patient_keys)
    
    patient = None
    for p in data["patients"]:
        if p["patient_id"] == patient_id:
            patient = p
            break
    
    if not patient:
        return new_schedule
        
    current_assignment = schedule[patient_id]
    current_ward, current_day = current_assignment
    
    available_wards = get_available_wards(data, patient)
    if len(available_wards) > 1:
        if current_ward in available_wards:
            available_wards.remove(current_ward)
        
        if available_wards:
            new_ward = random.choice(available_wards)
            new_schedule[patient_id] = (new_ward, current_day)
    
    return new_schedule

def reassign_day_move(data, schedule):
    """
    Reassigns a patient to a different admission day.
    """
    new_schedule = copy.deepcopy(schedule)
    
    patient_keys = list(schedule.keys())
    if not patient_keys:
        return new_schedule
        
    patient_id = random.choice(patient_keys)
    
    patient = None
    for p in data["patients"]:
        if p["patient_id"] == patient_id:
            patient = p
            break
    
    if not patient:
        return new_schedule
        
    current_assignment = schedule[patient_id]
    current_ward, current_day = current_assignment
    
    earliest = patient["earliest_admission"]
    latest = patient["latest_admission"]
    possible_days = list(range(earliest, latest + 1))
    
    if len(possible_days) > 1:
        if current_day in possible_days:
            possible_days.remove(current_day)
        
        if possible_days:
            new_day = random.choice(possible_days)
            new_schedule[patient_id] = (current_ward, new_day)
    
    return new_schedule

def swap_patients_move(data, schedule):
    """
    Swaps the assignments of two patients.
    """
    new_schedule = copy.deepcopy(schedule)
    
    patient_keys = list(schedule.keys())
    if len(patient_keys) < 2:
        return new_schedule
        
    patient_id1 = random.choice(patient_keys)
    remaining_keys = [k for k in patient_keys if k != patient_id1]
    patient_id2 = random.choice(remaining_keys)
    
    patient1 = None
    patient2 = None
    for p in data["patients"]:
        if p["patient_id"] == patient_id1:
            patient1 = p
        elif p["patient_id"] == patient_id2:
            patient2 = p
        
        if patient1 and patient2:
            break
    
    if not (patient1 and patient2):
        return new_schedule
        
    ward1, day1 = schedule[patient_id1]
    ward2, day2 = schedule[patient_id2]
    
    if (day2 >= patient1["earliest_admission"] and day2 <= patient1["latest_admission"] and
        day1 >= patient2["earliest_admission"] and day1 <= patient2["latest_admission"]):
        
        available_wards1 = get_available_wards(data, patient1)
        available_wards2 = get_available_wards(data, patient2)
        
        if ward2 in available_wards1 and ward1 in available_wards2:
            new_schedule[patient_id1] = (ward2, day2)
            new_schedule[patient_id2] = (ward1, day1)
    
    return new_schedule

def perturb_schedule(data, schedule):
    """
    Applies a larger perturbation to the schedule to escape local optima
    by modifying multiple patients' assignments.
    
    Args:
        data: Problem data
        schedule: Current schedule
        
    Returns:
        Perturbed schedule
    """
    perturbed = copy.deepcopy(schedule)
    
    num_patients = len(schedule)
    num_to_perturb = max(1, int(num_patients * random.uniform(0.1, 0.2)))
    
    patients_to_perturb = random.sample(list(perturbed.keys()), min(num_to_perturb, num_patients))
    
    for patient_id in patients_to_perturb:
        patient = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
        
        if patient:
            available_wards = get_available_wards(data, patient)
            
            if available_wards:
                ward_id = random.choice(available_wards)
                
                day = random.randint(patient["earliest_admission"], patient["latest_admission"])
                
                perturbed[patient_id] = (ward_id, day)
    
    return perturbed

def determine_move(current_schedule, new_schedule):
    """
    Determines what move was made to transform current_schedule into new_schedule.
    Returns tuple (patient_id, old_assignment, new_assignment) or None if can't determine.
    
    Args:
        current_schedule: Current schedule
        new_schedule: New schedule after the move
        
    Returns:
        tuple: (patient_id, old_assignment, new_assignment)
    """
    for patient_id in current_schedule:
        if current_schedule[patient_id] != new_schedule[patient_id]:
            return (patient_id, current_schedule[patient_id], new_schedule[patient_id])
    return None

def diversify_solution(data, current_schedule, best_schedule):
    """
    Diversifies the current solution by incorporating elements from the best solution
    along with some random changes to explore new parts of the search space.
    
    Args:
        data: Problem data
        current_schedule: Current schedule
        best_schedule: Best schedule found so far
        
    Returns:
        New diversified schedule
    """
    diversified = copy.deepcopy(current_schedule)
    
    num_patients = len(diversified)
    num_to_diversify = max(1, int(num_patients * random.uniform(0.15, 0.30)))
    
    patients_to_modify = random.sample(list(diversified.keys()), min(num_to_diversify, num_patients))
    
    for patient_id in patients_to_modify:
        patient = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
        
        if random.random() < 0.5 and patient_id in best_schedule:
            diversified[patient_id] = best_schedule[patient_id]
        elif patient:
            available_wards = get_available_wards(data, patient)
            if available_wards:
                ward_id = random.choice(available_wards)
                day = random.randint(patient["earliest_admission"], patient["latest_admission"])
                diversified[patient_id] = (ward_id, day)
    
    return diversified

def hill_climbing(data, max_iterations=5000, max_stagnation=100, num_neighbors=10):
    """
    Implements a hill climbing algorithm for hospital scheduling optimization.
    
    Args:
        data: Dictionary containing all the problem data
        max_iterations: Maximum number of iterations before terminating
        max_stagnation: Maximum iterations without improvement before terminating
        num_neighbors: Number of neighbors to evaluate in each iteration
        
    Returns:
        best_schedule: The optimized patient schedule
        best_fitness: The fitness value of the best schedule
    """
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    iteration = 0
    stagnation_count = 0
    
    print("Starting Hill Climbing...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    while iteration < max_iterations and stagnation_count < max_stagnation:
        neighbors = generate_neighbors(data, current_schedule, num_neighbors)
        
        best_neighbor = None
        best_neighbor_fitness = float('-inf')
        
        for neighbor in neighbors:
            neighbor_fitness = fitness_function(data, neighbor)
            
            if neighbor_fitness > best_neighbor_fitness:
                best_neighbor = neighbor
                best_neighbor_fitness = neighbor_fitness
        
        if best_neighbor is not None and best_neighbor_fitness > current_fitness:
            current_schedule = copy.deepcopy(best_neighbor)
            current_fitness = best_neighbor_fitness
            stagnation_count = 0
            
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {iteration + 1}: New best fitness = {best_fitness:.4f}")
        else:
            stagnation_count += 1
        
        if stagnation_count > 0 and stagnation_count % 10 == 0:
            current_schedule = perturb_schedule(data, current_schedule)
            current_fitness = fitness_function(data, current_schedule)
            print(f"Iteration {iteration + 1}: Perturbation applied, current fitness = {current_fitness:.4f}")
        
        iteration += 1
        
        print(f"Iteration {iteration + 1}: Best Fitness = {best_fitness:.4f}, Stagnation = {stagnation_count}")
        
        if iteration % 50 == 0:
            print(f"Iteration {iteration}/{max_iterations}, Best Fitness: {best_fitness:.4f}, Stagnation: {stagnation_count}/{max_stagnation}")
    

    
    return best_schedule, best_fitness

def simulated_annealing(data, initial_temperature=1000, cooling_rate=0.95, iterations=10000):
    """
    Runs the Simulated Annealing algorithm to find an optimized solution.
    Improved version with periodic reheating and best neighbor selection.
    """
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    temperature = initial_temperature
    stagnation_count = 0
    max_stagnation = 100
    
    print("Starting Simulated Annealing...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    for i in range(iterations):
        if temperature < initial_temperature * 0.3:
            neighbors = [get_neighbor(data, current_schedule) for _ in range(5)]
            neighbor_fitnesses = [fitness_function(data, n) for n in neighbors]
            best_idx = neighbor_fitnesses.index(max(neighbor_fitnesses))
            neighbor_schedule = neighbors[best_idx]
            neighbor_fitness = neighbor_fitnesses[best_idx]
        else:
            neighbor_schedule = get_neighbor(data, current_schedule)
            neighbor_fitness = fitness_function(data, neighbor_schedule)
        
        if neighbor_fitness > current_fitness:
            current_schedule = copy.deepcopy(neighbor_schedule)
            current_fitness = neighbor_fitness
            stagnation_count = 0
            
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {i + 1}: New best fitness = {best_fitness:.4f}, Temperature = {temperature:.2f}")
        else:
            delta = neighbor_fitness - current_fitness
            acceptance_probability = math.exp(delta / temperature)
            
            if random.random() < acceptance_probability:
                current_schedule = copy.deepcopy(neighbor_schedule)
                current_fitness = neighbor_fitness
                stagnation_count = 0
            else:
                stagnation_count += 1
        
        if stagnation_count >= max_stagnation:
            temperature = initial_temperature * 0.5
            stagnation_count = 0
            
            for _ in range(10):
                current_schedule = get_neighbor(data, current_schedule) 
            current_fitness = fitness_function(data, current_schedule)
            
            print(f"Iteration {i + 1}: Reheating applied, new temperature = {temperature:.2f}")
        
        if i % 50 == 0 and i > 0:
            if current_fitness > 0.95 * best_fitness:
                temperature *= (cooling_rate ** 0.7)
            else:
                temperature *= cooling_rate
        else:
            temperature *= cooling_rate
        
        temperature *= cooling_rate
        print(f"Iteration {i + 1}: Best Fitness = {best_fitness:.4f}, Temperature = {temperature:.2f}")
        
        if temperature < 0.01:
            break

    
    return best_schedule

def tabu_search(data, max_iterations=1000, tabu_tenure=20, num_neighbors=15):
    """
    Implements a tabu search algorithm for hospital scheduling optimization.
    
    Args:
        data: Dictionary containing all the problem data
        max_iterations: Maximum number of iterations before terminating
        tabu_tenure: How long a move remains in the tabu list
        num_neighbors: Number of neighbors to evaluate in each iteration
        
    Returns:
        best_schedule: The optimized patient schedule
        best_fitness: The fitness value of the best schedule
    """
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    tabu_list = []
    
    iteration = 0
    stagnation_count = 0
    
    print("Starting Tabu Search...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    while iteration < max_iterations and stagnation_count < 50:
        neighbors = generate_neighbors(data, current_schedule, num_neighbors)
        
        best_neighbor = None
        best_neighbor_fitness = float('-inf')
        best_move = None
        
        for neighbor in neighbors:
            move = determine_move(current_schedule, neighbor)
            if move is None:
                continue
                
            is_tabu = any(move[0] == tabu_move[0] and move[2] == tabu_move[2] for tabu_move in tabu_list)
            
            neighbor_fitness = fitness_function(data, neighbor)
            
            if (not is_tabu or neighbor_fitness > best_fitness) and neighbor_fitness > best_neighbor_fitness:
                best_neighbor = neighbor
                best_neighbor_fitness = neighbor_fitness
                best_move = move
        
        if best_neighbor is None or best_neighbor_fitness <= current_fitness:
            stagnation_count += 1
            
            if stagnation_count % 10 == 0:
                current_schedule = diversify_solution(data, current_schedule, best_schedule)
                current_fitness = fitness_function(data, current_schedule)
                print(f"Iteration {iteration + 1}: Diversification applied, current fitness = {current_fitness:.4f}")
        else:    
            current_schedule = copy.deepcopy(best_neighbor)
            current_fitness = best_neighbor_fitness
            stagnation_count = 0
            
            if best_move:
                tabu_list.append(best_move)
                if len(tabu_list) > tabu_tenure:
                    tabu_list.pop(0)
            
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {iteration + 1}: New best fitness = {best_fitness:.4f}")
        
        print(f"Iteration {iteration + 1}: Best Fitness = {best_fitness:.4f}")
        
        iteration += 1
        
        if iteration % 50 == 0:
            print(f"Iteration {iteration}/{max_iterations}, Best Fitness: {best_fitness:.4f}, Stagnation: {stagnation_count}")
    
    
    return best_schedule, best_fitness


def selection(population, fitness_values):
    """
    Selects parents for the next generation using tournament selection.
    """
    selected_parents = []
    for _ in range(len(population)):
        k = 3
        tournament_indices = random.sample(range(len(population)), k)
        best_index = max(tournament_indices,
                         key=lambda i: fitness_values[i])
        selected_parents.append(population[best_index])
    return selected_parents

def crossover(parent1, parent2):
    """
    Combines two parent schedules to create two offspring schedules.
    Uses a simple one-point crossover.
    """
    offspring1 = parent1.copy()
    offspring2 = parent2.copy()

    crossover_point = random.randint(0, len(parent1) - 1)

    patients = list(parent1.keys())

    for i in range(crossover_point):
        patient_id = patients[i]
        offspring1[patient_id] = parent2[patient_id]
        offspring2[patient_id] = parent1[patient_id]

    return offspring1, offspring2

def mutate(data, schedule, mutation_rate):
    """
    Introduces random changes into a schedule.
    """
    mutated_schedule = schedule.copy()
    for patient in data["patients"]:
        if random.random() < mutation_rate:
            available_wards = get_available_wards(data, patient)
            if available_wards:
                ward_id = random.choice(available_wards)
                day = random.randint(patient["earliest_admission"],
                                     patient["latest_admission"])
                mutated_schedule[patient["patient_id"]] = (ward_id, day)
            else:
                mutated_schedule[patient["patient_id"]] = None
    return mutated_schedule

def genetic_algorithm(data, population_size=100, mutation_rate=0.1, 
                         crossover_rate=0.8, max_generations=300):
    """
    Executes the Genetic Algorithm.
    """
    population = initialize_population(data, population_size)
    best_schedule = None
    best_fitness = float('-inf')

    for generation in range(max_generations):
        fitness_values = [fitness_function(data, schedule) for schedule in population]

        best_index = max(range(len(population)), key=lambda i: fitness_values[i])
        if fitness_values[best_index] > best_fitness:
            best_fitness = fitness_values[best_index]
            best_schedule = population[best_index]

        print(f"Iteration {generation + 1}: Best Fitness = {best_fitness}")

        parents = selection(population, fitness_values)

        new_population = []
        while len(new_population) < population_size:
            parent1 = random.choice(parents)
            parent2 = random.choice(parents)
            if random.random() < crossover_rate:
                offspring1, offspring2 = crossover(parent1, parent2)
                new_population.append(mutate(data, offspring1, mutation_rate))
                new_population.append(mutate(data, offspring2, mutation_rate))
            else:
                new_population.append(mutate(data, parent1, mutation_rate))
                new_population.append(mutate(data, parent2, mutation_rate))

        population = new_population[:population_size]

    return best_fitness, best_schedule