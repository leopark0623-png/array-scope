#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace arrayscope {
using Matrix = std::vector<std::vector<int>>;
struct Config {
    int size = 4, cache = 2, bandwidth = 8;
    bool stalls = false, trace = false;
    std::string order = "row";
    std::vector<int> path;
};
struct Problem {
    int m, k, n;
    Matrix a, b;
};
struct Tile {
    int i, j, h, w;
    bool a_hit, b_hit;
    int begin, end, a_cycles, b_cycles, store_cycles;
};
struct Stats {
    int cycles = 0, compute = 0, stall = 0, load = 0, store = 0;
    int macs = 0, hits = 0, misses = 0, read_bytes = 0, write_bytes = 0;
};
struct Plan {
    Stats stats;
    std::vector<Tile> tiles;
};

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
    if (cfg.trace && std::int64_t(s.cycles) * d * d > 2000000)
        throw std::invalid_argument("trace exceeds 2000000 cell slots; reduce shape or disable trace");
    return plan;
}

struct Token {
    int q = -1, value = 0;
};
struct PE {
    Token east, south;
    std::int32_t sum = 0;
    int count = 0;
};

// Each tick reads only the previous cycle's links. Walking backwards avoids
// copying a full grid and prevents a token crossing two links on one tick.
class Mesh {
    int size;
    std::vector<PE> grid;
public:
    explicit Mesh(int d) : size(d), grid(d*d) {}
    void clear() { std::fill(grid.begin(), grid.end(), PE{}); }
    const std::vector<PE>& cells() const { return grid; }
    int tick(const Problem& p, const Tile& t, int step) {
        int active = 0;
        for (int r = t.h - 1; r >= 0; --r) {
            for (int c = t.w - 1; c >= 0; --c) {
                int z = r * size + c;
                auto& pe = grid[z];
                int u = step - r, v = step - c;
                pe.east = c ? grid[z-1].east :
                    (0 <= u && u < p.k ? Token{u, p.a[t.i+r][u]} : Token{});
                pe.south = r ? grid[z-size].south :
                    (0 <= v && v < p.k ? Token{v, p.b[v][t.j+c]} : Token{});
                if (pe.east.q != pe.south.q) throw std::logic_error("unpaired operands");
                if (pe.east.q < 0) continue;
                if (pe.count != pe.east.q) throw std::logic_error("skipped or replayed product");
                pe.sum += pe.east.value * pe.south.value;
                ++pe.count;
                ++active;
            }
        }
        return active;
    }
    void retire(const Tile& t, Matrix& out, int depth) const {
        for (int r = 0; r < t.h; ++r)
            for (int c = 0; c < t.w; ++c) {
                const auto& pe = grid[r*size+c];
                if (pe.count != depth) throw std::logic_error("incomplete output");
                out[t.i+r][t.j+c] = pe.sum;
            }
    }
};

template<class Observer>
Matrix execute(const Problem& p, const Config& cfg, Plan& plan, Observer observe) {
    Matrix out(p.m, std::vector<int>(p.n));
    Mesh mesh(cfg.size);
    int cycle = 0;
    plan.stats.macs = 0;
    for (int id = 0; id < int(plan.tiles.size()); ++id) {
        const auto& t = plan.tiles[id];
        mesh.clear();
        auto idle = [&](const char* phase, int clocks) {
            if (cfg.trace)
                for (int x = 0; x < clocks; ++x) observe(cycle+x, phase, id, -1, nullptr);
            cycle += clocks;
        };
        idle("loadA", t.a_cycles);
        idle("loadB", t.b_cycles);
        for (int step = 0; step < p.k + t.h + t.w - 2; ++step) {
            if (cfg.stalls && step % 5 == 2) {
                if (cfg.trace) observe(cycle, "stall", id, step, nullptr);
                ++cycle;  // Clock enable low: keep every register, including operands.
            }
            plan.stats.macs += mesh.tick(p, t, step);
            if (cfg.trace) observe(cycle, "mac", id, step, &mesh);
            ++cycle;
        }
        mesh.retire(t, out, p.k);
        idle("store", t.store_cycles);
        if (cycle != t.end) throw std::logic_error("schedule drift");
    }
    if (plan.stats.macs != p.m*p.k*p.n) throw std::logic_error("work mismatch");
    return out;
}
} // namespace arrayscope
