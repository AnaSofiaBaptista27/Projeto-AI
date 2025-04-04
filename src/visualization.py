def print_validation_results(data, is_valid, validation_report):
    """
    Prints the validation results in a readable format.
    """
    print("\nValidation Report")
    if is_valid:
        print("✅ Schedule is VALID and meets all constraints!")
    else:
        print("❌ Schedule is INVALID. See details below:")
    
    print("\n1. Date Constraints:", "✅ Met" if validation_report["date_constraints_met"] else "❌ Violated")
    print("2. Specialization Constraints:", "✅ Met" if validation_report["specialization_constraints_met"] else "❌ Violated")
    print("3. Bed Capacity Constraints:", "✅ Met" if not validation_report["bed_capacity_violated"] else "❌ Violated")
    print("4. Workload Capacity Constraints:", "✅ Met" if not validation_report["workload_capacity_violated"] else "⚠️ Exceeded")
    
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
    
    print("\nSummary of Resource Usage")
    for ward_id, usage in validation_report["daily_bed_usage"].items():
        max_capacity = next(ward["bed_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"  - Ward {ward_id} Bed Usage: {usage} (Max: {max_capacity})")
    
    for ward_id, usage in validation_report["daily_workload"].items():
        max_capacity = next(ward["workload_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"  - Ward {ward_id} Workload: [{', '.join([f'{w:.1f}' for w in usage])}] (Max: {max_capacity})")
    
    print("\nStatistics Report:")
    print(f"  - Patients in major specialization: {validation_report['major_spec_patients']}")
    print(f"  - Patients in minor specialization: {validation_report['minor_spec_patients']}")
    print(f"  - Average admission delay: {validation_report['average_delay']:.2f} days")

def display_schedule(data, best_schedule, best_fitness=None):
    """
    Prints a formatted table of the schedule with validation information.
    
    Args:
        best_schedule (dict): {patient_id: (ward_id, admission_day)}
        data (dict): The problem data dictionary
    """
    # Table header
    header = "| {:<10} | {:<14} | {:<18} | {:<10} | {:<12} | {:<18} | {:<12} |".format(
        "Patient ID", "Admission Day", "Admission Range", "Valid Date", "Ward", "Specialization", "Valid Ward"
    )
    separator = "-" * len(header)
    
    print("\nSchedule Details:")
    print(separator)
    print(header)
    print(separator)
    
    # Sort patients by admission day for better readability
    sorted_schedule = []
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        if patient_id in best_schedule and best_schedule[patient_id] is not None:
            ward_id, admission_day = best_schedule[patient_id]
            
            # Get patient specialization
            specialization = patient["specialisation"]
            
            # Check if date is valid
            valid_date = (admission_day >= patient["earliest_admission"] and 
                         admission_day <= patient["latest_admission"])
            
            # Get admission range
            admission_range = f"{patient['earliest_admission']} - {patient['latest_admission']}"
            
            # Check if ward is valid for patient specialization
            valid_ward = False
            for ward in data["ward_details"]:
                if ward["ward_id"] == ward_id:
                    if ward["major_specialisation"] == specialization:
                        valid_ward = True
                    elif specialization in ward["minor_specialisations"] and ward["minor_specialisations"][0] != "NONE":
                        valid_ward = True
                    break
            
            sorted_schedule.append((
                patient_id, 
                admission_day, 
                admission_range, 
                "✓" if valid_date else "✗", 
                ward_id, 
                specialization, 
                "✓" if valid_ward else "✗"
            ))
    
    # Sort by admission day
    sorted_schedule.sort(key=lambda x: x[1])
    
    # Print table rows
    for row in sorted_schedule:
        print("| {:<10} | {:<14} | {:<18} | {:<10} | {:<12} | {:<18} | {:<12} |".format(*row))

    print(separator)
    if (best_fitness):
        print(f"\nBest Fitness: {best_fitness}")