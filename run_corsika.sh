#!/bin/bash

set -e 

CORSIKA_DIR="/home/NagaiYoru/Toy/cosmo_ray_sim/corsika-78050"
CORSIKA_RUN_DIR="${CORSIKA_DIR}/run"
CORSIKA_EXE="${CORSIKA_RUN_DIR}/corsika78050Linux_EPOS_urqmd"

INPUT_FILE="/home/NagaiYoru/Toy/cosmo_ray_sim/analysis/inputs/all-inputs-epos"
OUTPUT_LOG="/home/NagaiYoru/Toy/cosmo_ray_sim/analysis/output/epos_sim.log"

cd "$CORSIKA_RUN_DIR"

echo "Starting Corsika"

$CORSIKA_EXE < "$INPUT_FILE" > "$OUTPUT_LOG" 2>&1

echo "Finished Corsika"