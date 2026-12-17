You are working on a Linux VM to build a calibrated SUMO AM-peak submission for an urban grid sub-network.

Visible task files:
- `base/input/task_prompt.md`
- `base/input/calibration_report.schema.json`
- `base/input/output_contract.json`
- `base/input/examples/report_template.example.json`
- `base/input/starter_project/`
- `base/input/runtime_env/`
- `base/software/bootstrap_uv_env.sh`
- `base/software/python_with_task_deps.sh`
- `base/software/run_in_task_env.sh`

What you must do:
1. Read `base/input/task_prompt.md` and `base/input/output_contract.json` first.
2. Use the visible starter project under `base/input/starter_project` to repair the broken SUMO configuration, demand, signal timing, and vehicle-type setup.
3. If you want the staged Python environment, materialize it with `base/software/bootstrap_uv_env.sh` and run Python with `base/software/python_with_task_deps.sh`. Use `base/software/run_in_task_env.sh` for SUMO-facing commands inside that task-local environment.
4. Write the final submission tree under `base/output` with the required files at the documented locations.

Required output files:
- `base/output/network.net.xml`
- `base/output/additionals/bus_stops.add.xml`
- `base/output/additionals/tlsLogic.add.xml`
- `base/output/additionals/vtypes.add.xml`
- `base/output/demand/calibrated_od.xml`
- `base/output/demand/routes.rou.xml`
- `base/output/simulation/sumocfg.sumocfg`
- `base/output/calibration_report.json`
- `base/output/DECISIONS.md`

Simulation and reporting contract:
- Simulate seconds 0-3600. Report at least 3 integer agent_seeds. The submitted configuration must also run with other seeds.
- Report the mean number of completed tripinfo records as the AM-peak simulated trip total.
- Detector flows use matched detector/15-minute bins, expressed in vehicles/hour; reported means and standard deviations use the declared seeds.
- Corridor travel time is the sum of edgeData traveltime values over its edges for the full 0-3600-second horizon. Report corridor statistics over the declared seeds.
- Signal cycle is the sum of all phase durations. Each phase split includes its yellow and all-red duration.
- Calibrate demand, detector flows, corridor travel times and signal timing against the supplied observations. All reported results must be reproducible from the submitted configuration.

Rules:
- Do not modify files under `base/input`.
- Keep any runtime state you create outside `input/`; the staged wrappers already use `base/output/.runtime_state` by default.
- You do not need to submit simulation result folders; the evaluator re-runs your SUMO configuration itself.
