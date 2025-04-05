"""
Módulo com interface gráfica para o hospital scheduler.
"""
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext
import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import sys
from io import StringIO
import threading
import time

from data_utils import read_dat_file_from_path
from algorithms import initialize_valid_schedule, hill_climbing, simulated_annealing, tabu_search, genetic_algorithm
from evaluation import fitness_function, validate_schedule
from visualization import print_validation_results, display_schedule

class RedirectText:
    """Class to redirect stdout to a text widget"""
    def __init__(self, text_widget):
        self.text_widget = text_widget
        self.buffer = StringIO()
        
    def write(self, string):
        self.buffer.write(string)
        self.text_widget.configure(state="normal")
        self.text_widget.insert(tk.END, string)
        self.text_widget.see(tk.END)
        self.text_widget.configure(state="disabled")
        
    def flush(self):
        pass

class HospitalSchedulerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Hospital Scheduler")
        self.root.geometry("1200x800")
        
        self.data = None
        self.current_schedule = None
        self.best_fitness = None
        self.validation_report = None
        
        # Set up the main frame
        self.main_frame = ttk.Frame(root)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Create frames for different sections
        self.create_file_selection_frame()
        self.create_algorithm_selection_frame()
        self.create_output_frame()
        self.create_graph_frame()
        
        # Status bar
        self.status_bar = ttk.Label(root, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # History of runs (algorithm, fitness, valid?)
        self.run_history = []

    def create_file_selection_frame(self):
        file_frame = ttk.LabelFrame(self.main_frame, text="Instance Selection")
        file_frame.grid(row=0, column=0, padx=5, pady=5, sticky="nw")
        
        ttk.Button(file_frame, text="Browse Instance File", command=self.browse_instance_file).pack(pady=5, padx=10, fill=tk.X)
        
        self.file_label = ttk.Label(file_frame, text="No file selected", wraplength=250)
        self.file_label.pack(pady=5, padx=10, fill=tk.X)
        
        # Instance info section
        instance_info_frame = ttk.LabelFrame(file_frame, text="Instance Information")
        instance_info_frame.pack(pady=10, padx=10, fill=tk.X)
        
        self.instance_info = scrolledtext.ScrolledText(instance_info_frame, width=30, height=10, wrap=tk.WORD, state="disabled")
        self.instance_info.pack(pady=5, padx=5, fill=tk.BOTH, expand=True)

    def create_algorithm_selection_frame(self):
        algo_frame = ttk.LabelFrame(self.main_frame, text="Algorithm Selection")
        algo_frame.grid(row=1, column=0, padx=5, pady=5, sticky="nw")
        
        # Algorithm options
        self.algo_var = tk.StringVar(value="hill_climbing")
        
        ttk.Radiobutton(algo_frame, text="Hill Climbing", variable=self.algo_var, value="hill_climbing").pack(anchor=tk.W, pady=2, padx=10)
        ttk.Radiobutton(algo_frame, text="Simulated Annealing", variable=self.algo_var, value="simulated_annealing").pack(anchor=tk.W, pady=2, padx=10)
        ttk.Radiobutton(algo_frame, text="Tabu Search", variable=self.algo_var, value="tabu_search").pack(anchor=tk.W, pady=2, padx=10)
        ttk.Radiobutton(algo_frame, text="Genetic Algorithm", variable=self.algo_var, value="genetic_algorithm").pack(anchor=tk.W, pady=2, padx=10)
        ttk.Radiobutton(algo_frame, text="Initial Solution", variable=self.algo_var, value="initial_solution").pack(anchor=tk.W, pady=2, padx=10)
        
        # Parameters frame - we will populate this based on the algorithm selected
        self.params_frame = ttk.LabelFrame(algo_frame, text="Algorithm Parameters")
        self.params_frame.pack(pady=10, padx=10, fill=tk.X)
        
        # Default parameters for algorithms
        self.create_hill_climbing_params()
        
        # Run button
        ttk.Button(algo_frame, text="Run Algorithm", command=self.run_algorithm).pack(pady=10, padx=10, fill=tk.X)

    
    def create_ga_params(self):
        # Clear the frame first
        for widget in self.params_frame.winfo_children():
            widget.destroy()
            
        # Genetic Algorithm parameters
        ttk.Label(self.params_frame, text="Population Size:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.ga_pop_size = ttk.Entry(self.params_frame, width=10)
        self.ga_pop_size.insert(0, "100")
        self.ga_pop_size.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Iterations:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.ga_generations = ttk.Entry(self.params_frame, width=10)
        self.ga_generations.insert(0, "300")
        self.ga_generations.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Mutation Rate:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.ga_mutation = ttk.Entry(self.params_frame, width=10)
        self.ga_mutation.insert(0, "0.1")
        self.ga_mutation.grid(row=2, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Crossover Rate:").grid(row=3, column=0, padx=5, pady=2, sticky=tk.W)
        self.ga_crossover = ttk.Entry(self.params_frame, width=10)
        self.ga_crossover.insert(0, "0.8")
        self.ga_crossover.grid(row=3, column=1, padx=5, pady=2)

    def create_output_frame(self):
        output_frame = ttk.LabelFrame(self.main_frame, text="Output")
        output_frame.grid(row=0, column=1, rowspan=2, padx=5, pady=5, sticky="nsew")
        
        # Make this frame expandable
        self.main_frame.columnconfigure(1, weight=1)
        self.main_frame.rowconfigure(0, weight=1)
        
        # Output text widget
        self.output_text = scrolledtext.ScrolledText(output_frame, wrap=tk.WORD, width=70, height=30)
        self.output_text.pack(pady=5, padx=5, fill=tk.BOTH, expand=True)
        
        # Redirect stdout to this text widget
        self.stdout_redirector = RedirectText(self.output_text)
        sys.stdout = self.stdout_redirector

    def create_graph_frame(self):
        graph_frame = ttk.LabelFrame(self.main_frame, text="Analysis")
        graph_frame.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky="nsew")
        
        # Make this frame expandable
        self.main_frame.rowconfigure(2, weight=1)
        
        # Graph options
        ttk.Button(graph_frame, text="Generate Fitness Comparison Graph", 
                  command=lambda: self.generate_graph("fitness")).pack(side=tk.LEFT, padx=5, pady=5)
        
        ttk.Button(graph_frame, text="Generate Patient Distribution Graph", 
                  command=lambda: self.generate_graph("patients")).pack(side=tk.LEFT, padx=5, pady=5)
        
        # Area for graph
        self.graph_area = ttk.Frame(graph_frame)
        self.graph_area.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=5, pady=5)

    def create_hill_climbing_params(self):
        # Clear the frame first
        for widget in self.params_frame.winfo_children():
            widget.destroy()
            
        # Hill Climbing parameters
        ttk.Label(self.params_frame, text="Max Iterations:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.hc_max_iter = ttk.Entry(self.params_frame, width=10)
        self.hc_max_iter.insert(0, "1000")
        self.hc_max_iter.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Max Stagnation:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.hc_max_stag = ttk.Entry(self.params_frame, width=10)
        self.hc_max_stag.insert(0, "100")
        self.hc_max_stag.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Neighbors:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.hc_neighbors = ttk.Entry(self.params_frame, width=10)
        self.hc_neighbors.insert(0, "10")
        self.hc_neighbors.grid(row=2, column=1, padx=5, pady=2)

    def create_sa_params(self):
        # Clear the frame first
        for widget in self.params_frame.winfo_children():
            widget.destroy()
            
        # Simulated Annealing parameters
        ttk.Label(self.params_frame, text="Initial Temperature:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.sa_init_temp = ttk.Entry(self.params_frame, width=10)
        self.sa_init_temp.insert(0, "1000")
        self.sa_init_temp.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Cooling Rate:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.sa_cooling = ttk.Entry(self.params_frame, width=10)
        self.sa_cooling.insert(0, "0.995")
        self.sa_cooling.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Iterations:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.sa_iter = ttk.Entry(self.params_frame, width=10)
        self.sa_iter.insert(0, "1000")
        self.sa_iter.grid(row=2, column=1, padx=5, pady=2)

    def create_tabu_params(self):
        # Clear the frame first
        for widget in self.params_frame.winfo_children():
            widget.destroy()
            
        # Tabu Search parameters
        ttk.Label(self.params_frame, text="Max Iterations:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.ts_max_iter = ttk.Entry(self.params_frame, width=10)
        self.ts_max_iter.insert(0, "1000")
        self.ts_max_iter.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Tabu Tenure:").grid(row=1, column=0, padx=5, pady=2, sticky=tk.W)
        self.ts_tenure = ttk.Entry(self.params_frame, width=10)
        self.ts_tenure.insert(0, "20")
        self.ts_tenure.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Label(self.params_frame, text="Neighbors:").grid(row=2, column=0, padx=5, pady=2, sticky=tk.W)
        self.ts_neighbors = ttk.Entry(self.params_frame, width=10)
        self.ts_neighbors.insert(0, "15")
        self.ts_neighbors.grid(row=2, column=1, padx=5, pady=2)

    def create_initial_solution_params(self):
        # Clear the frame first
        for widget in self.params_frame.winfo_children():
            widget.destroy()
        
        # No parameters needed for initial solution
        ttk.Label(self.params_frame, text="No parameters needed").pack(pady=10, padx=10)

    def browse_instance_file(self):
        # Start in the instances directory
        start_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "instances"))
        filename = filedialog.askopenfilename(
            initialdir=start_dir,
            title="Select Instance File",
            filetypes=(("DAT files", "*.dat"), ("All files", "*.*"))
        )
        
        if filename:
            self.file_label.config(text=os.path.basename(filename))
            self.load_instance_file(filename)

    def load_instance_file(self, filename):
        self.data = read_dat_file_from_path(filename)
        if self.data:
            # Update instance info
            self.instance_info.configure(state="normal")
            self.instance_info.delete(1.0, tk.END)
            self.instance_info.insert(tk.END, f"Seed: {self.data['seed']}\n")
            self.instance_info.insert(tk.END, f"Days: {self.data['days']}\n")
            self.instance_info.insert(tk.END, f"Wards: {self.data['wards']}\n")
            self.instance_info.insert(tk.END, f"Patients: {self.data['patient_number']}\n")
            self.instance_info.insert(tk.END, f"Specialisms: {self.data['specialism_number']}\n")
            
            # Show some bed capacity stats
            total_beds = sum(ward["bed_capacity"] for ward in self.data["ward_details"])
            self.instance_info.insert(tk.END, f"Total bed capacity: {total_beds}\n")
            
            # Show some patient stats
            total_los = sum(patient["length_of_stay"] for patient in self.data["patients"])
            avg_los = total_los / len(self.data["patients"])
            self.instance_info.insert(tk.END, f"Avg. length of stay: {avg_los:.2f}\n")
            
            self.instance_info.configure(state="disabled")
            self.status_bar.config(text=f"Loaded instance: {os.path.basename(filename)}")
        else:
            self.status_bar.config(text="Failed to load instance")

    def run_algorithm(self):
        if not self.data:
            self.status_bar.config(text="Please select an instance file first")
            return
            
        # Clear output
        self.output_text.configure(state="normal")
        self.output_text.delete(1.0, tk.END)
        self.output_text.configure(state="disabled")
        
        # Reset the stdout redirector buffer to clear previous outputs
        self.stdout_redirector.buffer = StringIO()
        
        # Clear run history from previous algorithms to ensure independent execution
        self.run_history = []
        
        # Clear any existing graphs
        for widget in self.graph_area.winfo_children():
            widget.destroy()
        
        # Get selected algorithm
        algorithm = self.algo_var.get()
        
        # Create a progress window
        progress_window = tk.Toplevel(self.root)
        progress_window.title("Running Algorithm")
        progress_window.geometry("300x100")
        
        ttk.Label(progress_window, text=f"Running {algorithm}...").pack(pady=10)
        
        progress_bar = ttk.Progressbar(progress_window, orient=tk.HORIZONTAL, length=250, mode='indeterminate')
        progress_bar.pack(pady=10, padx=10)
        progress_bar.start(10)
        
        # Set status
        self.status_bar.config(text=f"Running {algorithm}...")
        
        # Run the algorithm in a separate thread to avoid GUI freezing
        thread = threading.Thread(target=self._run_algorithm_thread, args=(algorithm, progress_window))
        thread.daemon = True
        thread.start()

    def _run_algorithm_thread(self, algorithm, progress_window):
        try:
            if algorithm == "initial_solution":
                schedule = initialize_valid_schedule(self.data)
                best_fitness = fitness_function(self.data, schedule)
                
                # Save results
                self.current_schedule = schedule
                self.best_fitness = best_fitness
                is_valid, validation_report = validate_schedule(schedule, self.data)
                self.validation_report = validation_report
                
                # Display results (happens in background thread, not GUI)
                display_schedule(self.data, best_schedule, best_fitness)
                print_validation_results(self.data, is_valid, validation_report)
                
                
                # Add to history
                self.run_history.append({
                    'algorithm': 'Initial Solution',
                    'fitness': best_fitness,
                    'valid': is_valid,
                    'time': time.strftime("%H:%M:%S")
                })
                
            elif algorithm == "hill_climbing":
                max_iter = int(self.hc_max_iter.get())
                max_stag = int(self.hc_max_stag.get())
                num_neighbors = int(self.hc_neighbors.get())
                
                best_schedule, best_fitness = hill_climbing(
                    self.data, max_iterations=max_iter, 
                    max_stagnation=max_stag, 
                    num_neighbors=num_neighbors
                )
                
                # Save results
                self.current_schedule = best_schedule
                self.best_fitness = best_fitness
                is_valid, validation_report = validate_schedule(best_schedule, self.data)
                self.validation_report = validation_report
                
                # Display results
                display_schedule(self.data, best_schedule, best_fitness)
                print_validation_results(self.data, is_valid, validation_report)
                
                # Add to history
                self.run_history.append({
                    'algorithm': 'Hill Climbing',
                    'fitness': best_fitness,
                    'valid': is_valid,
                    'time': time.strftime("%H:%M:%S")
                })
                
            elif algorithm == "simulated_annealing":
                init_temp = float(self.sa_init_temp.get())
                cooling_rate = float(self.sa_cooling.get())
                iterations = int(self.sa_iter.get())
                
                best_schedule = simulated_annealing(
                    self.data, initial_temperature=init_temp,
                    cooling_rate=cooling_rate, 
                    iterations=iterations
                )
                best_fitness = fitness_function(self.data, best_schedule)
                
                # Save results
                self.current_schedule = best_schedule
                self.best_fitness = best_fitness
                is_valid, validation_report = validate_schedule(best_schedule, self.data)
                self.validation_report = validation_report
                
                # Display results
                display_schedule(self.data, best_schedule, best_fitness)
                print_validation_results(self.data, is_valid, validation_report)
                
                # Add to history
                self.run_history.append({
                    'algorithm': 'Simulated Annealing',
                    'fitness': best_fitness,
                    'valid': is_valid,
                    'time': time.strftime("%H:%M:%S")
                })
                
            elif algorithm == "tabu_search":
                max_iter = int(self.ts_max_iter.get())
                tenure = int(self.ts_tenure.get())
                num_neighbors = int(self.ts_neighbors.get())
                
                best_schedule, best_fitness = tabu_search(
                    self.data, max_iterations=max_iter,
                    tabu_tenure=tenure, 
                    num_neighbors=num_neighbors
                )
                
                # Save results
                self.current_schedule = best_schedule
                self.best_fitness = best_fitness
                is_valid, validation_report = validate_schedule(best_schedule, self.data)
                self.validation_report = validation_report
                
                # Display results
                display_schedule(self.data, best_schedule, best_fitness)
                print_validation_results(self.data, is_valid, validation_report)
                
                # Add to history
                self.run_history.append({
                    'algorithm': 'Tabu Search',
                    'fitness': best_fitness,
                    'valid': is_valid,
                    'time': time.strftime("%H:%M:%S")
                })

            elif algorithm == "genetic_algorithm":
                pop_size = int(self.ga_pop_size.get())
                generations = int(self.ga_generations.get())
                mutation_rate = float(self.ga_mutation.get())
                crossover_rate = float(self.ga_crossover.get())
                
                best_fitness, best_schedule = genetic_algorithm(
                    self.data, 
                    population_size=pop_size,
                    mutation_rate=mutation_rate,
                    crossover_rate=crossover_rate, 
                    max_generations=generations
                )
                
            
                # Save results
                self.current_schedule = best_schedule
                self.best_fitness = best_fitness
                is_valid, validation_report = validate_schedule(best_schedule, self.data)
                self.validation_report = validation_report
                
                # Display results
                display_schedule(self.data, best_schedule, best_fitness)
                print_validation_results(self.data, is_valid, validation_report)
                
                # Add to history
                self.run_history.append({
                    'algorithm': 'Genetic Algorithm',
                    'fitness': best_fitness,
                    'valid': is_valid,
                    'time': time.strftime("%H:%M:%S")
                })    
                    
            self.root.after(0, lambda: self._finish_algorithm(progress_window))
                
        except Exception as e:
            error_msg = str(e)
            print(f"Error running algorithm: {error_msg}")
            self.root.after(0, lambda error=error_msg: self._handle_algorithm_error(progress_window, error))

    def _finish_algorithm(self, progress_window):
        # Update UI from main thread
        progress_window.destroy()
        self.status_bar.config(text=f"Algorithm completed. Fitness: {self.best_fitness:.4f}")

    def _handle_algorithm_error(self, progress_window, error_msg):
        # Update UI from main thread
        progress_window.destroy()
        self.status_bar.config(text=f"Error: {error_msg}")

    def generate_graph(self, graph_type):
        # Clear previous graph
        for widget in self.graph_area.winfo_children():
            widget.destroy()
            
        if not self.run_history:
            self.status_bar.config(text="No algorithm runs to graph")
            return
            
        if graph_type == "fitness":
            self.generate_fitness_graph()
        elif graph_type == "patients":
            if self.current_schedule:
                self.generate_patient_distribution_graph()
            else:
                self.status_bar.config(text="No schedule available to generate patient graph")

    def generate_fitness_graph(self):
        """
        Gera um gráfico da evolução do fitness ao longo das iterações do algoritmo executado,
        baseado nos dados disponíveis no output.
        """
        # Verifica se já executamos algum algoritmo
        if not hasattr(self, 'current_schedule') or self.current_schedule is None:
            self.status_bar.config(text="Nenhum algoritmo foi executado ainda")
            return
            
        # Extrai os valores de fitness do texto de saída
        output_text = self.stdout_redirector.buffer.getvalue()
        
        # Procura por linhas com formato "Iteration X: Best Fitness = Y" ou similar
        fitness_values = []
        for line in output_text.split('\n'):
            # Verifica diferentes formatos de saída nos algoritmos
            if "Best Fitness" in line and "Iteration" in line:
                try:
                    # Extrai o valor depois de "Best Fitness ="
                    fitness_str = line.split("Best Fitness =")[1].split(",")[0].strip()
                    fitness_values.append(float(fitness_str))
                except (IndexError, ValueError):
                    continue
            elif "New best fitness" in line and "Iteration" in line:
                try:
                    # Extrai o valor depois de "best fitness ="
                    fitness_str = line.split("best fitness =")[1].strip()
                    fitness_values.append(float(fitness_str))
                except (IndexError, ValueError):
                    continue
                    
        if not fitness_values:
            self.status_bar.config(text="Não foi possível extrair valores de fitness do output")
            return
            
        # Algoritmo utilizado para título do gráfico
        algorithm = self.run_history[-1]['algorithm'] if self.run_history else "Algoritmo"
        
        # Gera o gráfico de evolução
        fig, ax = plt.subplots(figsize=(10, 6))
        
        iterations = range(1, len(fitness_values) + 1)
        ax.plot(iterations, fitness_values, 'b-', marker='o', markersize=3)
        
        ax.set_title(f'Fitness Evolution - {algorithm}')
        ax.set_xlabel('Iteration')
        ax.set_ylabel('Fitness Value')
        ax.grid(True, linestyle='--', alpha=0.7)
        
        # Destacar melhor fitness
        if fitness_values:
            max_fitness = max(fitness_values)
            max_iteration = fitness_values.index(max_fitness) + 1
            ax.plot(max_iteration, max_fitness, 'ro', markersize=8)
            ax.annotate(f'Best: {max_fitness:.2f}', 
                    xy=(max_iteration, max_fitness),
                    xytext=(max_iteration + len(iterations)*0.05, max_fitness),
                    arrowprops=dict(facecolor='black', shrink=0.05, width=1.5))
        
        # Limpa gráficos anteriores
        for widget in self.graph_area.winfo_children():
            widget.destroy()
            
        # Embutir o gráfico no tkinter
        canvas = FigureCanvasTkAgg(fig, master=self.graph_area)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        self.status_bar.config(text=f"Gráfico de evolução gerado para {algorithm}")

    def generate_patient_distribution_graph(self):
        if not self.current_schedule or not self.data:
            return
            
        # Limpa gráficos anteriores
        for widget in self.graph_area.winfo_children():
            widget.destroy()
            
        # Analisa distribuição de pacientes por dia e por ala
        days = self.data['days']
        ward_ids = set()
        
        # Primeiro identifica todas as alas usadas
        for patient in self.data['patients']:
            patient_id = patient['patient_id']
            assignment = self.current_schedule.get(patient_id)
            if assignment:
                ward_id, _ = assignment
                ward_ids.add(ward_id)
        
        ward_ids = sorted(list(ward_ids))
        
        # Prepara uma matriz para contar pacientes por dia e por ala
        day_ward_counts = {ward_id: [0] * days for ward_id in ward_ids}
        
        # Conta admissões por dia e por ala
        for patient in self.data['patients']:
            patient_id = patient['patient_id']
            assignment = self.current_schedule.get(patient_id)
            
            if assignment:
                ward_id, admission_day = assignment
                if admission_day < days:
                    day_ward_counts[ward_id][admission_day] += 1
        
        # Cria o gráfico com barras agrupadas
        fig, ax = plt.subplots(figsize=(12, 6))
        
        # Define uma paleta de cores
        colors = plt.cm.tab20(np.linspace(0, 1, len(ward_ids)))
        
        # Calcula as posições das barras
        num_wards = len(ward_ids)
        bar_width = 0.15  # Barras mais finas
        
        # Calcula deslocamentos para cada grupo de barras
        offsets = np.arange(-(num_wards-1)/2, (num_wards)/2) * bar_width
        
        # Para cada ala, desenha uma barra para cada dia
        for i, ward_id in enumerate(ward_ids):
            counts = day_ward_counts[ward_id]
            x_positions = np.array(range(days)) + offsets[i]
            ax.bar(x_positions, counts, width=bar_width, label=f'Ala {ward_id}', color=colors[i])
        
        # Configura o gráfico
        ax.set_title('Distribuição de Pacientes por Dia e Ala')
        ax.set_xlabel('Dia')
        ax.set_ylabel('Número de Pacientes')
        ax.set_xticks(range(days))
        ax.set_xticklabels([f'Dia {i}' for i in range(days)])
        ax.legend(title='Alas')
        
        # Ajusta a área de visualização
        plt.tight_layout()
        
        # Incorpora o gráfico no tkinter
        canvas = FigureCanvasTkAgg(fig, master=self.graph_area)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)