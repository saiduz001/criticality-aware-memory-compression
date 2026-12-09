# gem5 v25.1 SE-mode configuration for criticality-aware compression experiments.
# Two-level classic caches (same sizes as se.py), MinorCPU cores, one LPDDR5
# channel. Memory is split into two page pools: pool 0 (QM, low half) and
# pool 1 (critical, high half). The memory controller tags critical memory by
# address (crit_ranges), so DMA, writebacks and any requestor are handled alike.
import argparse
import m5
from m5.objects import *

ap = argparse.ArgumentParser()
ap.add_argument("--crit", required=True, help="critical binary and its args, as one string")
ap.add_argument("--qm", default="", help="QM (infotainment) binary and its args, as one string")
ap.add_argument("--mem", default="LPDDR5_6400_1x16_BG_BL32")
ap.add_argument("--mode", default="nocomp", choices=["nocomp", "all", "aware"])
ap.add_argument("--x", default="0ns", help="decompression latency of compressed reads")
ap.add_argument("--meta", type=float, default=0.0, help="metadata miss rate")
ap.add_argument("--ovf", type=float, default=0.0, help="write overflow rate")
ap.add_argument("--prio", action="store_true", help="serve critical requests first")
ap.add_argument("--seed", type=int, default=1)
args = ap.parse_args()
if args.prio and args.mode != "aware":
    raise SystemExit("--prio is only used with --mode aware")

MEM_SIZE = 512 * 1024 * 1024
SPLIT = 256 * 1024 * 1024


class L1I(Cache):
    size = "32KiB"; assoc = 2; tag_latency = 2; data_latency = 2
    response_latency = 2; mshrs = 4; tgts_per_mshr = 20; is_read_only = True
    writeback_clean = True


class L1D(Cache):
    size = "64KiB"; assoc = 2; tag_latency = 2; data_latency = 2
    response_latency = 2; mshrs = 4; tgts_per_mshr = 20


class L2(Cache):
    size = "2MiB"; assoc = 8; tag_latency = 20; data_latency = 20
    response_latency = 20; mshrs = 20; tgts_per_mshr = 12; write_buffers = 8


def make_process(spec, pid, pool):
    return Process(pid=pid, cmd=spec.split(), mem_pool=pool)


procs = [make_process(args.crit, 100, 1)]
if args.qm:
    procs.append(make_process(args.qm, 101, 0))
ncpu = len(procs)

system = System()
system.clk_domain = SrcClockDomain(clock="1GHz", voltage_domain=VoltageDomain())
system.cpu_clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
system.mem_mode = "timing"
system.mem_ranges = [AddrRange(MEM_SIZE)]
system.cache_line_size = 64

system.cpu = [RiscvMinorCPU(cpu_id=i, clk_domain=system.cpu_clk_domain) for i in range(ncpu)]
system.membus = SystemXBar()
system.l2bus = L2XBar(clk_domain=system.cpu_clk_domain)
system.l2 = L2(clk_domain=system.cpu_clk_domain)
system.l2.cpu_side = system.l2bus.mem_side_ports
system.l2.mem_side = system.membus.cpu_side_ports

for cpu in system.cpu:
    cpu.icache = L1I()
    cpu.dcache = L1D()
    cpu.icache.cpu_side = cpu.icache_port
    cpu.dcache.cpu_side = cpu.dcache_port
    cpu.icache.mem_side = system.l2bus.cpu_side_ports
    cpu.dcache.mem_side = system.l2bus.cpu_side_ports
    cpu.createInterruptController()

dram_cls = getattr(m5.objects, args.mem)
ctrl = MemCtrl(dram=dram_cls(range=system.mem_ranges[0]))
ctrl.port = system.membus.mem_side_ports
if args.mode != "nocomp":
    ctrl.decomp_latency = args.x
    ctrl.meta_miss_rate = args.meta
    ctrl.overflow_rate = args.ovf
    ctrl.meta_base = 200 * 1024 * 1024          # metadata area inside the QM pool
    ctrl.engine_seed = args.seed
if args.mode in ("aware", "nocomp"):
    # nocomp: no read pays a latency, the range only enables the latency
    # statistics of critical reads (baseline for the bound check)
    ctrl.crit_ranges = [AddrRange(SPLIT, MEM_SIZE)]
if args.prio:
    ctrl.crit_ranges = [AddrRange(SPLIT, MEM_SIZE)]
    ctrl.crit_priority = True
    ctrl.qos_priorities = 2
system.mem_ctrl = ctrl
system.system_port = system.membus.cpu_side_ports

system.workload = SEWorkload.init_compatible(args.crit.split()[0])
system.workload.pool_split = SPLIT
for cpu, p in zip(system.cpu, procs):
    cpu.workload = p
    cpu.createThreads()

root = Root(full_system=False, system=system)
m5.instantiate()
ev = m5.simulate()
print(f"Exiting @ tick {m5.curTick()} because {ev.getCause()}")
