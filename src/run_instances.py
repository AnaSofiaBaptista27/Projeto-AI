#!/usr/bin/env python3
"""
Script para executar o benchmark dos algoritmos de otimização hospitalar.
Permite selecionar quais algoritmos testar e quais instâncias utilizar.
"""
import os
import sys
import argparse
import time
from datetime import datetime

# Verifica se o módulo benchmark está disponível
try:
    from run_benchmark import run_benchmark, generate_comparative_report
except ImportError:
    print("Erro: O módulo benchmark não foi encontrado.")
    print("Verifique se o arquivo benchmark.py está no diretório atual.")
    sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description='Executa benchmark de algoritmos de otimização hospitalar')
    
    # Argumentos para configuração do benchmark
    parser.add_argument('--instances', type=str, default="../instances/s*m*.dat",
                      help='Padrão glob para arquivos de instância (default: ../instances/s*m*.dat)')
    parser.add_argument('--runs', type=int, default=5,
                      help='Número de execuções por algoritmo por instância (default: 5)')
    parser.add_argument('--output', type=str, default="results",
                      help='Diretório para salvar resultados (default: results)')
    parser.add_argument('--algorithms', type=str, default="all",
                      help='Lista de algoritmos a testar, separados por vírgula. Opções: hill_climbing, simulated_annealing, tabu_search, genetic_algorithm, all')
    parser.add_argument('--seeds', type=str, default="10,20,30",
                      help='Seeds a utilizar, separadas por vírgula (default: 10,20,30)')
    parser.add_argument('--min-specs', type=str, default="1,2,3",
                      help='Número de especializações menores a considerar, separadas por vírgula (default: 1,2,3)')
    
    args = parser.parse_args()
    
    # Processar argumentos
    if args.algorithms.lower() == "all":
        algorithms = ["hill_climbing", "simulated_annealing", "tabu_search", "genetic_algorithm"]
    else:
        algorithms = [alg.strip() for alg in args.algorithms.split(",")]
        
        # Verificar algoritmos válidos
        valid_algs = ["hill_climbing", "simulated_annealing", "tabu_search", "genetic_algorithm"]
        for alg in algorithms:
            if alg not in valid_algs:
                print(f"Erro: Algoritmo desconhecido '{alg}'. Opções válidas: {', '.join(valid_algs)}")
                sys.exit(1)
    
    # Processar seeds e especializações menores
    seeds = [s.strip() for s in args.seeds.split(",")]
    min_specs = [m.strip() for m in args.min_specs.split(",")]
    
    # Gerar padrão de instâncias específico se foram fornecidos seeds e min_specs
    if seeds and min_specs and args.instances == "../instances/s*m*.dat":
        instance_patterns = []
        for seed in seeds:
            for m in min_specs:
                instance_patterns.append(f"../instances/s{seed}m{m}.dat")
    else:
        instance_patterns = [args.instances]
    
    # Criar diretório de resultados
    if not os.path.exists(args.output):
        os.makedirs(args.output)
    
    # Registrar início do benchmark
    start_time = time.time()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"=== Benchmark iniciado em {timestamp} ===")
    print(f"Algoritmos: {', '.join(algorithms)}")
    print(f"Instâncias: {', '.join(instance_patterns)}")
    print(f"Execuções por algoritmo: {args.runs}")
    print(f"Diretório de resultados: {args.output}")
    print("=" * 50)
    
    # Executar benchmark para cada padrão de instância
    all_results_files = []
    
    for pattern in instance_patterns:
        print(f"\nProcessando instâncias com padrão: {pattern}")
        results_file, detailed_file = run_benchmark(
            instance_pattern=pattern,
            num_runs=args.runs,
            output_dir=args.output
        )
        all_results_files.append(results_file)
    
    # Gerar relatório comparativo para cada arquivo de resultados
    for results_file in all_results_files:
        generate_comparative_report(results_file, args.output)
    
    # Registrar fim do benchmark
    end_time = time.time()
    elapsed = end_time - start_time
    hours, remainder = divmod(elapsed, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    print("\n" + "=" * 50)
    print(f"Benchmark concluído em {int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}")
    print(f"Todos os resultados salvos em: {args.output}")
    print("=" * 50)

if __name__ == "__main__":
    main()