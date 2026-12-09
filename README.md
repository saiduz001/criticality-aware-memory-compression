# Criticality-Aware Memory Compression for Mixed-Criticality Automotive SoCs

Code, scripts and result files for the paper

> S. Z. Mazumder, K. V. Sowmya, S. Annamareddy, "Criticality-Aware Memory Compression for
> Mixed-Criticality Automotive SoCs: Reducing DRAM Footprint While Preserving Critical-Task
> Memory Latency" (under review).

The idea: the memory controller tags physical address ranges as critical or non-critical (QM).
Requests to critical ranges bypass the compression engine, engine work (metadata reads,
relocation) runs at the lowest priority, and critical memory is reserved uncompressed. Only QM
memory, such as infotainment data, is compressed.

Everything here uses free tools: QEMU, gem5, Yosys, OpenROAD, ngspice and the IHP SG13G2 open PDK.

## Repository layout

| Folder | Contents |
|---|---|
| `gem5/` | Patch scripts for the gem5 memory controller and the simulation configuration `configs/crit_se.py` |
| `workloads/` | Periodic task wrapper, task-body wrapper, infotainment co-runner, build scripts |
| `scenario1_qemu/` | Memory snapshots of a RISC-V Linux guest in QEMU and the page-level analysis |
| `scenario2/` | Latency sensitivity of the task body (gem5, one core) |
| `scenario3/` | Periodic tasks next to a bandwidth-regulated co-runner (gem5, two cores) |
| `hardware/rtl/` | BDI decompressor v1 and v2 (Verilog), testbench, test-vector generator |
| `hardware/flow/` | Yosys synthesis (FPGA and IHP SG13G2), OpenROAD placement and timing |
| `hardware/spice/` | Transistor-level temperature check of the critical path (ngspice, PSP 103) |
| `analysis/` | Figures of the paper and the latency bound of Eq. (1) |
| `results/` | Result files of the runs reported in the paper |

## Tools and versions

| Tool | Version |
|---|---|
| riscv64-linux-gnu-gcc | 11.4.0 |
| QEMU (user and system mode) | 6.2.0 |
| Guest OS | Ubuntu Server 22.04.5 riscv64 (Linux 6.8) |
| gem5 (RISCV build) | 25.1.0.1, patched |
| Python, NumPy, lz4 | 3.10.12, 2.2.6, 4.4.5 |
| Icarus Verilog | 11.0 |
| Yosys | 0.38 |
| OpenROAD | 2.0-12381 |
| IHP SG13G2 PDK | IHP-Open-PDK (commit noted by `hardware/spice/setup_spice.sh`) |
| ngspice | 45.2 (built from source, OSDI 0.4) |
| OpenVAF-reloaded | master branch (for the PSP 103 model) |

All runs were done on Ubuntu 22.04 under WSL2 (Intel Core i5-13500HX, 20 threads, 11 GB RAM).
The scripts use the folder names of that setup (`~/gem5`, `~/bins`, `~/s3/v2`, `~/s1v3`, `~/hw2`);
copy the files of a folder there, or change the paths at the top of each script.

## How to reproduce

### 1. gem5 with the criticality-aware memory controller

```bash
git clone https://github.com/gem5/gem5 ~/gem5 && cd ~/gem5 && git checkout v25.1.0.1
git apply /path/to/repo/gem5/criticality_aware_memctrl.patch
scons build/RISCV/gem5.opt -j$(nproc)
```

The patch adds about 240 lines to nine files of `src/mem`:
- `decomp_latency`: extra read latency X for non-bypassed reads;
- `crit_ranges`: physical ranges whose requests bypass the engine, whatever their source;
- `crit_priority`: critical-first QoS priority;
- `meta_miss_rate`, `overflow_rate`, `reloc_lines`, `meta_base`: engine metadata and relocation traffic as real DRAM requests at the lowest priority;
- statistics: bypassed and compressed reads, engine requests, and the latency of every critical and non-critical read (mean, histogram, maximum).

`gem5/patch_gem5_v2.py` and `gem5/patch_gem5_v21.py` are the scripts that applied the last two parts of the patch during development.
`gem5/configs/crit_se.py` builds the simulated system (Table V of the paper): RISC-V MinorCPU at 2 GHz,
32 KB / 64 KB L1, 2 MB shared L2, LPDDR5-6400, physical memory split into a QM pool (0–256 MB) and a critical pool (256–512 MB).

### 2. Workloads

`workloads/build_tacle_objs.sh` builds the TACLeBench task objects; `workloads/build_bins.sh` and `workloads/build_p5.sh` then build the static RISC-V binaries.
statemate and powerwindow come from [TACLeBench](https://github.com/tacle/tacle-bench), compiled to objects with
their `main` renamed so the wrappers can call `TASK_init()` and `TASK_main()` once per job.
basicmath, bitcount, qsort and susan come from MiBench (automotive).
With `build_tacle_objs.sh`, the statemate object is identical to the one used for the paper. For powerwindow, the four
controller step functions (`powerwindow_PW_Control_*_main`) come out 40–44 bytes larger (172 bytes of code in total);
the exact compiler options of the original powerwindow object were not recorded. The results in `results/` come from the original objects.

- `periodic_v3.c`: periodic job wrapper used in Scenario 3B; prints each job's task-body time.
- `periodic.c`: periodic job wrapper used in Scenario 3C. Each job runs the task body, then reads a 2 MB frame buffer;
  it prints the body time, the release lateness and the frame-read time (simulated ns).
- `job_main.c`: times only the task body (Scenario 2).
- `infotain.c`: infotainment co-runner that streams over an 8 MB buffer at a regulated rate (MemGuard style).

### 3. Scenario 1: memory snapshots in QEMU

`scenario1_qemu/prep_host.sh` builds the guest programs (control tasks, darknet with YOLOv4-tiny and YOLOv4,
video playback). The guest scripts start the workloads, freeze the critical processes and record their physical
pages; `snap.sh` saves all guest RAM with `dump-guest-memory` through the QEMU monitor socket.
`analyze_s1v3.py` classifies every 4 KB page (critical, QM, free) and computes zero pages, BDI and LZ4 sizes.
Output: `results/s1v3_results.json`. The 2 GB memory dumps are not included; they are available on request.

### 4. Scenario 2: task-body latency sensitivity

```bash
bash scenario2/scenario2b.sh && python3 scenario2/collect_v2.py
```
Output: `results/s2b_results.csv`.

### 5. Scenario 3: co-runner, deadlines and the latency bound

- Scenario 3B of the paper (constant-intensity co-runner, 100 jobs): `scenario3/scenario3b.sh`, then `scenario3/collect_v3.py`. Output: `results/s3b_results.csv`.
- Scenario 3C of the paper (cold jobs, frame read, release lateness and deadline misses): `scenario3/scenario3d.sh`, then `scenario3/collect_s3d.py`. Output: `results/s3d_results.csv`.

`collect_v3.py` also writes `results/dram_params.txt` (DRAM timing taken from a gem5 `config.ini`),
which `analysis/latency_bound.py` uses to compute the bound of Eq. (1):

```bash
python3 analysis/latency_bound.py
```

### 6. Hardware

```bash
bash hardware/flow/run_hw2.sh
```
This simulates both decompressors against the reference vectors, synthesises them for a Xilinx 7-series FPGA
and for IHP SG13G2 (slow corner, 1.08 V, 125 °C), and places and times them in OpenROAD at the slow and typical corners.
Output: `results/run_hw2.log`.

The 150 °C check (AEC-Q100 Grade 0) needs ngspice with the IHP PSP 103 model:

```bash
bash hardware/spice/setup_spice.sh     # LLVM 18, Rust, OpenVAF-reloaded, IHP models, PSP 103 -> OSDI
bash hardware/spice/fix_ngspice.sh     # ngspice 45.2 from source (OSDI 0.4 support)
bash hardware/spice/run_spice150.sh    # critical path of v1 and v2 at -40, 25, 125, 150 °C
bash hardware/spice/rerun_spice.sh     # SPICE part only, reusing the path reports (resumes where it stopped)
```
`arc_spice.py` simulates every cell arc on the critical path that OpenSTA reports, with the real cell netlist,
the input slew and the load from STA, and compares the 125 °C result with the cell library.

### 7. Figures

```bash
python3 analysis/make_figs_v2.py       # Scenario 1, 2 and 3B figures, written to analysis/figs/
python3 analysis/s3c_cold_jobs.py      # Scenario 3C table and figure
```

## Result files

| File | Contents |
|---|---|
| `s1v3_results.json` | Scenario 1: per snapshot and class, memory, zero pages, BDI and LZ4 sizes |
| `s2b_results.csv` | Scenario 2: task-body time per task and latency X |
| `s3b_results.csv` | Scenario 3B: per run, job times, co-runner bandwidth, critical read latency, engine counts |
| `s3d_results.csv` | Scenario 3C: per run and job, body time, release lateness, frame-read time |
| `s3c_cold_jobs_summary.csv` | Scenario 3C summary: body time, frame read, response time, deadline misses, critical read latency |
| `dram_params.txt` | LPDDR5 timing of the gem5 model |
| `run_hw2.log` | Hardware: simulation, FPGA and ASIC synthesis, placement and timing |
| `spice_bdi_decomp*.txt/.csv` | Temperature check: per cell arc on the critical path, library delay and SPICE delay at −40, 25, 125, 150 °C; path summary |

## Licence

BSD 3-Clause (see `LICENSE`), the same licence as gem5. TACLeBench, MiBench, darknet, FFmpeg, the YOLOv4 weights
and the IHP PDK are not included and keep their own licences.

## Use of AI tools

The authors used Claude (Anthropic) to help with coding and debugging of these scripts. All experiments were run by the authors.
