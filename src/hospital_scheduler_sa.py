import random
import math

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
    """
    current_schedule = initialize_valid_schedule(data)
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
        print(f"Iteração {i + 1}: Melhor Fitness = {best_fitness:.4f}, Temperatura = {temperature:.2f}")
        
        if temperature < 0.01:
            break
    
    print("\n--- Resultado Final do Simulated Annealing ---")
    print(f"Melhor Fitness: {best_fitness:.4f}\n")
    return best_schedule

def get_neighbor_hill_climbing(data, schedule):
    """
    Gera uma solução vizinha alterando aleatoriamente a enfermaria ou dia de um paciente.
    """
    neighbor = schedule.copy()
    patient_id = random.choice(list(neighbor.keys()))
    patient = next(p for p in data["patients"] if p["patient_id"] == patient_id)
    available_wards = get_available_wards(data, patient)
    
    if available_wards:
        # Alterar aleatoriamente a enfermaria e o dia do paciente
        new_ward = random.choice(available_wards)
        new_day = random.randint(patient["earliest_admission"], patient["latest_admission"])
        neighbor[patient_id] = (new_ward, new_day)
    
    return neighbor



def hill_climbing(data, initial_schedule, max_iterations=10000):
    """
    Executa o algoritmo Hill Climbing para encontrar uma solução otimizada.
    """
    current_schedule = initial_schedule
    current_fitness = fitness_function(data, current_schedule)
    best_schedule = current_schedule
    best_fitness = current_fitness

    print("Iniciando Hill Climbing...")
    
    for i in range(max_iterations):
        neighbor_schedule = get_neighbor_hill_climbing(data, current_schedule)
        neighbor_fitness = fitness_function(data, neighbor_schedule)
        
        # Se a solução vizinha for melhor, atualiza a solução atual
        if neighbor_fitness > current_fitness:
            current_schedule = neighbor_schedule
            current_fitness = neighbor_fitness
            
            # Atualiza a melhor solução encontrada
            if current_fitness > best_fitness:
                best_schedule = current_schedule
                best_fitness = current_fitness
        
        print(f"Iteração {i + 1}: Melhor Fitness = {best_fitness:.4f}")
        
        # Se não houver melhoria na solução, encerra
        if neighbor_fitness <= current_fitness:
            break
    
    print("\n--- Resultado Final do Hill Climbing ---")
    print(f"Melhor Fitness: {best_fitness:.4f}\n")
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

def print_validation_results(data, is_valid, validation_report):
    """
    Prints the validation results in a readable format.
    """
    print("\n===== SCHEDULE VALIDATION =====")
    if is_valid:
        print("✅ Schedule is VALID and meets all constraints!")
    else:
        print("❌ Schedule is INVALID. See details below:")
    
    print("\n1. Date Constraints:", "✅ Met" if validation_report["date_constraints_met"] else "❌ Violated")
    print("2. Specialization Constraints:", "✅ Met" if validation_report["specialization_constraints_met"] else "❌ Violated")
    print("3. Bed Capacity Constraints:", "✅ Met" if not validation_report["bed_capacity_violated"] else "❌ Violated")
    print("4. Workload Capacity Constraints:", "✅ Met" if not validation_report["workload_capacity_violated"] else "❌ Violated")
    
    if validation_report["detailed_issues"]:
        print("\nDetailed Issues:")
        for issue in validation_report["detailed_issues"]:
            print("  - " + issue)
    
    if validation_report["bed_capacity_violated"]:
        print("\nBed Capacity Violations:")
        for violation in validation_report["bed_capacity_violated"]:
            print("  - " + violation)
    
    if validation_report["workload_capacity_violated"]:
        print("\nWorkload Capacity Violations:")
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

def main():
    while True:
        print("\nMenu de Opções:")
        print("1 - Executar Solução Inicial")
        print("2 - Executar Simulated Annealing")
        print("3 - Executar Hill Climbing")
        print("4 - Sair")
        
        escolha = input("Escolha uma opção: ")
        
        if escolha == "1":
            data = read_dat_file()
            if data:
                schedule = initialize_valid_schedule(data)
                best_fitness = fitness_function(data, schedule)
                is_valid, validation_report = validate_schedule(schedule, data)
                print_validation_results(data, is_valid, validation_report)
                print("Solução inicial gerada com sucesso.")
                print(f"Custo final da solução inicial: {best_fitness:.4f}")

        elif escolha == "2":
            data = read_dat_file()
            if data:
                initial_temperature = 1000
                cooling_rate = 0.9995
                iterations = 10000
                best_schedule = simulated_annealing(data, initial_temperature, cooling_rate, iterations)
                is_valid, validation_report = validate_schedule(best_schedule, data)
                print_validation_results(data, is_valid, validation_report)
                print("Simulated Annealing concluído.")

        elif escolha == "3":
            data = read_dat_file()
            if data:
                initial_schedule = initialize_valid_schedule(data)
                best_schedule = hill_climbing(data, initial_schedule)
                is_valid, validation_report = validate_schedule(best_schedule, data)
                print_validation_results(data, is_valid, validation_report)
                print("Hill Climbing concluído.")

        elif escolha == "4":
            print("Saindo...")
            break
        else:
            print("Opção inválida. Tente novamente.")

if __name__ == "__main__":
    main()