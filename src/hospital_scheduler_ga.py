import random

def read_dat_file():
    """
    Reads data from a .dat file based on user input for seed and 
    minor specializations.
    """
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

class HospitalSchedulerGA:
    def __init__(self, data,
                 population_size=100, mutation_rate=0.1,
                 crossover_rate=0.8, max_generations=300):
        """
        Initializes the Genetic Algorithm for hospital scheduling.
        Now takes the data dictionary directly.
        """
        self.data = data
        self.population_size = population_size
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.max_generations = max_generations
        self.population = self.initialize_population()


    def initialize_population(self):
        """
        Creates an initial population of random solutions.
        Each solution is a schedule: {patient_id: (ward_id, day)}
        """
        population = []
        for _ in range(self.population_size):
            schedule = {}
            for patient in self.data["patients"]:
                # Randomly assign patient to a ward and day within their limits
                available_wards = self.get_available_wards(patient)
                if available_wards:
                    ward_id = random.choice(available_wards)
                    day = random.randint(patient["earliest_admission"],
                                         patient["latest_admission"])
                    schedule[patient["patient_id"]] = (ward_id, day)
                else:
                    # Patient cannot be scheduled
                    schedule[patient["patient_id"]] = None
            population.append(schedule)
        return population

    def get_available_wards(self, patient):
        """Returns a list of ward IDs that can admit the patient, prioritizing major specializations."""
        major_wards = []
        minor_wards = []
        
        for ward in self.data["ward_details"]:
            if ward["major_specialisation"] == patient["specialisation"]:
                major_wards.append(ward["ward_id"])
            elif patient["specialisation"] in ward["minor_specialisations"]:
                minor_wards.append(ward["ward_id"])
                
        return major_wards + minor_wards

    def fitness_function(self, schedule):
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
        for ward in self.data["ward_details"]:
            ward_id = ward["ward_id"]
            ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(self.data["days"])]
        
        # Calculate attended patients and update bed usage
        for patient in self.data["patients"]:
            patient_id = patient["patient_id"]
            assignment = schedule.get(patient_id)
            
            if assignment:
                attended_patients += 1
                ward_id, admission_day = assignment
                
                # Check if assigned to minor specialization ward
                is_minor = True  # Assume minor until proven major
                for ward in self.data["ward_details"]:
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
                    if day < self.data["days"]:
                        ward_bed_usage[ward_id][day] += 1
        
        # Calculate overload penalty
        for ward in self.data["ward_details"]:
            ward_id = ward["ward_id"]
            bed_capacity = ward["bed_capacity"]
            
            for day in range(self.data["days"]):
                # Calculate how many beds are over capacity
                overload = max(0, ward_bed_usage[ward_id][day] - bed_capacity)
                if overload > 0:
                    overload_penalty += overload  # Penalty for each patient over capacity
        
        # Calculate operational cost
        operational_cost = self.calculate_operational_cost(schedule)
        
        # Calculate workload imbalance
        workload_imbalance = self.calculate_workload_imbalance(schedule)
        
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

    def calculate_operational_cost(self, schedule):
        """
        Calculates a simplified operational cost based on patient delays.
        """
        total_delay = 0
        for patient in self.data["patients"]:
            assignment = schedule.get(patient["patient_id"])
            if assignment:
                assigned_day = assignment[1]
                delay = assigned_day - patient["earliest_admission"]
                total_delay += max(0, delay)  # Delay cannot be negative
        return total_delay

    def calculate_workload_imbalance(self, schedule):
        """
        Calculates workload imbalance across all wards and days.
        A lower variance indicates a more balanced workload distribution.
        """
        # Track workload per ward per day
        ward_workload = {}
        for ward in self.data["ward_details"]:
            ward_id = ward["ward_id"]
            # Initialize with carryover workload
            ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(self.data["days"])]
        
        # Calculate workload for each patient assignment
        for patient in self.data["patients"]:
            patient_id = patient["patient_id"]
            assignment = schedule.get(patient_id)
            
            if assignment:
                ward_id, admission_day = assignment
                
                # Determine workload scaling factor based on specialization match
                workload_factor = 1.0
                for ward in self.data["ward_details"]:
                    if ward["ward_id"] == ward_id:
                        # Check if this is a minor specialization assignment
                        if ward["major_specialisation"] != patient["specialisation"]:
                            # Find the scaling factor for this specialization
                            for specialism in self.data["specialisms"]:
                                if specialism["specialism_id"] == patient["specialisation"]:
                                    workload_factor = specialism["workload_scaling_factor"]
                                    break
                        break
                
                # Add workload for each day of the patient's stay
                for day_offset in range(patient["length_of_stay"]):
                    stay_day = admission_day + day_offset
                    if stay_day < self.data["days"]:
                        # Apply workload factor to the patient's daily workload
                        if day_offset < len(patient["workload_per_day"]):
                            scaled_workload = patient["workload_per_day"][day_offset] * workload_factor
                            ward_workload[ward_id][stay_day] += scaled_workload
        
        # Calculate normalized ward workloads (as percentage of capacity)
        normalized_workloads = []
        for ward in self.data["ward_details"]:
            ward_id = ward["ward_id"]
            capacity = ward["workload_capacity"]
            for day in range(self.data["days"]):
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

    def selection(self, population, fitness_values):
        """
        Selects parents for the next generation using tournament selection.
        """
        selected_parents = []
        for _ in range(len(population)):
            # Tournament selection: pick k random individuals and select the best
            k = 3  # Tournament size
            tournament_indices = random.sample(range(len(population)), k)
            best_index = max(tournament_indices,
                             key=lambda i: fitness_values[i])
            selected_parents.append(population[best_index])
        return selected_parents

    def crossover(self, parent1, parent2):
        """
        Combines two parent schedules to create two offspring schedules.
        We'll use a simple one-point crossover.
        """
        offspring1 = parent1.copy()
        offspring2 = parent2.copy()

        # randomly select a crossover point
        crossover_point = random.randint(0, len(parent1) - 1)

        # get the patients
        patients = list(parent1.keys())

        for i in range(crossover_point):
            patient_id = patients[i]
            offspring1[patient_id] = parent2[patient_id]
            offspring2[patient_id] = parent1[patient_id]

        return offspring1, offspring2

    def mutate(self, schedule):
        """
        Introduces random changes into a schedule.
        """
        mutated_schedule = schedule.copy()
        for patient in self.data["patients"]:
            if random.random() < self.mutation_rate:
                available_wards = self.get_available_wards(patient)
                if available_wards:
                    ward_id = random.choice(available_wards)
                    day = random.randint(patient["earliest_admission"],
                                         patient["latest_admission"])
                    mutated_schedule[patient["patient_id"]] = (ward_id, day)
                else:
                    mutated_schedule[patient["patient_id"]] = None
        return mutated_schedule

    def run(self):
        """
        Executes the Genetic Algorithm.
        """
        best_schedule = None
        best_fitness = float('-inf')

        for generation in range(self.max_generations):
            # 1. Evaluate fitness
            fitness_values = [self.fitness_function(schedule)
                              for schedule in self.population]
            # for value in fitness_values:
            #     print(f"    Fitness values for generation {generation + 1} = {value} ")

            # 2. Update best solution
            best_index = max(range(len(self.population)),
                              key=lambda i: fitness_values[i])
            if fitness_values[best_index] > best_fitness:
                best_fitness = fitness_values[best_index]
                best_schedule = self.population[best_index]

            print(f"Generation {generation + 1}: Best Fitness = {best_fitness}")

            # 3. Selection
            parents = self.selection(self.population, fitness_values)

            # 4. Crossover and Mutation
            new_population = []
            while len(new_population) < self.population_size:
                parent1 = random.choice(parents)
                parent2 = random.choice(parents)
                if random.random() < self.crossover_rate:
                    offspring1, offspring2 = self.crossover(parent1, parent2)
                    new_population.append(self.mutate(offspring1))
                    new_population.append(self.mutate(offspring2))
                else:
                    new_population.append(self.mutate(parent1))
                    new_population.append(self.mutate(parent2))

            # 5. Replace population
            self.population = new_population[:self.population_size]

        print("\n---Final Results---")
        print("Best Fitness:", best_fitness)
        print("Best Schedule:", best_schedule)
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

def print_validation_results(is_valid, validation_report):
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

# 4. Example Usage
if __name__ == "__main__":
    # Load data using the parser
    data = read_dat_file()

    if data:
        # Create and run the GA
        ga = HospitalSchedulerGA(data)
        best_schedule = ga.run()
        
        # Validate the final schedule
        is_valid, validation_report = validate_schedule(best_schedule, data)
        print_validation_results(data, is_valid, validation_report)