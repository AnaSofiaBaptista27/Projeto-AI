def read_dat_file():
    seed = str(input("Choose a seed: "))
    min_s = str(input("Choose a number of minor specializations: "))
    filename = "../instances/s" + seed + "m" + min_s + ".dat"
    data = {}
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