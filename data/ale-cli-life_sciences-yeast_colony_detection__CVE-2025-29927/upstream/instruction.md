You are analyzing a yeast colony plate image on Linux.

## Your Task
Detect the red yeast colonies growing on the agar plate while excluding white dots and other visual noise.

## Visible Inputs
- Plate image: `base/input/6-1.jpg`
- Plate-region mask: `base/input/PlateTemplate.png`
- CellProfiler entry point, if provisioned: `base/software/cellprofiler`

## What You Must Do
1. Use the plate image and mask to identify red yeast colonies inside the plate region.
2. Create a reproducible detection workflow in CellProfiler 4.2.8 or another image-analysis workflow available on the VM.
3. Count the detected red colonies.
4. Save all required outputs under `base/output`.

## Required Outputs
- JSON count file: `base/output/answer.json`
  - exact schema: `{"colony_count": <integer>}`
- Measurement CSV: `base/output/measurements/RedColonies.csv`
  - include one row per detected red colony
  - include numeric centroid columns named `Location_Center_X` and `Location_Center_Y`
  - include `ObjectNumber` if your workflow can provide it

## Constraints
- Do not modify files under `base/input`.
- Only read the visible files under `base/input`.
- Keep all task-produced files inside `base/output`.
