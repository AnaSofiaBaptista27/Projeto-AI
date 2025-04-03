import random
import math
import copy

def read_dat_file():
    seed = str(input("Choose a seed: "))
    min_s = str(input("Choose a number of minor specializations: "))
    filename = "../instances/s" + seed + "m" + min_s + ".dat"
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



def get_available_wards(data, patient):
        """Returns a list of ward IDs that can admit the patient, prioritizing major specializations."""
        major_wards = []
        minor_wards = []
        
        for ward in data["ward_details"]:
            if ward["major_specialisation"] == patient["specialisation"]:
                major_wards.append(ward["ward_id"])
            elif patient["specialisation"] in ward["minor_specialisations"]:
                minor_wards.append(ward["ward_id"])
                
        return major_wards + minor_wards

def initialize_valid_schedule(data):
    """
    Inicializa um agendamento válido garantindo que os pacientes sejam alocados em enfermarias
    compatíveis e sem exceder a capacidade de camas, priorizando aqueles que precisam entrar mais cedo.
    """
    schedule = {}
    ward_occupancy = {ward["ward_id"]: [0] * data["days"] for ward in data["ward_details"]}
    ward_bed_capacity = {ward["ward_id"]: ward["bed_capacity"] for ward in data["ward_details"]}
    
    patients = sorted(data["patients"], key=lambda p: p["earliest_admission"])  # Ordena os pacientes por data de admissão
    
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
            schedule[patient["patient_id"]] = None  # Se não for possível alocar
    
    return schedule


def fitness_function(data, schedule):
    """
    Evaluates the fitness of a schedule based on the objectives.
    Includes penalties for minor specialization assignments and ward overloading.
    """
    attended_patients = 0 # Counter for Attended Patients
    minor_patients = 0 # Counter for Attended Patients in minor specialization
    overload_penalty = 0 # Counter for Attended Patients that are overloading the bed capacity
    operational_cost = 0 # Operational Cost calculation
    workload_imbalance = 0 # Workload imbalance calculation

    # Track bed usage per ward per day
    ward_bed_usage = {}
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(data["days"])]
    
    # Calculate attended patients and update bed usage
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            attended_patients += 1
            ward_id, admission_day = assignment
            
            # Check if assigned to minor specialization ward
            is_minor = True  # Assume minor until proven major
            for ward in data["ward_details"]:
                if ward["ward_id"] == ward_id:
                    if ward["major_specialisation"] == patient["specialisation"]:
                        is_minor = False
                    break
            
            if is_minor:
                minor_patients += 1
                attended_patients -= 1  # Penalty for minor specialization assignment
            
            # Update bed usage for patient's stay
            for day_offset in range(patient["length_of_stay"]):
                day = admission_day + day_offset
                if day < data["days"]:
                    ward_bed_usage[ward_id][day] += 1
    
    # Calculate overload penalty
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        bed_capacity = ward["bed_capacity"]
        
        for day in range(data["days"]):
            # Calculate how many beds are over capacity
            overload = max(0, ward_bed_usage[ward_id][day] - bed_capacity)
            if overload > 0:
                overload_penalty += overload  # Penalty for each patient over capacity
    
    # Calculate operational cost
    operational_cost = calculate_operational_cost(data, schedule)
    
    # Calculate workload imbalance
    workload_imbalance = calculate_workload_imbalance(data, schedule)
    
    # Consider overloading patients as non attended
    attended_patients -= overload_penalty

    # Combine objectives with weights
    weight_attended = 1.0
    weight_minor_spec = 0.5  # Negative because we want to minimize
    weight_overload = -1.0    # Heavy negative weight for overloading
    weight_operational_cost = -0.5  # Negative because we want to minimize
    weight_workload_imbalance = -0.5  # Negative because we want to minimize
    
    fitness = (weight_attended * attended_patients +
            weight_minor_spec * minor_patients +
            weight_overload * overload_penalty +
            weight_operational_cost * operational_cost +
            weight_workload_imbalance * workload_imbalance)
    
    return fitness

def calculate_operational_cost(data, schedule):
    """
    Calculates a simplified operational cost based on patient delays.
    """
    total_delay = 0
    for patient in data["patients"]:
        assignment = schedule.get(patient["patient_id"])
        if assignment:
            assigned_day = assignment[1]
            delay = assigned_day - patient["earliest_admission"]
            total_delay += max(0, delay)  # Delay cannot be negative
    return total_delay

def calculate_workload_imbalance(data, schedule):
    """
    Calculates workload imbalance across all wards and days.
    A lower variance indicates a more balanced workload distribution.
    """
    # Track workload per ward per day
    ward_workload = {}
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        # Initialize with carryover workload
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(data["days"])]
    
    # Calculate workload for each patient assignment
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            ward_id, admission_day = assignment
            
            # Determine workload scaling factor based on specialization match
            workload_factor = 1.0
            for ward in data["ward_details"]:
                if ward["ward_id"] == ward_id:
                    # Check if this is a minor specialization assignment
                    if ward["major_specialisation"] != patient["specialisation"]:
                        # Find the scaling factor for this specialization
                        for specialism in data["specialisms"]:
                            if specialism["specialism_id"] == patient["specialisation"]:
                                workload_factor = specialism["workload_scaling_factor"]
                                break
                    break
            
            # Add workload for each day of the patient's stay
            for day_offset in range(patient["length_of_stay"]):
                stay_day = admission_day + day_offset
                if stay_day < data["days"]:
                    # Apply workload factor to the patient's daily workload
                    if day_offset < len(patient["workload_per_day"]):
                        scaled_workload = patient["workload_per_day"][day_offset] * workload_factor
                        ward_workload[ward_id][stay_day] += scaled_workload
    
    # Calculate normalized ward workloads (as percentage of capacity)
    normalized_workloads = []
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        capacity = ward["workload_capacity"]
        for day in range(data["days"]):
            # Calculate workload as percentage of capacity
            if capacity > 0:  # Avoid division by zero
                utilization = ward_workload[ward_id][day] / capacity
                normalized_workloads.append(utilization)
    
    # Calculate variance of the normalized workloads
    if normalized_workloads:
        mean_utilization = sum(normalized_workloads) / len(normalized_workloads)
        variance = sum((util - mean_utilization) ** 2 for util in normalized_workloads) / len(normalized_workloads)
        return variance
    
    return 0.0  # If no workload data, return zero imbalance

def get_neighbor(data, schedule):
    """
    Gera uma solução vizinha alterando aleatoriamente a enfermaria ou dia de um paciente.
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

def simulated_annealing(data, initial_temperature, cooling_rate, iterations):
    """
    Executa o algoritmo Simulated Annealing para encontrar uma solução otimizada.
    Versão melhorada com reaquecimento periódico e seleção de melhores vizinhos.
    """
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    temperature = initial_temperature
    stagnation_count = 0
    max_stagnation = 100  # Limite de estagnação antes de aplicar reaquecimento
    
    print("Starting Simulated Annealing...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    for i in range(iterations):
        # Gera múltiplos vizinhos e escolhe o melhor quando a temperatura é baixa
        if temperature < initial_temperature * 0.3:  # Quando temperatura está baixa (30% da inicial)
            # Gerar múltiplos vizinhos para exploração mais direcionada em temperaturas baixas
            neighbors = [get_neighbor(data, current_schedule) for _ in range(5)]
            neighbor_fitnesses = [fitness_function(data, n) for n in neighbors]
            best_idx = neighbor_fitnesses.index(max(neighbor_fitnesses))
            neighbor_schedule = neighbors[best_idx]
            neighbor_fitness = neighbor_fitnesses[best_idx]
        else:
            # Em altas temperaturas, mantém a exploração aleatória tradicional
            neighbor_schedule = get_neighbor(data, current_schedule)
            neighbor_fitness = fitness_function(data, neighbor_schedule)
        
        # Aceita o vizinho se for melhor
        if neighbor_fitness > current_fitness:
            current_schedule = copy.deepcopy(neighbor_schedule)
            current_fitness = neighbor_fitness
            stagnation_count = 0
            
            # Atualiza a melhor solução se necessário
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {i + 1}: New best fitness = {best_fitness:.4f}, Temperature = {temperature:.2f}")
        else:
            # Critério de aceitação de Metropolis
            delta = neighbor_fitness - current_fitness
            acceptance_probability = math.exp(delta / temperature)
            
            if random.random() < acceptance_probability:
                current_schedule = copy.deepcopy(neighbor_schedule)
                current_fitness = neighbor_fitness
                stagnation_count = 0
            else:
                stagnation_count += 1
        
        # Aplica reaquecimento se estagnado por muito tempo
        if stagnation_count >= max_stagnation:
            temperature = initial_temperature * 0.5  # Reaquece para 50% da temperatura inicial
            stagnation_count = 0
            
            # Aplica uma perturbação maior ao schedule atual
            for _ in range(10):  # Modifica vários pacientes de uma vez
                current_schedule = get_neighbor(data, current_schedule) 
            current_fitness = fitness_function(data, current_schedule)
            
            print(f"Iteração {i + 1}: Aplicado reaquecimento, nova temperatura = {temperature:.2f}")
        
        # Resfriamento adaptativo - mais lento quando perto da solução boa
        if i % 50 == 0 and i > 0:
            if current_fitness > 0.95 * best_fitness:  # Está perto de uma boa solução
                temperature *= (cooling_rate ** 0.7)  # Resfria mais lentamente
            else:
                temperature *= cooling_rate  # Resfria normalmente
        else:
            temperature *= cooling_rate
        
        temperature *= cooling_rate
        print(f"Iteration {i + 1}: Best Fitness = {best_fitness:.4f}, Temperature = {temperature:.2f}")
        
        if temperature < 0.01:
            break

    
    return best_schedule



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
    
    # Track bed usage and workload per ward per day
    ward_bed_usage = {}
    ward_workload = {}
    
    # Initialize tracking for each ward and day
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(days)]
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(days)]
    
    # Check patient constraints and build ward usage
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        
        if patient_id not in schedule or schedule[patient_id] is None:
            validation_report["detailed_issues"].append(
                f"Patient {patient_id} not scheduled")
            continue
            
        ward_id, admission_day = schedule[patient_id]
        
        # Check admission date constraints
        if admission_day < patient["earliest_admission"] or admission_day > patient["latest_admission"]:
            validation_report["date_constraints_met"] = False
            validation_report["detailed_issues"].append(
                f"Patient {patient_id}: Scheduled on day {admission_day}, but allowed range is " +
                f"{patient['earliest_admission']}-{patient['latest_admission']}")
        
        # Check specialization constraints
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
        
        # Update bed usage and workload for each day of patient's stay
        for day_offset in range(patient["length_of_stay"]):
            current_day = admission_day + day_offset
            if current_day < days:
                # Update bed usage
                ward_bed_usage[ward_id][current_day] += 1
                
                # Update workload - apply scaling factor if needed
                workload_factor = 1.0
                if assigned_ward["major_specialisation"] != patient["specialisation"]:
                    for specialism in data["specialisms"]:
                        if specialism["specialism_id"] == patient["specialisation"]:
                            workload_factor = specialism["workload_scaling_factor"]
                            break
                
                ward_workload[ward_id][current_day] += patient["workload_per_day"][day_offset] * workload_factor
    
    # Check bed capacity constraints
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        bed_capacity = ward["bed_capacity"]
        
        for day in range(days):
            if ward_bed_usage[ward_id][day] > bed_capacity:
                validation_report["bed_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_bed_usage[ward_id][day]} beds used, capacity is {bed_capacity}")
    
    # Check workload capacity constraints
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        workload_capacity = ward["workload_capacity"]
        
        for day in range(days):
            if ward_workload[ward_id][day] > workload_capacity:
                validation_report["workload_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_workload[ward_id][day]:.2f} workload, capacity is {workload_capacity}")
    
    # Determine overall validity
    is_valid = (
        validation_report["date_constraints_met"] and
        validation_report["specialization_constraints_met"] and
        len(validation_report["bed_capacity_violated"]) == 0 and
        len(validation_report["workload_capacity_violated"]) == 0
    )
    
    # Print summary for beds and workload
    validation_report["daily_bed_usage"] = ward_bed_usage
    validation_report["daily_workload"] = ward_workload

    return is_valid, validation_report


# NEW FUNCTIONS FOR HILL CLIMBING IMPLEMENTATION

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
        # Select a modification type
        move_type = random.choice(["reassign_ward", "reassign_day", "swap_patients"])
        
        if move_type == "reassign_ward":
            # Make a copy of the schedule
            neighbor = copy.deepcopy(schedule)
            
            # Randomly select a patient
            patient_ids = list(neighbor.keys())
            if not patient_ids:
                continue
                
            patient_id = random.choice(patient_ids)
            patient_data = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
            
            if patient_data and neighbor[patient_id]:
                current_ward, admission_day = neighbor[patient_id]
                available_wards = get_available_wards(data, patient_data)
                
                # Remove the current ward from available wards
                if current_ward in available_wards and len(available_wards) > 1:
                    available_wards.remove(current_ward)
                
                if available_wards:
                    # Choose a new ward
                    new_ward = random.choice(available_wards)
                    
                    # Update the assignment
                    neighbor[patient_id] = (new_ward, admission_day)
                    neighbors.append(neighbor)
        
        elif move_type == "reassign_day":
            # Make a copy of the schedule
            neighbor = copy.deepcopy(schedule)
            
            # Randomly select a patient
            patient_ids = list(neighbor.keys())
            if not patient_ids:
                continue
                
            patient_id = random.choice(patient_ids)
            patient_data = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
            
            if patient_data and neighbor[patient_id]:
                current_ward, current_day = neighbor[patient_id]
                earliest = patient_data["earliest_admission"]
                latest = patient_data["latest_admission"]
                
                # Generate a list of possible new days
                possible_days = [d for d in range(earliest, latest + 1) if d != current_day]
                
                if possible_days:
                    # Choose a new day
                    new_day = random.choice(possible_days)
                    
                    # Update the assignment
                    neighbor[patient_id] = (current_ward, new_day)
                    neighbors.append(neighbor)
        
        elif move_type == "swap_patients":
            # Make a copy of the schedule
            neighbor = copy.deepcopy(schedule)
            
            # Randomly select two patients
            patient_ids = list(neighbor.keys())
            if len(patient_ids) < 2:
                continue
                
            p1_id = random.choice(patient_ids)
            p2_id = random.choice([p for p in patient_ids if p != p1_id])
            
            if neighbor[p1_id] and neighbor[p2_id]:
                # Swap their assignments
                neighbor[p1_id], neighbor[p2_id] = neighbor[p2_id], neighbor[p1_id]
                neighbors.append(neighbor)
    
    # Add additional check for validity of neighboring solutions
    valid_neighbors = []
    for neighbor in neighbors:
        is_valid, _ = validate_schedule(neighbor, data)
        if is_valid:
            valid_neighbors.append(neighbor)
    
    # Return list of valid neighbors, or if none are valid, just return the original list
    return valid_neighbors if valid_neighbors else neighbors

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
    # Start with a valid schedule
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    iteration = 0
    stagnation_count = 0
    
    print("Starting Hill Climbing...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    while iteration < max_iterations and stagnation_count < max_stagnation:
        # Generate multiple neighboring solutions
        neighbors = generate_neighbors(data, current_schedule, num_neighbors)
        
        # Find the best neighbor
        best_neighbor = None
        best_neighbor_fitness = float('-inf')
        
        for neighbor in neighbors:
            neighbor_fitness = fitness_function(data, neighbor)
            
            if neighbor_fitness > best_neighbor_fitness:
                best_neighbor = neighbor
                best_neighbor_fitness = neighbor_fitness
        
        # If the best neighbor is better than current, move to it
        if best_neighbor is not None and best_neighbor_fitness > current_fitness:
            current_schedule = copy.deepcopy(best_neighbor)
            current_fitness = best_neighbor_fitness
            stagnation_count = 0
            
            # Update the best solution if needed
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {iteration + 1}: Nova best fitness = {best_fitness:.4f}")
        else:
            stagnation_count += 1
        
        # Every 10 iterations, apply a perturbation to escape local optima
        if stagnation_count > 0 and stagnation_count % 10 == 0:
            current_schedule = perturb_schedule(data, current_schedule)
            current_fitness = fitness_function(data, current_schedule)
            print(f"Iteration {iteration + 1}: Perturbation applied, current fitness = {current_fitness:.4f}")
        
        iteration += 1
        
        # Print iteration status in the same style as Simulated Annealing
        print(f"Iteration {iteration + 1}: Best Fitness = {best_fitness:.4f}, Stagnation = {stagnation_count}")
        
        # Periodic detailed status update
        if iteration % 50 == 0:
            print(f"Iteration {iteration}/{max_iterations}, Best Fitness: {best_fitness:.4f}, Stagnation: {stagnation_count}/{max_stagnation}")
    

    
    return best_schedule, best_fitness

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
    
    # Determine how many patients to perturb (10-20% of total)
    num_patients = len(schedule)
    num_to_perturb = max(1, int(num_patients * random.uniform(0.1, 0.2)))
    
    # Select patients to perturb
    patients_to_perturb = random.sample(list(perturbed.keys()), min(num_to_perturb, num_patients))
    
    for patient_id in patients_to_perturb:
        patient = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
        
        if patient:
            # Choose a random ward from available wards
            available_wards = get_available_wards(data, patient)
            
            if available_wards:
                ward_id = random.choice(available_wards)
                
                # Choose a random day within admission window
                day = random.randint(patient["earliest_admission"], patient["latest_admission"])
                
                # Apply the change
                perturbed[patient_id] = (ward_id, day)
    
    return perturbed

def run_optimization(data, algorithm="hill_climbing", num_runs=3):
    """
    Run multiple optimization runs using the specified algorithm and return the best result.
    
    Args:
        data: Problem data
        algorithm: "hill_climbing" or "simulated_annealing"
        num_runs: Number of optimization runs
        
    Returns:
        best_schedule: Best schedule found
        best_fitness: Fitness of the best schedule
    """
    best_schedule = None
    best_fitness = float('-inf')
    
    for run in range(num_runs):
        print(f"\n=== Iniciando execução {run + 1}/{num_runs} ===")
        
        if algorithm == "hill_climbing":
            schedule, fitness = hill_climbing(data, max_iterations=500, max_stagnation=50)
        elif algorithm == "simulated_annealing":
            schedule, fitness = simulated_annealing(data, initial_temperature=100, cooling_rate=0.95, iterations=500)
        else:
            raise ValueError(f"Algoritmo desconhecido: {algorithm}")
        
        # Validate the final schedule
        is_valid, validation_report = validate_schedule(schedule, data)
        
        print(f"Solução válida: {is_valid}")
        if not is_valid:
            print("Problemas encontrados:")
            for issue in validation_report["detailed_issues"]:
                print(f"- {issue}")
        
        if fitness > best_fitness:
            best_fitness = fitness
            best_schedule = schedule
            print(f"Nova melhor solução encontrada com fitness: {best_fitness:.4f}")
    
    print("\n=== Resultado final após {num_runs} execuções ===")
    print(f"Melhor fitness: {best_fitness:.4f}")
    
    return best_schedule, best_fitness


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
    # Start with a valid schedule
    current_schedule = initialize_valid_schedule(data)
    current_fitness = fitness_function(data, current_schedule)
    
    best_schedule = copy.deepcopy(current_schedule)
    best_fitness = current_fitness
    
    # Initialize tabu list - will store recent moves
    # Format: (patient_id, (old_ward, old_day), (new_ward, new_day))
    tabu_list = []
    
    iteration = 0
    stagnation_count = 0
    
    print("Starting Tabu Search...")
    print(f"Initial Fitness: {current_fitness:.4f}")
    
    while iteration < max_iterations and stagnation_count < 50:
        # Generate multiple neighboring solutions
        neighbors = generate_neighbors(data, current_schedule, num_neighbors)
        
        # Find the best non-tabu neighbor
        best_neighbor = None
        best_neighbor_fitness = float('-inf')
        best_move = None
        
        for neighbor in neighbors:
            # Determine what move was made to get this neighbor
            move = determine_move(current_schedule, neighbor)
            if move is None:
                continue
                
            # Check if this move is in the tabu list
            is_tabu = any(move[0] == tabu_move[0] and move[2] == tabu_move[2] for tabu_move in tabu_list)
            
            neighbor_fitness = fitness_function(data, neighbor)
            
            # Accept if not tabu or if it gives the best solution overall (aspiration criterion)
            if (not is_tabu or neighbor_fitness > best_fitness) and neighbor_fitness > best_neighbor_fitness:
                best_neighbor = neighbor
                best_neighbor_fitness = neighbor_fitness
                best_move = move
        
        # If no improvement is possible, increment stagnation counter
        if best_neighbor is None or best_neighbor_fitness <= current_fitness:
            stagnation_count += 1
            
            # Apply diversification after certain stagnation threshold
            if stagnation_count % 10 == 0:
                current_schedule = diversify_solution(data, current_schedule, best_schedule)
                current_fitness = fitness_function(data, current_schedule)
                print(f"Iteration {iteration + 1}: Diversification applied, current fitness = {current_fitness:.4f}")
            # Move to the best neighbor
        else:    
            current_schedule = copy.deepcopy(best_neighbor)
            current_fitness = best_neighbor_fitness
            stagnation_count = 0
            
            # Add the move to tabu list
            if best_move:
                tabu_list.append(best_move)
                # Keep tabu list to specified tenure
                if len(tabu_list) > tabu_tenure:
                    tabu_list.pop(0)  # Remove oldest entry
            
            # Update best solution if needed
            if current_fitness > best_fitness:
                best_schedule = copy.deepcopy(current_schedule)
                best_fitness = current_fitness
                print(f"Iteration {iteration + 1}: New best fitness = {best_fitness:.4f}")
        
        # Print iteration status in the same style as Simulated Annealing
        print(f"Iteration {iteration + 1}: Best Fitness = {best_fitness:.4f}")
        
        iteration += 1
        
        # Periodic status update
        if iteration % 50 == 0:
            print(f"Iteration {iteration}/{max_iterations}, Best Fitness: {best_fitness:.4f}, Stagnation: {stagnation_count}")
    
    
    return best_schedule, best_fitness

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
    
    # Determine how many patients to modify (15-30% of total)
    num_patients = len(diversified)
    num_to_diversify = max(1, int(num_patients * random.uniform(0.15, 0.30)))
    
    # Select patients to modify
    patients_to_modify = random.sample(list(diversified.keys()), min(num_to_diversify, num_patients))
    
    for patient_id in patients_to_modify:
        patient = next((p for p in data["patients"] if p["patient_id"] == patient_id), None)
        
        # With 50% probability, take assignment from best schedule
        if random.random() < 0.5 and patient_id in best_schedule:
            diversified[patient_id] = best_schedule[patient_id]
        # Otherwise, create a new random valid assignment
        elif patient:
            available_wards = get_available_wards(data, patient)
            if available_wards:
                ward_id = random.choice(available_wards)
                day = random.randint(patient["earliest_admission"], patient["latest_admission"])
                diversified[patient_id] = (ward_id, day)
    
    # Return the diversified solution
    return diversified


def print_validation_results(data, is_valid, validation_report):
    """
    Prints the validation results in a readable format, prioritizing bed capacity 
    and specialization constraints as the critical requirements.
    """
    # Recalculate validity based only on bed capacity and specialization constraints
    critical_constraints_met = (
        validation_report["specialization_constraints_met"] and
        len(validation_report["bed_capacity_violated"]) == 0
    )
    
    print("\n===== SCHEDULE VALIDATION =====")
    if critical_constraints_met:
        print("✅ Schedule is VALID for critical constraints!")
    else:
        print("❌ Schedule is INVALID for critical constraints. See details below:")
    
    # Show the critical constraints first with appropriate emphasis
    print("\nCritical Constraints:")
    print("1. Bed Capacity:", "✅ Met" if not validation_report["bed_capacity_violated"] else "❌ VIOLATED")
    print("2. Specialization Compatibility:", "✅ Met" if validation_report["specialization_constraints_met"] else "❌ VIOLATED")
    
    # Show secondary constraints with less emphasis
    print("\nSecondary Constraints (Optimization Targets):")
    print("- Admission Date Window:", "✅ Met" if validation_report["date_constraints_met"] else "⚠️ Some delays present")
    print("- Workload Capacity:", "✅ Met" if not validation_report["workload_capacity_violated"] else "⚠️ Some imbalances present")
    
    if validation_report["detailed_issues"]:
        print("\nDetailed Issues:")
        for issue in validation_report["detailed_issues"]:
            print("  - " + issue)
    
    if validation_report["bed_capacity_violated"]:
        print("\n⛔ Bed Capacity Violations (CRITICAL):")
        for violation in validation_report["bed_capacity_violated"]:
            print("  - " + violation)
    
    if validation_report["workload_capacity_violated"]:
        print("\nWorkload Capacity Considerations:")
        for violation in validation_report["workload_capacity_violated"]:
            print("  - " + violation)
    
    print("\n=== Summary of Resource Usage ===")
    for ward_id, usage in validation_report["daily_bed_usage"].items():
        max_capacity = next(ward["bed_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"Ward {ward_id} Bed Usage: {usage} (Max: {max_capacity})")
    
    for ward_id, usage in validation_report["daily_workload"].items():
        max_capacity = next(ward["workload_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"Ward {ward_id} Workload: [{', '.join([f'{w:.1f}' for w in usage])}] (Max: {max_capacity})")
    
    print("\n===============================")




def display_schedule(data, schedule, fitness=None):
    """
    Displays the schedule in a well-organized tabular format.
    Patients are sorted by admission day to show the order they enter the hospital.
    
    Args:
        data: Problem data
        schedule: The patient schedule
        fitness: Optional fitness value of the schedule to display in summary
    """
    # Create a list of tuples (patient_id, ward_id, admission_day, length_of_stay, specialization)
    schedule_entries = []
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            ward_id, admission_day = assignment
            schedule_entries.append((
                patient_id,
                ward_id,
                admission_day,
                patient["length_of_stay"],
                patient["specialisation"],
                patient["earliest_admission"],
                patient["latest_admission"]
            ))
        else:
            # For patients who couldn't be scheduled
            schedule_entries.append((
                patient_id,
                "NOT SCHEDULED",
                -1,
                patient["length_of_stay"],
                patient["specialisation"],
                patient["earliest_admission"],
                patient["latest_admission"]
            ))
    
    # Sort by admission day (earlier admissions first)
    schedule_entries.sort(key=lambda x: (x[2] if x[2] >= 0 else float('inf'), x[0]))
    
    # Get ward specialization mapping for easier display
    ward_specializations = {}
    for ward in data["ward_details"]:
        ward_specializations[ward["ward_id"]] = ward["major_specialisation"]
    
    # Print the table header
    print("\n============================== HOSPITAL SCHEDULE ==============================")
    print("| {:<8} | {:<8} | {:<13} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
        "Patient", "Ward", "Admission Day", "Stay", "Specialty", "Ward Spec.", "Time Window"
    ))
    print("|" + "-" * 10 + "|" + "-" * 10 + "|" + "-" * 15 + "|" + "-" * 9 + "|" + "-" * 12 + "|" + "-" * 14 + "|" + "-" * 12 + "|")
    
    # Print each patient's assignment
    for entry in schedule_entries:
        patient_id, ward_id, admission_day, los, spec, earliest, latest = entry
        
        if ward_id != "NOT SCHEDULED":
            ward_spec = ward_specializations.get(ward_id, "Unknown")
            # Check if this is a minor specialization assignment
            specialization_match = "✓" if ward_spec == spec else "✗"
            ward_info = f"{ward_id} {specialization_match}"
            time_window = f"{earliest}-{latest}"
            
            print("| {:<8} | {:<8} | Day {:<10} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
                patient_id, ward_info, admission_day, los, spec, ward_spec, time_window
            ))
        else:
            time_window = f"{earliest}-{latest}"
            print("| {:<8} | {:<8} | {:<13} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
                patient_id, "N/A", "Not Scheduled", los, spec, "N/A", time_window
            ))
    
    print("===========================================================================")
    
    # Print summary statistics
    total_patients = len(data["patients"])
    scheduled_patients = sum(1 for entry in schedule_entries if entry[1] != "NOT SCHEDULED")
    unscheduled_patients = total_patients - scheduled_patients
    
    print(f"\nSummary:")
    if fitness is not None:
        print(f"- Schedule fitness: {fitness:.4f}")
    print(f"- Total patients: {total_patients}")
    print(f"- Scheduled patients: {scheduled_patients} ({scheduled_patients/total_patients:.1%})")
    print(f"- Unscheduled patients: {unscheduled_patients} ({unscheduled_patients/total_patients:.1%})")
    
    # Count patients assigned to their major specialization
    major_spec_count = 0
    minor_spec_count = 0
    
    for entry in schedule_entries:
        if entry[1] != "NOT SCHEDULED":
            patient_id, ward_id, _, _, spec, _, _ = entry
            ward_spec = ward_specializations.get(ward_id)
            if ward_spec == spec:
                major_spec_count += 1
            else:
                minor_spec_count += 1
    
    if scheduled_patients > 0:
        print(f"- Patients in major specialization: {major_spec_count} ({major_spec_count/scheduled_patients:.1%})")
        print(f"- Patients in minor specialization: {minor_spec_count} ({minor_spec_count/scheduled_patients:.1%})")

def main():
    while True:
        print("\nMenu:")
        print("1 - Execute Initial Solution")
        print("2 - Execute Simulated Annealing")
        print("3 - Execute Hill Climbing")
        print("4 - Execute Tabu Search")
        print("5 - Exit")
        
        escolha = input("Select an option: ")
        
        if escolha == "1":
            data = read_dat_file()
            if data:
                schedule = initialize_valid_schedule(data)
                best_fitness = fitness_function(data, schedule)
                is_valid, validation_report = validate_schedule(schedule, data)
                print_validation_results(data, is_valid, validation_report)
                display_schedule(data, schedule, best_fitness)  # Pass fitness value

        elif escolha == "2":
            data = read_dat_file()
            if data:
                initial_temperature = 1000
                cooling_rate = 0.9995
                iterations = 10000
                best_schedule = simulated_annealing(data, initial_temperature, cooling_rate, iterations)
                best_fitness = fitness_function(data, best_schedule)  # Calculate fitness of final solution
                is_valid, validation_report = validate_schedule(best_schedule, data)
                print_validation_results(data, is_valid, validation_report)
                display_schedule(data, best_schedule, best_fitness)  # Pass fitness value

        elif escolha == "3":
            data = read_dat_file()
            if data:
                best_schedule, best_fitness = hill_climbing(data)
                is_valid, validation_report = validate_schedule(best_schedule, data)
                print_validation_results(data, is_valid, validation_report)
                display_schedule(data, best_schedule, best_fitness)  # Pass fitness value
                
        elif escolha == "4":
            data = read_dat_file()
            if data:
                best_schedule, best_fitness = tabu_search(data)
                is_valid, validation_report = validate_schedule(best_schedule, data)
                print_validation_results(data, is_valid, validation_report)
                display_schedule(data, best_schedule, best_fitness)  # Pass fitness value

        elif escolha == "5":
            print("Exit...")
            break
        else:
            print("Invalid option. Try again.")

if __name__ == "__main__":
    main()