"""
Módulo principal para o Hospital Scheduler.
"""
import tkinter as tk
from gui import HospitalSchedulerGUI

def main():
    """
    Função principal que inicia a interface gráfica.
    """
    root = tk.Tk()
    app = HospitalSchedulerGUI(root)
    
    # Add algorithm parameter changing when selection changes
    def on_algo_change(*args):
        algo = app.algo_var.get()
        if algo == "hill_climbing":
            app.create_hill_climbing_params()
        elif algo == "simulated_annealing":
            app.create_sa_params()
        elif algo == "tabu_search":
            app.create_tabu_params()
        elif algo == "genetic_algorithm":
            app.create_ga_params()
        elif algo == "initial_solution":
            app.create_initial_solution_params()
    
    app.algo_var.trace('w', on_algo_change)
    
    root.mainloop()

if __name__ == "__main__":
    main()