"""
Módulo para avaliação de soluções (fitness, validação, etc.)
"""
import copy
from data_utils import get_available_wards

def fitness_function(data, schedule):
    """
    Evaluates the fitness of a schedule based on the objectives.
    Includes penalties for minor specialization assignments and ward overloading.
    """
    attended_patients = 0  # Counter for Attended Patients
    minor_patients = 0     # Counter for Attended Patients in minor specialization
    overload_penalty = 0   # Counter for Attended Patients that are overloading the bed capacity
    operational_cost = 0   # Operational Cost calculation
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
        "detailed_issues": [],
        "major_spec_patients": 0,
        "minor_spec_patients": 0,
        "average_delay": 0
    }
    
    # Track bed usage and workload per ward per day
    ward_bed_usage = {}
    ward_workload = {}
    
    # Initialize tracking for each ward and day
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(days)]
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(days)]
    
    # Calculate total delay and count scheduled patients
    total_delay = 0
    scheduled_patients = 0
    
    # Check patient constraints and build ward usage
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        
        if patient_id not in schedule or schedule[patient_id] is None:
            validation_report["detailed_issues"].append(
                f"Patient {patient_id} not scheduled")
            continue
            
        ward_id, admission_day = schedule[patient_id]
        
        # Calculate delay for this patient
        delay = admission_day - patient["earliest_admission"]
        total_delay += delay
        scheduled_patients += 1
        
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
                    validation_report["major_spec_patients"] += 1
                elif patient["specialisation"] in ward["minor_specialisations"] and ward["minor_specialisations"][0] != "NONE":
                    specialization_ok = True
                    validation_report["minor_spec_patients"] += 1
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
    
    # Calculate average delay
    validation_report["average_delay"] = total_delay / scheduled_patients if scheduled_patients > 0 else 0
    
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
        len(validation_report["bed_capacity_violated"]) == 0
    )
    
    # Print summary for beds and workload
    validation_report["daily_bed_usage"] = ward_bed_usage
    validation_report["daily_workload"] = ward_workload

    return is_valid, validation_report