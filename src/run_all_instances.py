import os
import time
import pandas as pd
from hospital_scheduler_ga import HospitalSchedulerGA

def load_data_from_file(filename):
    """
    Carrega dados diretamente de um arquivo .dat sem interação do usuário.
    """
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
        print(f"Erro: Arquivo '{filename}' não encontrado.")
        return None
    except Exception as e:
        print(f"Ocorreu um erro ao processar '{filename}': {e}")
        return None

def run_ga_for_instance(filename, output_dir="results"):
    """
    Executa o algoritmo genético para um arquivo de instância específico.
    """
    print(f"\n===== Processando {filename} =====")
    
    # Carrega os dados do arquivo
    data = load_data_from_file(filename)
    
    if not data:
        return None
    
    # Registra o tempo de início
    start_time = time.time()
    
    # Cria e executa o algoritmo genético
    ga = HospitalSchedulerGA(data)
    best_schedule = ga.run()
    
    # Calcula o tempo total
    execution_time = time.time() - start_time
    
    # Calcula métricas da melhor solução
    attended_patients = sum(1 for assignment in best_schedule.values() if assignment is not None)
    operational_cost = ga.calculate_operational_cost(best_schedule)
    workload_imbalance = ga.calculate_workload_imbalance(best_schedule)
    
    # Cria o diretório de resultados se não existir
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Nome do arquivo de saída
    base_name = os.path.basename(filename).replace(".dat", "")
    output_file = f"{output_dir}/{base_name}_solution.txt"
    
    # Salva os resultados em um arquivo
    with open(output_file, "w") as f:
        f.write(f"Instância: {filename}\n")
        f.write(f"Tempo de execução: {execution_time:.2f} segundos\n")
        f.write(f"Pacientes atendidos: {attended_patients}/{data['patient_number']}\n")
        f.write(f"Custo operacional: {operational_cost}\n")
        f.write(f"Desequilíbrio de carga de trabalho: {workload_imbalance}\n\n")
        f.write("Agendamento:\n")
        for patient_id, assignment in best_schedule.items():
            if assignment:
                ward_id, day = assignment
                f.write(f"Paciente {patient_id}: Ala {ward_id}, Dia {day}\n")
            else:
                f.write(f"Paciente {patient_id}: Não agendado\n")
    
    print(f"Resultados salvos em {output_file}")
    
    return {
        "filename": filename,
        "execution_time": execution_time,
        "attended_patients": attended_patients,
        "total_patients": data["patient_number"],
        "attendance_rate": attended_patients / data["patient_number"],
        "operational_cost": operational_cost,
        "workload_imbalance": workload_imbalance
    }

def main():
    """
    Função principal que executa o GA para todas as instâncias no padrão sXmY.
    """
    instances_dir = "../instances"
    results_dir = "results"
    results_summary = []
    
    # Verifica se o diretório de instâncias existe
    if not os.path.exists(instances_dir):
        print(f"Erro: Diretório '{instances_dir}' não encontrado.")
        return
    
    # Executa para cada combinação de X (0-249) e Y (0-3)
    for x in range(50):  # 0 a 249
        for y in range(4):  # 0 a 3
            filename = f"{instances_dir}/s{x}m{y}.dat"
            if os.path.exists(filename):
                result = run_ga_for_instance(filename, results_dir)
                if result:
                    results_summary.append(result)
            else:
                print(f"Arquivo {filename} não encontrado, pulando.")
    
    # Salva o resumo dos resultados em CSV
    if results_summary:
        df = pd.DataFrame(results_summary)
        summary_file = f"{results_dir}/resultados_resumidos.csv"
        df.to_csv(summary_file, index=False)
        print(f"\nResumo de todos os resultados salvo em {summary_file}")
        
        # Imprime estatísticas gerais
        print("\n===== Estatísticas Gerais =====")
        print(f"Total de instâncias processadas: {len(results_summary)}")
        print(f"Tempo médio de execução: {df['execution_time'].mean():.2f} segundos")
        print(f"Taxa média de atendimento: {df['attendance_rate'].mean() * 100:.2f}%")
        print(f"Custo operacional médio: {df['operational_cost'].mean():.2f}")
        print(f"Desequilíbrio médio de carga: {df['workload_imbalance'].mean():.2f}")

if __name__ == "__main__":
    main()