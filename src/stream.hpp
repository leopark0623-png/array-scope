#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {

// A single logical transfer spans arbitrarily many handshakes. The current
// beat is immutable until acceptance, including at the mesh/store boundary.
struct Beat {
    char panel = '-';
    int tile = -1, offset = 0;
    bool early = false;
    std::vector<int> bytes;
    bool valid() const { return panel != '-'; }
};

struct Sample {
    const char* phase;
    int tile, step, fill;
    bool ready;
    Beat beat;
};

struct StreamStats {
    int cycles = 0, blocked = 0, read_bytes = 0, write_bytes = 0;
    int prefetched = 0, peak = 0, drain = 0, resets = 0, resumed = 0;
};

class Stream {
    struct Restart {};
    const Problem& p;
    const Config& cfg;
    const std::vector<Tile>& tiles;
    StreamStats s;
    std::vector<Sample> log;
    int payload = 0;
    Beat port;
    Panels staged;

    bool handshake() const {
        if (!port.valid()) return false;
        const auto& pattern = port.panel == 'C' ? cfg.write_ready : cfg.read_ready;
        return pattern[s.cycles % pattern.size()] == '1';
    }

    void record(const char* phase, int id, int step, bool accepted) {
        if (cfg.trace) {
            payload += int(port.bytes.size());
            if (s.cycles >= 100000 || payload > 2000000)
                throw std::invalid_argument("stream trace limit exceeded");
            log.push_back({phase,id,step,staged.size(),accepted,port});
        }
        ++s.cycles;
        if (port.valid() && !accepted) ++s.blocked;
        if (accepted) port = Beat{};
    }

    // Sample reset before any other action at this edge.
    void edge() {
        if (s.cycles != cfg.reset_at) return;
        port = Beat{};
        staged = Panels{};
        ++s.resets;
        record("reset",-1,-1,false);
        throw Restart{};
    }

    // Strict A then B issue. Only a complete next beat has to fit, even
    // when its panel cannot finish during this tile. No ready lookahead.
    void request(int id, const Panels& partial, bool early) {
        if (port.valid() || id == int(tiles.size())) return;
        const auto& t = tiles[id];
        int a = t.a_hit ? 0 : t.h*p.k;
        int b = t.b_hit ? 0 : t.w*p.k;
        bool left = int(partial.a.size()) < a;
        int start = int(left ? partial.a.size() : partial.b.size());
        int count = std::min(cfg.bandwidth, (left ? a : b)-start);
        if (count <= 0 || (early && count + partial.size() > cfg.stage)) return;
        port = {left ? 'A' : 'B', id, start, early, {}};
        for (int x = start; x < start + count; ++x)
            port.bytes.push_back(left ? p.a[t.i+x/p.k][x%p.k] : p.b[x/t.w][t.j+x%t.w]);
    }

    void read(Panels& dest, const char* phase, int id, int step) {
        bool fire = handshake();
        if (fire) {
            auto& v = port.panel == 'A' ? dest.a : dest.b;
            if (port.tile != id + int(port.early) || port.offset != int(v.size()))
                throw std::logic_error("read discontinuity");
            for (int x : port.bytes) v.push_back(std::int8_t(x));
            s.read_bytes += int(port.bytes.size());
            if (port.early) {
                s.prefetched += int(port.bytes.size());
                s.peak = std::max(s.peak,dest.size());
                if (dest.size() > cfg.stage) throw std::logic_error("stage overflow");
            }
        }
        record(phase,id,step,fire);
    }

    // Retire only bytes accepted by the sink. A beat may split an INT32.
    void write(int id, const Matrix& sums, Matrix& output) {
        const auto& t = tiles[id];
        const int length = 4*t.h*t.w;
        std::vector<int> received;
        while (int(received.size()) < length) {
            edge();
            if (!port.valid()) {
                int start = int(received.size());
                port = {'C',id,start,false,{}};
                for (int x=start; x<std::min(start+cfg.bandwidth,length); ++x) {
                    std::uint32_t word = sums[t.i+(x/4)/t.w][t.j+(x/4)%t.w];
                    port.bytes.push_back((word >> (8*(x%4))) & 255u);
                }
            }
            bool fire = handshake();
            if (fire) {
                received.insert(received.end(),port.bytes.begin(),port.bytes.end());
                s.write_bytes += int(port.bytes.size());
            }
            record("store",id,-1,fire);
        }
        for (int x=0; x<length; x+=4) {
            std::int64_t v = 0;
            for (int i=3;i>=0;--i) v = 256*v + received[x+i];
            if (v >= (1LL<<31)) v -= (1LL<<32);
            output[t.i+(x/4)/t.w][t.j+(x/4)%t.w] = int(v);
        }
    }

    Matrix attempt() {
        Matrix sums(p.m, std::vector<int>(p.n)), out = sums;
        Mesh mesh(cfg.size);
        for (int id=0;id<int(tiles.size());++id) {
            edge();  // Reset precedes promotion and resume accounting.
            Tile t = tiles[id];
            Panels inputs = std::move(staged);
            staged = Panels{};
            // A remapped prefix now occupies the demand cache slot.
            t.early_a = !t.a_hit;
            t.early_b = !t.b_hit;
            s.resumed += int(!inputs.a.empty() && int(inputs.a.size()) < t.h*p.k)
                       + int(!inputs.b.empty() && int(inputs.b.size()) < t.w*p.k);
            while (true) {
                request(id,inputs,false);
                if (!port.valid()) break;
                edge();
                read(inputs,"load",id,-1);
            }
            inputs.ready(p,t);
            mesh.clear();
            for (int step=0;step<p.k+t.h+t.w-2;++step) {
                if (cfg.stalls && step%5 == 2) {
                    edge();
                    request(id+1,staged,true);
                    read(staged,"stall",id,step);
                }
                edge();
                request(id+1,staged,true);
                mesh.tick(p,t,step,inputs);
                read(staged,"mac",id,step);
            }
            mesh.retire(t,sums,p.k);
            // Store has priority over new reads, never over a held offer.
            while (port.valid()) {
                edge();
                ++s.drain;
                read(staged,"drain",id,-1);
            }
            write(id,sums,out);
        }
        return out;
    }

public:
    Stream(const Problem& problem, const Config& config, const Plan& plan)
        : p(problem), cfg(config), tiles(plan.tiles) {}

    Matrix run() {
        try { return attempt(); }
        catch (const Restart&) { return attempt(); }
    }

    void report(std::ostream& o) const {
        o << std::boolalpha
          << R"({"policy":"resume","stage":)" << cfg.stage
          << R"(,"bandwidth":)" << cfg.bandwidth << R"(,"read_ready":")" << cfg.read_ready
          << R"(","write_ready":")" << cfg.write_ready << R"(","reset_at":)" << cfg.reset_at
          << R"(,"size":)" << cfg.size << R"(,"cache":)" << cfg.cache
          << R"(,"stalls":)" << cfg.stalls << R"(,"order":")" << cfg.order
          << R"(","m":)" << p.m << R"(,"k":)" << p.k << R"(,"n":)" << p.n
          << R"(,"stats":{"cycles":)" << s.cycles << R"(,"blocked":)" << s.blocked
          << R"(,"drain":)" << s.drain << R"(,"prefetched":)" << s.prefetched
          << R"(,"peak_bytes":)" << s.peak << R"(,"resumed":)" << s.resumed
          << R"(,"read_bytes":)" << s.read_bytes << R"(,"write_bytes":)" << s.write_bytes
          << R"(,"resets":)" << s.resets << R"(},"origins":[)";
        for (const auto& t : tiles) {
            if (&t != &tiles.front()) o << ',';
            o << '[' << t.i << ',' << t.j << ']';
        }
        o << R"(],"trace":[)";
        const char* digits = "0123456789abcdef";
        int tick=0;
        for (const auto& f : log) {
            if (tick) o << ',';
            const auto& b = f.beat;
            o << R"({"cycle":)" << tick++ << R"(,"phase":")" << f.phase
              << R"(","tile":)" << f.tile << R"(,"step":)" << f.step
              << R"(,"fill":)" << f.fill << R"(,"valid":)" << b.valid()
              << R"(,"ready":)" << f.ready << R"(,"panel":")" << b.panel
              << R"(","target":)" << b.tile << R"(,"offset":)" << b.offset
              << R"(,"early":)" << b.early << R"(,"data":")";
            for (int x : b.bytes) o << digits[(x&255)>>4] << digits[x&15];
            o << R"("})";
        }
        o << ']';
    }
};
} // namespace arrayscope
