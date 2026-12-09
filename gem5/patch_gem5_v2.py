#!/usr/bin/env python3
"""gem5 v25.1 patch v2 (apply on top of patch v1).
 - SEWorkload.pool_split: split physical memory into two page pools
 - Process.mem_pool: choose the pool a process allocates from
 - MemCtrl: address-based critical regions (crit_ranges), optional priority for
   critical requests (crit_priority), compression-engine side traffic
   (metadata misses, relocation on write overflow), and read-latency histograms."""
import os, sys
root = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else '~/gem5/src')

def edit(rel, pairs):
    p = os.path.join(root, rel); s = open(p).read()
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) >= 1, (rel, old[:60], s.count(old))
        s = s.replace(old, new)
    open(p, 'w').write(s); print('patched', rel)

# ---------------- SE workload: two page pools ----------------
edit('sim/Workload.py', [(
'''    cxx_class = "gem5::SEWorkload"
    abstract = True
''',
'''    cxx_class = "gem5::SEWorkload"
    abstract = True

    pool_split = Param.Addr(
        0,
        "If non-zero, split memory at this address into two page pools "
        "(pool 0 below, pool 1 above)",
    )
''')])

edit('sim/se_workload.hh', [(
'''    MemPools memPools;
''',
'''    MemPools memPools;
    Addr poolSplit = 0;
''')])

edit('sim/se_workload.cc', [
('''    Workload(p), memPools(page_shift)
{}''',
'''    Workload(p), memPools(page_shift)
{
    poolSplit = p.pool_split;
}'''),
('''    memPools.populate(memories);''',
'''    if (poolSplit) {
        AddrRangeList split;
        for (const auto &r : memories) {
            if (r.contains(poolSplit) && r.start() != poolSplit) {
                split.push_back(AddrRange(r.start(), poolSplit));
                split.push_back(AddrRange(poolSplit, r.end()));
            } else {
                split.push_back(r);
            }
        }
        memories = split;
    }
    memPools.populate(memories);''')])

# ---------------- Process: choose a pool ----------------
edit('sim/Process.py', [(
'''    kvmInSE = Param.Bool("false", "initialize the process for KvmCPU in SE")
''',
'''    kvmInSE = Param.Bool("false", "initialize the process for KvmCPU in SE")
    mem_pool = Param.Int(0, "physical page pool this process allocates from")
''')])

edit('sim/process.hh', [(
'''    bool zeroPages;
''',
'''    bool zeroPages;

    // physical page pool used for this process
    int memPool = 0;
''')])

edit('sim/process.cc', [
('''    _tgid = params.pid;
''',
'''    _tgid = params.pid;
    memPool = params.mem_pool;
'''),
('''    const Addr paddr = seWorkload->allocPhysPages(npages);''',
'''    const Addr paddr = seWorkload->allocPhysPages(npages, memPool);'''),
('''        new_paddr = seWorkload->allocPhysPages(1);''',
'''        new_paddr = seWorkload->allocPhysPages(1, memPool);''')])

# ---------------- Memory controller ----------------
edit('mem/MemCtrl.py', [(
'''    crit_requestor_prefix = Param.String("", "Requestors whose name starts with this prefix are critical and bypass the compression engine")
''',
'''    crit_requestor_prefix = Param.String("", "Requestors whose name starts with this prefix are critical and bypass the compression engine")
    crit_ranges = VectorParam.AddrRange([], "Physical address ranges of critical memory (bypass the compression engine)")
    crit_priority = Param.Bool(False, "Serve critical requests in the highest QoS priority queue (needs qos_priorities >= 2)")
    meta_miss_rate = Param.Float(0.0, "Probability that a compressed read needs an extra metadata DRAM read")
    overflow_rate = Param.Float(0.0, "Probability that a compressed write overflows and triggers relocation traffic")
    reloc_lines = Param.Unsigned(4, "64-byte lines read and written per relocation")
    meta_base = Param.Addr(0, "Base address of the compression metadata area")
    engine_seed = Param.UInt64(1, "Seed of the compression engine random generator")
''')])

edit('mem/mem_ctrl.hh', [
('''    const Tick decompLatency;
    const std::string critPrefix;
    Tick compressionLatency(PacketPtr pkt);
''',
'''    const Tick decompLatency;
    const std::string critPrefix;
    Tick compressionLatency(PacketPtr pkt);

    /** Patch v2: address-based critical regions and engine traffic */
    const std::vector<AddrRange> critRanges;
    const bool critPriority;
    const double metaMissRate;
    const double overflowRate;
    const unsigned relocLines;
    const Addr metaBase;
    uint64_t rngState;
    const RequestorID engineRequestorId;
    std::deque<PacketPtr> engineGarbage;
    bool isCritical(PacketPtr pkt);
    double nextRand();
    bool injectEngine(Addr addr, bool is_write);
    void engineTraffic(Addr addr, bool is_write);
    Tick readExtraLatency(MemPacket *mem_pkt);
'''),
('''        statistics::Scalar critBypassReads;
        statistics::Scalar compressedReads;
''',
'''        statistics::Scalar critBypassReads;
        statistics::Scalar compressedReads;
        statistics::Scalar engineMetaReads;
        statistics::Scalar engineRelocReads;
        statistics::Scalar engineRelocWrites;
        statistics::Scalar engineDropped;
        statistics::Histogram critReadLat;
        statistics::Histogram ncReadLat;
''')])

edit('mem/mem_ctrl.cc', [
# constructor
('''    decompLatency(p.decomp_latency),
    critPrefix(p.crit_requestor_prefix),
''',
'''    decompLatency(p.decomp_latency),
    critPrefix(p.crit_requestor_prefix),
    critRanges(p.crit_ranges),
    critPriority(p.crit_priority),
    metaMissRate(p.meta_miss_rate),
    overflowRate(p.overflow_rate),
    relocLines(p.reloc_lines),
    metaBase(p.meta_base),
    rngState(p.engine_seed ? p.engine_seed : 1),
    engineRequestorId(p.system->getRequestorId(this, "engine")),
'''),
# recvTimingReq: remember engine info, optional critical priority
('''    // run the QoS scheduler and assign a QoS priority value to the packet
    qosSchedule( { &readQueue, &writeQueue }, burst_size, pkt);
''',
'''    // run the QoS scheduler and assign a QoS priority value to the packet
    qosSchedule( { &readQueue, &writeQueue }, burst_size, pkt);

    // patch v2: critical requests go to the highest priority queue
    const bool pkt_critical = isCritical(pkt);
    if (critPriority && numPriorities() > 1)
        pkt->qosValue(pkt_critical ? numPriorities() - 1 : 0);
    const bool engine_on = (metaMissRate > 0 || overflowRate > 0) &&
        !pkt_critical;
    const Addr engine_addr = pkt->getAddr();
    const bool engine_write = pkt->isWrite();
'''),
('''    return true;
}

void
MemCtrl::processRespondEvent(''',
'''    if (engine_on)
        engineTraffic(engine_addr, engine_write);

    return true;
}

void
MemCtrl::processRespondEvent('''),
# response path: record latency
('''accessAndRespond(mem_pkt->pkt, frontendLatency + backendLatency +
                             compressionLatency(mem_pkt->pkt),''',
'''accessAndRespond(mem_pkt->pkt, frontendLatency + backendLatency +
                             readExtraLatency(mem_pkt),'''),
# engine packets never go back to a requestor
('''    DPRINTF(MemCtrl, "Responding to Address %#x.. \\n", pkt->getAddr());
''',
'''    DPRINTF(MemCtrl, "Responding to Address %#x.. \\n", pkt->getAddr());

    // patch v2: internal compression-engine traffic is timing only
    if (pkt->requestorId() == engineRequestorId) {
        engineGarbage.push_back(pkt);
        if (engineGarbage.size() > 512) {
            delete engineGarbage.front();
            engineGarbage.pop_front();
        }
        return;
    }
'''),
# replace v1 compressionLatency with v2 helpers
('''Tick
MemCtrl::compressionLatency(PacketPtr pkt)
{
    if (decompLatency == 0)
        return 0;
    if (!critPrefix.empty()) {
        const std::string name =
            system()->getRequestorName(pkt->requestorId());
        if (name.compare(0, critPrefix.size(), critPrefix) == 0) {
            stats.critBypassReads++;
            return 0;
        }
    }
    stats.compressedReads++;
    return decompLatency;
}
''',
'''bool
MemCtrl::isCritical(PacketPtr pkt)
{
    if (pkt->requestorId() == engineRequestorId)
        return false;
    for (const auto &r : critRanges) {
        if (r.contains(pkt->getAddr()))
            return true;
    }
    if (!critPrefix.empty()) {
        const std::string name =
            system()->getRequestorName(pkt->requestorId());
        if (name.compare(0, critPrefix.size(), critPrefix) == 0)
            return true;
    }
    return false;
}

Tick
MemCtrl::compressionLatency(PacketPtr pkt)
{
    if (decompLatency == 0 || pkt->requestorId() == engineRequestorId)
        return 0;
    if (isCritical(pkt)) {
        stats.critBypassReads++;
        return 0;
    }
    stats.compressedReads++;
    return decompLatency;
}

Tick
MemCtrl::readExtraLatency(MemPacket *mem_pkt)
{
    PacketPtr pkt = mem_pkt->pkt;
    if (pkt->requestorId() == engineRequestorId)
        return 0;
    const Tick extra = compressionLatency(pkt);
    const double lat_ns = double(curTick() - mem_pkt->entryTime +
                                 frontendLatency + backendLatency + extra)
                          / 1000.0;
    if (isCritical(pkt))
        stats.critReadLat.sample(lat_ns);
    else
        stats.ncReadLat.sample(lat_ns);
    return extra;
}

double
MemCtrl::nextRand()
{
    // xorshift64*: deterministic, so every run is repeatable
    rngState ^= rngState >> 12;
    rngState ^= rngState << 25;
    rngState ^= rngState >> 27;
    return double((rngState * 2685821657736338717ULL) >> 11) /
           double(1ULL << 53);
}

bool
MemCtrl::injectEngine(Addr addr, bool is_write)
{
    const uint32_t burst_size = dram->bytesPerBurst();
    const unsigned size = 64;
    const unsigned pkt_count = divCeil(size, burst_size);
    if (!dram->getAddrRange().contains(addr) ||
        (is_write ? writeQueueFull(pkt_count) : readQueueFull(pkt_count))) {
        stats.engineDropped++;
        return false;
    }
    RequestPtr req = std::make_shared<Request>(addr, size, 0,
                                               engineRequestorId);
    PacketPtr p = new Packet(req, is_write ? MemCmd::WriteReq :
                                             MemCmd::ReadReq);
    p->allocate();
    qosSchedule({ &readQueue, &writeQueue }, burst_size, p);
    if (critPriority && numPriorities() > 1)
        p->qosValue(0);
    if (is_write)
        addToWriteQueue(p, pkt_count, dram);
    else
        addToReadQueue(p, pkt_count, dram);
    if (!nextReqEvent.scheduled())
        schedule(nextReqEvent, curTick());
    return true;
}

void
MemCtrl::engineTraffic(Addr addr, bool is_write)
{
    const Addr page = addr & ~Addr(4095);
    if (!is_write) {
        // metadata of one 4 KB page is 64 B; a miss costs one DRAM read
        if (nextRand() < metaMissRate &&
            injectEngine(metaBase + ((page >> 12) << 6), false))
            stats.engineMetaReads++;
    } else if (nextRand() < overflowRate) {
        // the line no longer fits: move part of the page
        for (unsigned i = 0; i < relocLines; ++i) {
            if (injectEngine(page + ((i * 64) & 4095), false))
                stats.engineRelocReads++;
            if (injectEngine(page + (((i + relocLines) * 64) & 4095), true))
                stats.engineRelocWrites++;
        }
    }
}
'''),
# stats
('''    ADD_STAT(compressedReads, statistics::units::Count::get(),
             "DRAM reads that pay the decompression latency"),
''',
'''    ADD_STAT(compressedReads, statistics::units::Count::get(),
             "DRAM reads that pay the decompression latency"),
    ADD_STAT(engineMetaReads, statistics::units::Count::get(),
             "Extra DRAM reads for compression metadata misses"),
    ADD_STAT(engineRelocReads, statistics::units::Count::get(),
             "Extra DRAM reads for relocation after write overflow"),
    ADD_STAT(engineRelocWrites, statistics::units::Count::get(),
             "Extra DRAM writes for relocation after write overflow"),
    ADD_STAT(engineDropped, statistics::units::Count::get(),
             "Engine requests dropped because a queue was full"),
    ADD_STAT(critReadLat, statistics::units::Count::get(),
             "Latency of critical DRAM reads at the controller (ns)"),
    ADD_STAT(ncReadLat, statistics::units::Count::get(),
             "Latency of non-critical DRAM reads at the controller (ns)"),
'''),
('''    avgRdQLen.precision(2);
    avgWrQLen.precision(2);
''',
'''    avgRdQLen.precision(2);
    avgWrQLen.precision(2);
    critReadLat.init(100);
    ncReadLat.init(100);
''')])
print('patch v2 done')
