"""
Module for evaluating solutions (fitness, validation, etc.)
"""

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

    ward_bed_usage = {}
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(data["days"])]
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            attended_patients += 1
            ward_id, admission_day = assignment
            
            is_minor = True
            for ward in data["ward_details"]:
                if ward["ward_id"] == ward_id:
                    if ward["major_specialisation"] == patient["specialisation"]:
                        is_minor = False
                    break
            
            if is_minor:
                minor_patients += 1
                attended_patients -= 1
            
            for day_offset in range(patient["length_of_stay"]):
                day = admission_day + day_offset
                if day < data["days"]:
                    ward_bed_usage[ward_id][day] += 1
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        bed_capacity = ward["bed_capacity"]
        
        for day in range(data["days"]):
            overload = max(0, ward_bed_usage[ward_id][day] - bed_capacity)
            if overload > 0:
                overload_penalty += overload
    
    operational_cost = calculate_operational_cost(data, schedule)
    
    workload_imbalance = calculate_workload_imbalance(data, schedule)
    
    attended_patients -= overload_penalty

    weight_attended = 1.0
    weight_minor_spec = 0.5
    weight_overload = -1.0
    weight_operational_cost = -0.5
    weight_workload_imbalance = -0.5
    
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
            total_delay += max(0, delay)
    return total_delay

def calculate_workload_imbalance(data, schedule):
    """
    Calculates workload imbalance across all wards and days.
    A lower variance indicates a more balanced workload distribution.
    """
    
    ward_workload = {}
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(data["days"])]
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            ward_id, admission_day = assignment
            
            workload_factor = 1.0
            for ward in data["ward_details"]:
                if ward["ward_id"] == ward_id:
                    if ward["major_specialisation"] != patient["specialisation"]:
                        for specialism in data["specialisms"]:
                            if specialism["specialism_id"] == patient["specialisation"]:
                                workload_factor = specialism["workload_scaling_factor"]
                                break
                    break
            
            for day_offset in range(patient["length_of_stay"]):
                stay_day = admission_day + day_offset
                if stay_day < data["days"]:
                    if day_offset < len(patient["workload_per_day"]):
                        scaled_workload = patient["workload_per_day"][day_offset] * workload_factor
                        ward_workload[ward_id][stay_day] += scaled_workload
    
    normalized_workloads = []
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        capacity = ward["workload_capacity"]
        for day in range(data["days"]):
            if capacity > 0:
                utilization = ward_workload[ward_id][day] / capacity
                normalized_workloads.append(utilization)
    
    if normalized_workloads:
        mean_utilization = sum(normalized_workloads) / len(normalized_workloads)
        variance = sum((util - mean_utilization) ** 2 for util in normalized_workloads) / len(normalized_workloads)
        return variance
    
    return 0.0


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
    
    ward_bed_usage = {}
    ward_workload = {}
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        ward_bed_usage[ward_id] = [ward["carryover_patients"][day] for day in range(days)]
        ward_workload[ward_id] = [ward["carryover_workload"][day] for day in range(days)]
    
    total_delay = 0
    scheduled_patients = 0
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        
        if patient_id not in schedule or schedule[patient_id] is None:
            validation_report["detailed_issues"].append(
                f"Patient {patient_id} not scheduled")
            continue
            
        ward_id, admission_day = schedule[patient_id]
        
        delay = admission_day - patient["earliest_admission"]
        total_delay += delay
        scheduled_patients += 1
        
        if admission_day < patient["earliest_admission"] or admission_day > patient["latest_admission"]:
            validation_report["date_constraints_met"] = False
            validation_report["detailed_issues"].append(
                f"Patient {patient_id}: Scheduled on day {admission_day}, but allowed range is " +
                f"{patient['earliest_admission']}-{patient['latest_admission']}")
        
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
        
        for day_offset in range(patient["length_of_stay"]):
            current_day = admission_day + day_offset
            if current_day < days:
                ward_bed_usage[ward_id][current_day] += 1
                
                workload_factor = 1.0
                if assigned_ward["major_specialisation"] != patient["specialisation"]:
                    for specialism in data["specialisms"]:
                        if specialism["specialism_id"] == patient["specialisation"]:
                            workload_factor = specialism["workload_scaling_factor"]
                            break
                
                ward_workload[ward_id][current_day] += patient["workload_per_day"][day_offset] * workload_factor
    
    validation_report["average_delay"] = total_delay / scheduled_patients if scheduled_patients > 0 else 0
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        bed_capacity = ward["bed_capacity"]
        
        for day in range(days):
            if ward_bed_usage[ward_id][day] > bed_capacity:
                validation_report["bed_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_bed_usage[ward_id][day]} beds used, capacity is {bed_capacity}")
    
    for ward in data["ward_details"]:
        ward_id = ward["ward_id"]
        workload_capacity = ward["workload_capacity"]
        
        for day in range(days):
            if ward_workload[ward_id][day] > workload_capacity:
                validation_report["workload_capacity_violated"].append(
                    f"Ward {ward_id} on day {day}: {ward_workload[ward_id][day]:.2f} workload, capacity is {workload_capacity}")
    
    is_valid = (
        validation_report["date_constraints_met"] and
        validation_report["specialization_constraints_met"] and
        len(validation_report["bed_capacity_violated"]) == 0
    )
    
    validation_report["daily_bed_usage"] = ward_bed_usage
    validation_report["daily_workload"] = ward_workload

    return is_valid, validation_report