#pragma once
#ifdef ARRAYSCOPE_ISOLATION
#include "operand_isolation.hpp"
#endif
#ifdef ARRAYSCOPE_RESIDUE22
#include "residue22.hpp"
#endif
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace arrayscope {
using Matrix = std::vector<std::vector<int>>;
#ifdef ARRAYSCOPE_ISOLATION
enum class TilePins { Direct, Clear, Carry };
#endif
struct Config {
#ifdef ARRAYSCOPE_FLIGHT
    int sum_guard = 0;
    int check_advance = 0;
    int check_inputs = 0;
    bool read_bypass = false, register_read = false;
    int sample_ready = 0, decision_delay = 0, start_mask = -1;
    int latency_cut = -1, latency_shift = 0;
    int latency_cut2 = -1, latency_shift2 = 0;
    std::vector<int> launch_resets;
    bool panel_resets = false, response_reset = false;
    bool trace_retirement = false, register_free = false;
    std::string learn_phase, phase_recovery;
    bool learn_delay = false;
    bool adaptive_probe = false, guarded_probe = false, progress_probe = false;
    int phase_setup = 0; // clocks before the final launch gate
    int probe_wait = 0; // ordinal of a single predicted wait to override
    int avoid_phase = -1; // absolute clock modulo 64, final launch only
    std::string refill_after; // after the second response reset only
    int lookup_gaps[2] = {0, 0};
    int wait_after(int reads) const {
        // Both launch controllers can wait between up to three observations.
        return reads == 1 || reads == 2 ? lookup_gaps[reads-1] : 0;
    }
    bool valid_only = false, launch_rom = false, dense_rom = false, launch_dag = false;
    std::string launch_tree;
    char launch_choice = 0;
    bool skip_final_prefetch = false;
#endif
    int size = 4, cache = 2, bandwidth = 8, stage = 0;
    std::string response, response_ready = "1";
    int credits = 1, tags = 0;
    bool wire = false, audit_issue = false, rotate_slots = false;
    int lifetime = 0, sequence_bits = 0;
    int echo = 0, echo_delay = 0, echo_count = 1;
    std::string echo_policy = "batch";
    std::string sample_at = "accept";
    int refresh_budget = 0;
    int predict_from = -1, probe_every = 0, max_age = 0;
    int reset_budget = 0;
    std::vector<int> resets, defer_issue;
    std::string return_path;
    std::vector<int> latency;
    int banks = 0, skew_a = 0, skew_b = 0;
    bool split_words = false, align_reads = false;
    int copy_width = 0;
    std::string copy_order = "defer";
    bool stalls = false, trace = false;
    bool recycle = false, resume = false, replace = false, inspect = false, tap = false, audit_output = false;
    bool retain = false, prepare_pair = false, write_priority = false;
    int capacity = -1;
    std::vector<std::pair<int,int>> later_splits;
    int switch_cost = 0, retry_wait = 0, retry_ports = 1;
    std::string commit_ready = "1";
    int reset_at = -1, deny_read_at = -1;
    // Event-driven cancellation and a lookup indexed only by past transfers.
    struct Retry { int slots, stage, wait; };
    int reset_after = 0, read_bits = 0, repeat_after = 0;
    std::vector<Retry> retry_table;
    std::vector<std::vector<int>> retry_caps;
    std::string read_ready = "1", write_ready = "1";
    std::string order = "row";
#ifdef ARRAYSCOPE_ISOLATION
#ifdef ARRAYSCOPE_STREAM_PINS
    bool pin_bus = false, fair_bus = false;
    int reader_start = -1, reader_width = 1, producer_banks = 0;
    std::string reader_ready = "1";
    enum class OutputPort { Dedicated, WriteFirst, Fair };
    OutputPort output_port = OutputPort::Dedicated;
    bool commit_probe = false, observe_commit = false;
    std::string pack_banks;
    enum class BankTiming { Direct, Serial, Pipeline };
    BankTiming bank_timing = BankTiming::Direct;
    bool pack_ahead = false, guard_ahead = false;
    enum class PackPorts { Unlimited, Reread, Reuse };
    PackPorts pack_ports = PackPorts::Unlimited;
#endif
    TilePins tile_pins = TilePins::Direct;
    int reset_pins_before = -1;
#endif
    std::vector<int> path;
    bool scripted = false;
    std::vector<int> read_waits, write_waits;
    int check_store = 0;  // off, recompute, keep suffix
    int snapshot_extra = -1;  // disabled, or extra accepted byte exceptions
    int watch_address = 0;  // off, all, beat start, word start, clock, beat, local, shared
    int watch_store = 0;  // off, exact, indexed parity
};
struct Problem {
    int m, k, n;
    Matrix a, b;
};
struct Tile {
    int i, j, h, w;
    bool a_hit, b_hit;
    int begin, end, a_cycles, b_cycles, store_cycles;
    bool early_a = false, early_b = false;
    int first_mac() const { return begin + a_cycles + b_cycles; }
    int store_begin() const { return end - store_cycles; }
    int window() const { return store_begin() - first_mac(); }
};
struct Stats {
    int cycles = 0, compute = 0, stall = 0, load = 0, store = 0;
    int hidden = 0, peak = 0;
    int macs = 0, hits = 0, misses = 0, read_bytes = 0, write_bytes = 0;
};
struct Transfer {
    int begin, end, tile, bytes;
    char panel;  // A or B is a read for tile, C is a write.
    bool early;
};
struct Plan {
    std::vector<Transfer> transfers;
    Stats stats;
    std::vector<Tile> tiles;
};

// One tile of lookahead. Read whole panels only. An admitted request
// must fit both the staging SRAM and the preceding tile's idle bus window.
inline void overlap(const Problem& p, const Config& cfg, Plan& plan) {
    auto& stats = plan.stats;
    auto& bus = plan.transfers;
    int time = 0;
    for (int id = 0; id < int(plan.tiles.size()); ++id) {
        auto& t = plan.tiles[id];
        int duration = t.end - t.begin;
        int a = t.a_hit ? 0 : t.h * p.k, b = t.b_hit ? 0 : t.w * p.k;
        int window = id ? plan.tiles[id-1].window() : 0;
        int cursor = id ? plan.tiles[id-1].first_mac() : 0;
        bool fa = a && a <= cfg.stage && t.a_cycles <= window;
        bool fb = b && b <= cfg.stage && t.b_cycles <= window;
        if (fa && fb && (a+b > cfg.stage || t.a_cycles+t.b_cycles > window)) {
            // Maximize hidden beats. Break equal-duration ties toward fewer bytes, then A.
            if (t.a_cycles > t.b_cycles || (t.a_cycles == t.b_cycles && a <= b)) fb = false;
            else fa = false;
        }
        t.early_a = fa;
        t.early_b = fb;
        int saved = (fa ? t.a_cycles : 0) + (fb ? t.b_cycles : 0);
        stats.hidden += saved;
        stats.peak = std::max(stats.peak, (fa ? a : 0) + (fb ? b : 0));
        t.begin = time;
        t.end = time + duration - saved;
        // Append the preceding tile's store only after its lookahead reads.
        auto record = [&](int& clock, int ticks, int who, int bytes, char kind, bool early) {
            if (!ticks) return;
            if (!bus.empty() && bus.back().end > clock) throw std::logic_error("bus contention");
            bus.push_back({clock, clock+ticks, who, bytes, kind, early});
            clock += ticks;
        };
        if (fa) { record(cursor,t.a_cycles,id,a,'A',true); t.a_cycles = 0; }
        if (fb) { record(cursor,t.b_cycles,id,b,'B',true); t.b_cycles = 0; }
        if (id) {
            const auto& prev = plan.tiles[id-1];
            int start = prev.store_begin();
            record(start,prev.store_cycles,id-1,4*prev.h*prev.w,'C',false);
        }
        record(time,t.a_cycles,id,a,'A',false);
        record(time,t.b_cycles,id,b,'B',false);
        time = t.end;
    }
    const auto& last = plan.tiles.back();
    bus.push_back({last.store_begin(),time,int(plan.tiles.size())-1,4*last.h*last.w,'C',false});
    stats.load -= stats.hidden;  // Only exposed read cycles contribute to latency.
    stats.cycles = time;
}

// Cache metadata only. Tags for a row panel and a column panel never alias.
// A pair is reserved atomically: a missed A must not evict the requested B.
class PanelCache {
    int capacity;
    std::vector<int> oldest_first;
public:
    explicit PanelCache(int slots) : capacity(slots) {}
    std::pair<bool, bool> reserve(int row, int col) {
        const int a = row, b = -1 - col;
        auto take = [&](int tag) {
            auto pos = std::find(oldest_first.begin(), oldest_first.end(), tag);
            if (pos == oldest_first.end()) return false;
            oldest_first.erase(pos);
            return true;
        };
        bool ah = take(a);
        bool bh = take(b);
        while (int(oldest_first.size()) + 2 > capacity)
            oldest_first.erase(oldest_first.begin());
        oldest_first.push_back(a);
        oldest_first.push_back(b);
        return {ah, bh};
    }
};

inline Plan schedule(const Problem& p, const Config& cfg) {
    Plan plan;
    auto& s = plan.stats;
    const int d = cfg.size;
    PanelCache cache(cfg.cache);
    const auto clocks = [&](int bytes) { return (bytes + cfg.bandwidth - 1) / cfg.bandwidth; };
    auto issue = [&](int i, int j) {
        int h = std::min(d, p.m - i), w = std::min(d, p.n - j);
        auto [ah, bh] = cache.reserve(i, j);
        int a = ah ? 0 : h * p.k, b = bh ? 0 : w * p.k;
        int writes = 4 * h * w;
        int work = p.k + h + w - 2;
        const int holds = cfg.stalls ? (work + 2) / 5 : 0;
        int begin = s.cycles;
        s.hits += ah + bh;
        s.misses += (!ah) + (!bh);
        s.load += clocks(a) + clocks(b);
        s.read_bytes += a + b;
        s.write_bytes += writes;
        s.store += clocks(writes);
        s.compute += work;
        s.stall += holds;
        s.cycles = s.load + s.compute + s.stall + s.store;
        plan.tiles.push_back({i, j, h, w, ah, bh, begin, s.cycles,
                              clocks(a), clocks(b), clocks(writes)});
    };
    if (cfg.order == "custom") {
        const int cols = (p.n + d - 1) / d;
        const int total = ((p.m + d - 1) / d) * cols;
        if (int(cfg.path.size()) != total)
            throw std::invalid_argument("path must visit every output tile once");
        std::vector<bool> used(total);
        for (int id : cfg.path) {
            if (id < 0 || id >= total || used[id])
                throw std::invalid_argument("duplicate or out-of-range tile ID");
            used[id] = true;
            issue((id / cols) * d, (id % cols) * d);
        }
    } else if (cfg.order == "col") {
        for (int j = 0; j < p.n; j += d)
            for (int i = 0; i < p.m; i += d) issue(i, j);
    } else {
        for (int i = 0; i < p.m; i += d) {
            bool reverse = cfg.order == "snake" && (i / d) % 2;
            int last = (p.n - 1) / d * d;
            for (int j = 0; j < p.n; j += d) issue(i, reverse ? last - j : j);
        }
    }
    if (cfg.stage) overlap(p,cfg,plan);
    if (cfg.trace && std::int64_t(s.cycles) * d * d > 2000000)
        throw std::invalid_argument("trace exceeds 2000000 cell slots; reduce shape or disable trace");
    return plan;
}

// A packed lookahead buffer. The current tile holds the completed bank
// by logical remapping into the cache. Only the next tile consumes stage bytes.
struct Panels {
    std::vector<std::int8_t> a, b;
    int size() const { return int(a.size() + b.size()); }
    void beat(const Problem& p, const Tile& next, int width) {
        int na = next.early_a ? next.h * p.k : 0;
        int nb = next.early_b ? next.w * p.k : 0;
        if (int(a.size()) < na) {
            int end = std::min(na, int(a.size()) + width);
            for (int x = int(a.size()); x < end; ++x)
                a.push_back(p.a[next.i + x/p.k][x%p.k]);
        } else if (int(b.size()) < nb) {
            int end = std::min(nb, int(b.size()) + width);
            for (int x = int(b.size()); x < end; ++x)
                b.push_back(p.b[x/next.w][next.j + x%next.w]);
        }
    }
    void ready(const Problem& p, const Tile& t) const {
        if (int(a.size()) != (t.early_a ? t.h*p.k : 0) ||
            int(b.size()) != (t.early_b ? t.w*p.k : 0))
            throw std::logic_error("incomplete staged input");
    }
};

struct Token {
    int q = -1, value = 0;
#ifdef ARRAYSCOPE_FLIGHT
    int issued = -1; // Simulation label travelling with the bank operand.
    std::int32_t original_lane = -1; // Stamped before response routing in mode 3.
#endif
};
struct PE {
#ifdef ARRAYSCOPE_ISOLATION
    MultiplierInputs pins;
#endif
    Token east, south;
#ifdef ARRAYSCOPE_RESIDUE22
    Residue22 sum{};
#else
    std::int32_t sum = 0;
#endif
    int count = 0;
};

// Each tick reads only the previous cycle's links. Walking backwards avoids
// copying a full grid and prevents a token crossing two links on one tick.
class Mesh {
    int size;
    std::vector<PE> grid;
    // Optional samples of the exact tokens presented to the boundary registers.
    std::vector<Token> ingress;
public:
    explicit Mesh(int d, bool tap=false) : size(d), grid(d*d), ingress(tap ? 2*d : 0) {}
#ifdef ARRAYSCOPE_ISOLATION
private:
    Isolation mode = Isolation::Direct;
public:
    Mesh(int d, Isolation policy, bool tap=false) : Mesh(d,tap) { mode = policy; }

    // Only the multiplier data survives a soft boundary, even in inactive cells.
    void begin_tile(bool carry) {
        if (!carry) return clear();
        if (mode != Isolation::Hold) throw std::logic_error("carry requires Hold");
        for (auto& pe : grid) {
            const auto old = pe.pins;
            pe = PE{};
            pe.pins.left = old.left;
            pe.pins.right = old.right;
        }
    }
#endif
    const std::vector<Token>& boundary() const { return ingress; }
    void clear() { std::fill(grid.begin(), grid.end(), PE{}); }
    const std::vector<PE>& cells() const { return grid; }
    int tick(const Problem& p, const Tile& t, int step, const Panels& inputs) {
        return advance(t,step,p.k,
            [&](int r,int u) { return t.early_a ? inputs.a[r*p.k+u] : p.a[t.i+r][u]; },
            [&](int v,int c) { return t.early_b ? inputs.b[v*t.w+c] : p.b[v][t.j+c]; });
    }

    // No reference to backing memory crosses this interface.
    int tick_cached(int depth, const Tile& t, int step, const Panels& inputs) {
        return advance(t,step,depth,
            [&](int r,int u) { return int(inputs.a[r*depth+u]); },
            [&](int v,int c) { return int(inputs.b[v*t.w+c]); });
    }

    // Inputs have already been checked against the packed wavefront contract.
    int tick_pins(const Tile& t, int step, const std::vector<Token>& lanes) {
        return propagate(t,step,
            [&](int r,int) { return lanes.at(r); },
            [&](int c,int) { return lanes.at(size+c); });
    }

private:
    template<class Left, class Top>
    int advance(const Tile& t, int step, int depth, Left left, Top top) {
        return propagate(t,step,
            [&](int r,int u) { return 0 <= u && u < depth ? Token{u, left(r,u)} : Token{}; },
            [&](int c,int v) { return 0 <= v && v < depth ? Token{v, top(v,c)} : Token{}; });
    }

    template<class West, class North>
    int propagate(const Tile& t, int step, West west_input, North north_input) {
        int active = 0;
        std::fill(ingress.begin(), ingress.end(), Token{});
        for (int r = t.h - 1; r >= 0; --r) {
            for (int c = t.w - 1; c >= 0; --c) {
                int z = r * size + c;
                auto& pe = grid[z];
                const Token west = c ? grid[z-1].east : west_input(r,step-r);
                const Token north = r ? grid[z-size].south : north_input(c,step-c);
                if (!ingress.empty()) {
                    if (!c) ingress[r] = west;
                    if (!r) ingress[size+c] = north;
                }
                pe.east = west;
                pe.south = north;
                if (pe.east.q != pe.south.q) throw std::logic_error("unpaired operands");
#ifdef ARRAYSCOPE_ISOLATION
                pe.pins.drive(mode, west.q >= 0, west.value, north.value);
#endif
                if (pe.east.q < 0) continue;
                if (pe.count != pe.east.q) throw std::logic_error("skipped or replayed product");
#ifdef ARRAYSCOPE_RESIDUE22
                if (pe.count >= 128) throw std::logic_error("22-bit accumulator depth exceeded");
#endif
#ifdef ARRAYSCOPE_ISOLATION
                if (pe.pins.add) pe.sum += pe.pins.left * pe.pins.right;
#else
                pe.sum += pe.east.value * pe.south.value;
#endif
                ++pe.count;
                ++active;
            }
        }
        return active;
    }
public:
    template<class Emit>
    void retire_to(const Tile& t, int depth, Emit emit) const {
        for (int r = 0; r < t.h; ++r)
            for (int c = 0; c < t.w; ++c) {
                const auto& pe = grid[r*size+c];
                if (pe.count != depth) throw std::logic_error("incomplete output");
                emit(t.i+r,t.j+c,pe);
            }
    }
    void retire(const Tile& t, Matrix& out, int depth) const {
        retire_to(t,depth,[&](int i,int j,const PE& pe) { out[i][j] = pe.sum; });
    }
};

template<class Observer>
Matrix execute(const Problem& p, const Config& cfg, Plan& plan, Observer observe) {
    Matrix out(p.m, std::vector<int>(p.n));
#ifdef ARRAYSCOPE_ISOLATION
    const bool inspect_pins = cfg.tile_pins != TilePins::Direct;
    Mesh mesh(cfg.size, inspect_pins ? Isolation::Hold : Isolation::Direct);
    const Mesh* idle_state = inspect_pins ? &mesh : nullptr;
#else
    Mesh mesh(cfg.size);
    const Mesh* idle_state = nullptr;
#endif
    int cycle = 0;
    plan.stats.macs = 0;
    Panels staged;
    int occupied = 0, hidden = 0;
    for (int id = 0; id < int(plan.tiles.size()); ++id) {
        const auto& t = plan.tiles[id];
#ifdef ARRAYSCOPE_ISOLATION
        mesh.begin_tile(cfg.tile_pins == TilePins::Carry && id != cfg.reset_pins_before);
        if (cfg.trace && inspect_pins) observe(cycle, "begin", id, -1, idle_state);
#else
        mesh.clear();
#endif
        staged.ready(p,t);
        Panels inputs = std::move(staged);
        staged = Panels{};
        auto prefetch = [&]() {
            if (!cfg.stage || id + 1 == int(plan.tiles.size())) return;
            int prior = staged.size();
            staged.beat(p, plan.tiles[id+1], cfg.bandwidth);
            if (staged.size() > cfg.stage) throw std::logic_error("staging overflow");
            occupied = std::max(occupied, staged.size());
            hidden += staged.size() > prior;
        };
        auto idle = [&](const char* phase, int clocks) {
            if (cfg.trace)
                for (int x = 0; x < clocks; ++x) observe(cycle+x, phase, id, -1, idle_state);
            cycle += clocks;
        };
        idle("loadA", t.a_cycles);
        idle("loadB", t.b_cycles);
        for (int step = 0; step < p.k + t.h + t.w - 2; ++step) {
            if (cfg.stalls && step % 5 == 2) {
                if (cfg.trace) observe(cycle, "stall", id, step, idle_state);
                prefetch();
                ++cycle;  // Clock enable low: keep every register, including operands.
            }
            plan.stats.macs += mesh.tick(p, t, step, inputs);
            prefetch();
            if (cfg.trace) observe(cycle, "mac", id, step, &mesh);
            ++cycle;
        }
        mesh.retire(t, out, p.k);
        idle("store", t.store_cycles);
        if (cycle != t.end) throw std::logic_error("schedule drift");
    }
#ifdef ARRAYSCOPE_ISOLATION
    if (inspect_pins) {
        mesh.clear();
        if (cfg.trace) observe(cycle, "end", -1, -1, idle_state);
    }
#endif
    if (hidden != plan.stats.hidden || occupied != plan.stats.peak)
        throw std::logic_error("staging accounting mismatch");
    if (plan.stats.macs != p.m*p.k*p.n) throw std::logic_error("work mismatch");
    return out;
}
} // namespace arrayscope
