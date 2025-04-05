#!/usr/bin/env python3
"""
Script para benchmark dos algoritmos de otimização do hospital scheduler.
Executa os algoritmos múltiplas vezes em diferentes instâncias e salva os resultados em CSV.
"""
import os
import time
import csv
import random
import statistics
from datetime import datetime
import sys
import json

# Importar módulos necessários
sys.path.append('src')  # Adiciona o diretório src ao path
from algorithms import hill_climbing, simulated_annealing, tabu_search, genetic_algorithm, validate_schedule
from data_utils import read_dat_file_from_path
from evaluation import fitness_function  # Assumindo que este módulo existe

def run_benchmark(instance_pattern, num_runs=10, output_dir="results"):
    """
    Executa o benchmark dos algoritmos em múltiplas instâncias.
    
    Args:
        instance_pattern: Padrão para glob das instâncias (ex: "../instances/s*m*.dat")
        num_runs: Número de execuções por algoritmo por instância
        output_dir: Diretório para salvar os resultados
    """
    # Criar diretório de resultados se não existir
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Timestamp para o nome do arquivo
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Preparar arquivo CSV para resultados gerais
    results_filename = f"{output_dir}/benchmark_results_{timestamp}.csv"
    detailed_results_filename = f"{output_dir}/benchmark_detailed_{timestamp}.csv"
    
    # Cabeçalhos dos arquivos CSV
    results_headers = [
        "instance", "algorithm", "avg_fitness", "max_fitness", "min_fitness", "std_dev_fitness",
        "avg_time", "avg_iterations", "avg_valid_percentage", "success_rate"
    ]
    
    detailed_headers = [
        "instance", "algorithm", "run", "fitness", "time", "iterations", 
        "valid_percentage", "is_valid", "bed_violations", "workload_violations","data_violations", "specialization_violations"
    ]
    
    # Escrever cabeçalhos nos arquivos CSV
    with open(results_filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(results_headers)
    
    with open(detailed_results_filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(detailed_headers)
    
    # Listar instâncias disponíveis (com glob)
    import glob
    instance_files = glob.glob(instance_pattern)
    
    if not instance_files:
        print(f"Nenhuma instância encontrada com o padrão: {instance_pattern}")
        return
    
    print(f"Encontradas {len(instance_files)} instâncias.")
    
    # Configurações dos algoritmos
    algorithm_configs = {
        "hill_climbing": {
            "function": hill_climbing,
            "params": {"max_iterations": 1000, "max_stagnation": 100, "num_neighbors": 10}
        },
        "simulated_annealing": {
            "function": simulated_annealing,
            "params": {"initial_temperature": 1000, "cooling_rate": 0.95, "iterations": 1000}
        },
        "tabu_search": {
            "function": tabu_search,
            "params": {"max_iterations": 1000, "tabu_tenure": 20, "num_neighbors": 15}
        },
        "genetic_algorithm": {
            "function": genetic_algorithm,
            "params": {"population_size": 100, "mutation_rate": 0.1, "crossover_rate": 0.8, "max_generations": 300}
        }
    }
    
    # Iterar sobre cada instância
    for instance_file in instance_files:
        instance_name = os.path.basename(instance_file)
        print(f"\nProcessando instância: {instance_name}")
        
        # Carregar dados da instância
        data = read_dat_file_from_path(instance_file)
        if not data:
            print(f"Erro ao carregar a instância {instance_name}. Pulando.")
            continue
        
        # Iterar sobre cada algoritmo
        for alg_name, alg_config in algorithm_configs.items():
            print(f"\nExecutando {alg_name} na instância {instance_name}...")
            
            # Dados para computar estatísticas
            fitness_values = []
            time_values = []
            iteration_values = []
            valid_percentages = []
            success_count = 0
            detailed_results = []
            
            # Executar cada algoritmo num_runs vezes
            for run in range(1, num_runs + 1):
                print(f"  Execução {run}/{num_runs}...")
                
                # Configurar seed aleatório para reprodutibilidade dentro de cada execução
                random.seed(data["seed"] + run)
                
                # Medir tempo de execução
                start_time = time.time()
                
                # Executar algoritmo com contagem de iterações
                if alg_name in ["hill_climbing", "tabu_search"]:
                    best_schedule, best_fitness = alg_config["function"](data, **alg_config["params"])
                    iterations = alg_config["params"]["max_iterations"]  # Aproximação
                elif alg_name == "simulated_annealing":
                    best_schedule = alg_config["function"](data, **alg_config["params"])
                    best_fitness = fitness_function(data, best_schedule)
                    iterations = alg_config["params"]["iterations"]
                else:  # genetic_algorithm
                    best_fitness, best_schedule = alg_config["function"](data, **alg_config["params"])
                    iterations = alg_config["params"]["max_generations"]
                
                # Calcular tempo de execução
                execution_time = time.time() - start_time
                
                # Validar solução
                is_valid, validation_report = validate_schedule(best_schedule, data)
                
                # Calcular estatísticas de validação
                total_violations = len(validation_report["bed_capacity_violated"]) + len(validation_report["workload_capacity_violated"])
                total_patients = len(data["patients"])
                total_days = data["days"]
                total_wards = len(data["ward_details"])
                
                # Estimativa de porcentagem válida (baseada em violações vs total de alocações possíveis)
                total_possible_violations = total_wards * total_days * 2  # Leitos e workload para cada dia em cada ala
                valid_percentage = 100 * (1 - (total_violations / total_possible_violations))
                
                # Incrementar contador de sucesso se solução for válida
                if is_valid:
                    success_count += 1
                
                # Salvar resultados detalhados
                detailed_result = [
                    instance_name, alg_name, run, best_fitness, execution_time, iterations,
                    valid_percentage, is_valid, len(validation_report["bed_capacity_violated"]),
                    len(validation_report["workload_capacity_violated"]),
                    len(validation_report.get("data_violated", [])),
                    len(validation_report.get("specialization_violated", []))
                ]
                detailed_results.append(detailed_result)
                
                # Acumular valores para estatísticas
                fitness_values.append(best_fitness)
                time_values.append(execution_time)
                iteration_values.append(iterations)
                valid_percentages.append(valid_percentage)
            
            # Escrever resultados detalhados no CSV
            with open(detailed_results_filename, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(detailed_results)
            
            # Calcular estatísticas
            avg_fitness = statistics.mean(fitness_values)
            max_fitness = max(fitness_values)
            min_fitness = min(fitness_values)
            std_dev_fitness = statistics.stdev(fitness_values) if len(fitness_values) > 1 else 0
            avg_time = statistics.mean(time_values)
            avg_iterations = statistics.mean(iteration_values)
            avg_valid_percentage = statistics.mean(valid_percentages)
            success_rate = (success_count / num_runs) * 100
            
            # Salvar resultados agregados
            result_row = [
                instance_name, alg_name, avg_fitness, max_fitness, min_fitness, std_dev_fitness,
                avg_time, avg_iterations, avg_valid_percentage, success_rate
            ]
            
            with open(results_filename, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(result_row)
            
            # Imprimir resumo
            print(f"  Resultados para {alg_name}:")
            print(f"    Fitness médio: {avg_fitness:.4f} (min: {min_fitness:.4f}, max: {max_fitness:.4f})")
            print(f"    Tempo médio: {avg_time:.2f} segundos")
            print(f"    Taxa de sucesso: {success_rate:.1f}%")
    
    print(f"\nBenchmark concluído! Resultados salvos em:")
    print(f"  - {results_filename}")
    print(f"  - {detailed_results_filename}")
    
    return results_filename, detailed_results_filename

def generate_comparative_report(results_file, output_dir="results"):
    """
    Gera um relatório comparativo entre os algoritmos baseado nos resultados do benchmark.
    """
    # Ler resultados do CSV
    algorithm_data = {}
    instances = set()
    
    with open(results_file, 'r', newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            alg_name = row["algorithm"]
            instance = row["instance"]
            instances.add(instance)
            
            if alg_name not in algorithm_data:
                algorithm_data[alg_name] = []
            
            algorithm_data[alg_name].append({
                "instance": instance,
                "avg_fitness": float(row["avg_fitness"]),
                "max_fitness": float(row["max_fitness"]),
                "avg_time": float(row["avg_time"]),
                "success_rate": float(row["success_rate"]),
                "avg_valid_percentage": float(row["avg_valid_percentage"])
            })
    
    # Criar arquivo de relatório comparativo
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = f"{output_dir}/comparative_report_{timestamp}.csv"
    
    # Definir métricas para comparação
    metrics = ["avg_fitness", "max_fitness", "avg_time", "success_rate", "avg_valid_percentage"]
    metric_names = {
        "avg_fitness": "Fitness Médio",
        "max_fitness": "Fitness Máximo", 
        "avg_time": "Tempo Médio (s)",
        "success_rate": "Taxa de Sucesso (%)",
        "avg_valid_percentage": "Validade Média (%)"
    }
    
    # Escrever relatório comparativo
    with open(report_file, 'w', newline='') as f:
        writer = csv.writer(f)
        
        # Cabeçalho
        header = ["Instância", "Métrica"] + list(algorithm_data.keys()) + ["Melhor Algoritmo"]
        writer.writerow(header)
        
        # Para cada instância, comparar métricas entre algoritmos
        for instance in sorted(instances):
            for metric in metrics:
                row = [instance, metric_names[metric]]
                
                # Coletar valores para esta métrica de cada algoritmo
                values = {}
                for alg_name in algorithm_data:
                    instance_data = next((item for item in algorithm_data[alg_name] if item["instance"] == instance), None)
                    if instance_data:
                        values[alg_name] = instance_data[metric]
                        row.append(f"{instance_data[metric]:.4f}" if "fitness" in metric else f"{instance_data[metric]:.2f}")
                    else:
                        row.append("N/A")
                
                # Determinar o melhor algoritmo para esta métrica
                if values:
                    if metric in ["avg_fitness", "max_fitness", "success_rate", "avg_valid_percentage"]:
                        best_alg = max(values, key=values.get)
                    else:  # Para tempo, menor é melhor
                        best_alg = min(values, key=values.get)
                    row.append(best_alg)
                else:
                    row.append("N/A")
                
                writer.writerow(row)
            
            # Linha em branco entre instâncias
            writer.writerow([])
    
    print(f"Relatório comparativo gerado: {report_file}")
    return report_file

def analyze_workload_distribution(detailed_results_file, output_dir="results"):
    """
    Analisa a distribuição de carga de trabalho nas melhores soluções.
    """
    # TODO: Implementar análise de workload se necessário
    pass

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Benchmark de algoritmos de otimização hospitalar')
    parser.add_argument('--instances', type=str, default="../instances/s*m*.dat",
                        help='Padrão glob para arquivos de instância')
    parser.add_argument('--runs', type=int, default=5,
                        help='Número de execuções por algoritmo por instância')
    parser.add_argument('--output', type=str, default="results",
                        help='Diretório para salvar resultados')
    
    args = parser.parse_args()
    
    # Executar benchmark
    results_file, detailed_file = run_benchmark(
        instance_pattern=args.instances,
        num_runs=args.runs,
        output_dir=args.output
    )
    
    # Gerar relatório comparativo
    generate_comparative_report(results_file, args.output)