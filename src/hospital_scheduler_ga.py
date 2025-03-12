import random

def read_dat_file():
    """
    Reads data from a .dat file based on user input for seed and 
    minor specializations.
    """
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

class HospitalSchedulerGA:
    def __init__(self, data,
                 population_size=100, mutation_rate=0.1,
                 crossover_rate=0.8, max_generations=100):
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
        """
        Returns a list of ward IDs that can admit the patient based on
        specialization requirements.
        """
        available_wards = []
        for ward in self.data["ward_details"]:
            if ward["major_specialisation"] == patient["specialisation"] or \
               patient["specialisation"] in ward["minor_specialisations"]:
                available_wards.append(ward["ward_id"])
        return available_wards

    def fitness_function(self, schedule):
        """
        Evaluates the fitness of a schedule based on the objectives.
        """
        attended_patients = 0
        operational_cost = 0
        workload_imbalance = 0

        # 1. Calculate attended patients
        for patient_id, assignment in schedule.items():
            if assignment is not None:
                attended_patients += 1

        # 2. Calculate Operational Cost
        operational_cost = self.calculate_operational_cost(schedule)

        # 3. Calculate Workload Imbalance
        workload_imbalance = self.calculate_workload_imbalance(schedule)

        # Combine objectives (example: weighted sum)
        # You'll need to tune these weights
        weight_attended = 1.0
        weight_operational_cost = -0.5  # Negative because we want to minimize
        weight_workload_imbalance = -0.5  # Negative because we want to minimize

        fitness = (weight_attended * attended_patients +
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
        Calculates a simplified workload imbalance.
        This can be improved by considering workload per ward.
        """
        # This is a placeholder. A more sophisticated calculation
        # would measure the variance of workload across wards and days.
        # For simplicity, we'll use the variance of patients per day.
        daily_counts = [0] * self.data["days"]
        for assignment in schedule.values():
            if assignment:
                day = assignment[1]
                daily_counts[day - 1] += 1

        mean_count = sum(daily_counts) / self.data["days"]
        variance = sum([(count - mean_count) ** 2 for count in daily_counts]) / self.data["days"]
        return variance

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

# 4. Example Usage
if __name__ == "__main__":
    # Load data using the parser
    data = read_dat_file()

    if data:
        # Create and run the GA
        ga = HospitalSchedulerGA(data)
        best_schedule = ga.run()