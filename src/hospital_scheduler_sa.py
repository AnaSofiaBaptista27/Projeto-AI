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



def get_available_wards(data, patient):
    """
    Retorna uma lista de enfermarias compatíveis com a especialização do paciente.
    """
    compatible_wards = []
    for ward in data["ward_details"]:
        if (patient["specialisation"] == ward["major_specialisation"] or
            patient["specialisation"] in ward["minor_specialisations"]):
            compatible_wards.append(ward)
    return compatible_wards

def initialize_valid_schedule(data):
    """
    Inicializa um agendamento válido garantindo que os pacientes sejam alocados em enfermarias
    compatíveis e sem exceder a capacidade de camas, priorizando aqueles que precisam entrar mais cedo.
    """
    schedule = {}
    ward_occupancy = {ward["ward_id"]: [0] * data["days"] for ward in data["ward_details"]}
    
    patients = sorted(data["patients"], key=lambda p: p["earliest_admission"])  # Ordena os pacientes por data de admissão
    
    for patient in patients:
        valid_allocations = []
        compatible_wards = get_available_wards(data, patient)
        
        for ward in compatible_wards:
            for day in range(patient["earliest_admission"], patient["latest_admission"] + 1):
                if all(ward_occupancy[ward["ward_id"]][d] < ward["bed_capacity"] for d in range(day, min(day + patient["length_of_stay"], data["days"]))):
                    valid_allocations.append((ward["ward_id"], day))
        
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
    Avalia a qualidade de um agendamento com base em três critérios:
    1. Número de pacientes atendidos
    2. Custo operacional (atraso na admissão)
    3. Desbalanceamento de carga de trabalho entre enfermarias
    """
    attended_patients = sum(1 for assignment in schedule.values() if assignment is not None)
    operational_cost = calculate_operational_cost(data, schedule)
    workload_imbalance = calculate_workload_imbalance(data, schedule)
    
    # Combinação dos critérios com pesos ajustáveis
    weight_attended = 1.0
    weight_operational_cost = -0.5  # Penaliza custos operacionais
    weight_workload_imbalance = -0.5  # Penaliza desbalanceamento
    
    fitness = (weight_attended * attended_patients +
               weight_operational_cost * operational_cost +
               weight_workload_imbalance * workload_imbalance)
    return fitness

def calculate_operational_cost(data, schedule):
    """
    Calcula o custo operacional com base no atraso de admissão dos pacientes.
    """
    total_delay = sum(
        max(0, assignment[1] - patient["earliest_admission"])
        for patient in data["patients"]
        if (assignment := schedule.get(patient["patient_id"]))
    )
    return total_delay

def calculate_workload_imbalance(data, schedule):
    """
    Mede o desbalanceamento da carga de trabalho entre os dias de internamento.
    """
    daily_counts = [0] * data["days"]
    for assignment in schedule.values():
        if assignment:
            daily_counts[assignment[1] - 1] += 1
    mean_count = sum(daily_counts) / data["days"]
    return sum((count - mean_count) ** 2 for count in daily_counts) / data["days"]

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
        
        if temperature < 1:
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
                print("Solução inicial gerada com sucesso.")
                print(f"Custo final da solução inicial: {best_fitness:.4f}")

        elif escolha == "2":
            data = read_dat_file()
            if data:
                initial_temperature = 1000
                cooling_rate = 0.995
                iterations = 10000
                best_schedule = simulated_annealing(data, initial_temperature, cooling_rate, iterations)
                print("Simulated Annealing concluído.")

        elif escolha == "3":
            data = read_dat_file()
            if data:
                initial_schedule = initialize_valid_schedule(data)
                best_schedule = hill_climbing(data, initial_schedule)
                print("Hill Climbing concluído.")

        elif escolha == "4":
            print("Saindo...")
            break
        else:
            print("Opção inválida. Tente novamente.")

if __name__ == "__main__":
    main()