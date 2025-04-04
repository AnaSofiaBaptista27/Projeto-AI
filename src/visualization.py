def print_validation_results(data, is_valid, validation_report):
    """
    Prints the validation results in a readable format, prioritizing bed capacity 
    and specialization constraints as the critical requirements.
    """
    # Recalculate validity based only on bed capacity and specialization constraints
    critical_constraints_met = (
        validation_report["specialization_constraints_met"] and
        len(validation_report["bed_capacity_violated"]) == 0
    )
    
    print("\n===== SCHEDULE VALIDATION =====")
    if critical_constraints_met:
        print("✅ Schedule is VALID for critical constraints!")
    else:
        print("❌ Schedule is INVALID for critical constraints. See details below:")
    
    # Show the critical constraints first with appropriate emphasis
    print("\nCritical Constraints:")
    print("1. Bed Capacity:", "✅ Met" if not validation_report["bed_capacity_violated"] else "❌ VIOLATED")
    print("2. Specialization Compatibility:", "✅ Met" if validation_report["specialization_constraints_met"] else "❌ VIOLATED")
    
    # Show secondary constraints with less emphasis
    print("\nSecondary Constraints (Optimization Targets):")
    print("- Admission Date Window:", "✅ Met" if validation_report["date_constraints_met"] else "⚠️ Some delays present")
    print("- Workload Capacity:", "✅ Met" if not validation_report["workload_capacity_violated"] else "⚠️ Some imbalances present")
    
    if validation_report["detailed_issues"]:
        print("\nDetailed Issues:")
        for issue in validation_report["detailed_issues"]:
            print("  - " + issue)
    
    if validation_report["bed_capacity_violated"]:
        print("\n⛔ Bed Capacity Violations (CRITICAL):")
        for violation in validation_report["bed_capacity_violated"]:
            print("  - " + violation)
    
    if validation_report["workload_capacity_violated"]:
        print("\nWorkload Capacity Considerations:")
        for violation in validation_report["workload_capacity_violated"]:
            print("  - " + violation)
    
    print("\n=== Summary of Resource Usage ===")
    for ward_id, usage in validation_report["daily_bed_usage"].items():
        max_capacity = next(ward["bed_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"Ward {ward_id} Bed Usage: {usage} (Max: {max_capacity})")
    
    for ward_id, usage in validation_report["daily_workload"].items():
        max_capacity = next(ward["workload_capacity"] for ward in data["ward_details"] if ward["ward_id"] == ward_id)
        print(f"Ward {ward_id} Workload: [{', '.join([f'{w:.1f}' for w in usage])}] (Max: {max_capacity})")
    
    print("\n===============================")

def display_schedule(data, schedule, fitness=None):
    """
    Displays the schedule in a well-organized tabular format.
    Patients are sorted by admission day to show the order they enter the hospital.
    
    Args:
        data: Problem data
        schedule: The patient schedule
        fitness: Optional fitness value of the schedule to display in summary
    """
    # Create a list of tuples (patient_id, ward_id, admission_day, length_of_stay, specialization)
    schedule_entries = []
    
    for patient in data["patients"]:
        patient_id = patient["patient_id"]
        assignment = schedule.get(patient_id)
        
        if assignment:
            ward_id, admission_day = assignment
            schedule_entries.append((
                patient_id,
                ward_id,
                admission_day,
                patient["length_of_stay"],
                patient["specialisation"],
                patient["earliest_admission"],
                patient["latest_admission"]
            ))
        else:
            # For patients who couldn't be scheduled
            schedule_entries.append((
                patient_id,
                "NOT SCHEDULED",
                -1,
                patient["length_of_stay"],
                patient["specialisation"],
                patient["earliest_admission"],
                patient["latest_admission"]
            ))
    
    # Sort by admission day (earlier admissions first)
    schedule_entries.sort(key=lambda x: (x[2] if x[2] >= 0 else float('inf'), x[0]))
    
    # Get ward specialization mapping for easier display
    ward_specializations = {}
    for ward in data["ward_details"]:
        ward_specializations[ward["ward_id"]] = ward["major_specialisation"]
    
    # Print the table header
    print("\n============================== HOSPITAL SCHEDULE ==============================")
    print("| {:<8} | {:<8} | {:<13} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
        "Patient", "Ward", "Admission Day", "Stay", "Specialty", "Ward Spec.", "Time Window"
    ))
    print("|" + "-" * 10 + "|" + "-" * 10 + "|" + "-" * 15 + "|" + "-" * 9 + "|" + "-" * 12 + "|" + "-" * 14 + "|" + "-" * 12 + "|")
    
    # Print each patient's assignment
    for entry in schedule_entries:
        patient_id, ward_id, admission_day, los, spec, earliest, latest = entry
        
        if ward_id != "NOT SCHEDULED":
            ward_spec = ward_specializations.get(ward_id, "Unknown")
            # Check if this is a minor specialization assignment
            specialization_match = "✓" if ward_spec == spec else "✗"
            ward_info = f"{ward_id} {specialization_match}"
            time_window = f"{earliest}-{latest}"
            
            print("| {:<8} | {:<8} | Day {:<10} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
                patient_id, ward_info, admission_day, los, spec, ward_spec, time_window
            ))
        else:
            time_window = f"{earliest}-{latest}"
            print("| {:<8} | {:<8} | {:<13} | {:<7} | {:<10} | {:<12} | {:<10} |".format(
                patient_id, "N/A", "Not Scheduled", los, spec, "N/A", time_window
            ))
    
    print("===========================================================================")
    
    # Print summary statistics
    total_patients = len(data["patients"])
    scheduled_patients = sum(1 for entry in schedule_entries if entry[1] != "NOT SCHEDULED")
    unscheduled_patients = total_patients - scheduled_patients
    
    print(f"\nSummary:")
    if fitness is not None:
        print(f"- Schedule fitness: {fitness:.4f}")
    print(f"- Total patients: {total_patients}")
    print(f"- Scheduled patients: {scheduled_patients} ({scheduled_patients/total_patients:.1%})")
    print(f"- Unscheduled patients: {unscheduled_patients} ({unscheduled_patients/total_patients:.1%})")
    
    # Count patients assigned to their major specialization
    major_spec_count = 0
    minor_spec_count = 0
    
    for entry in schedule_entries:
        if entry[1] != "NOT SCHEDULED":
            patient_id, ward_id, _, _, spec, _, _ = entry
            ward_spec = ward_specializations.get(ward_id)
            if ward_spec == spec:
                major_spec_count += 1
            else:
                minor_spec_count += 1
    
    if scheduled_patients > 0:
        print(f"- Patients in major specialization: {major_spec_count} ({major_spec_count/scheduled_patients:.1%})")
        print(f"- Patients in minor specialization: {minor_spec_count} ({minor_spec_count/scheduled_patients:.1%})")