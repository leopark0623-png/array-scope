#pragma once
#include "sink.hpp"
#include <ostream>

namespace arrayscope {

// A single logical transfer spans arbitrarily many handshakes. The current
// beat is immutable until acceptance, including at the mesh/store boundary.
struct Beat {
    char panel = '-';
    int tile = -1, offset = 0;
    bool early = false;
    std::vector<int> bytes;
    int generation = 0;
    bool valid() const { return panel != '-'; }
};

struct Sample {
    const char* phase;
    int tile, step, fill;
    bool ready;
    Beat beat;
    int generation, pending, visible;
};

struct StreamStats {
    int cycles = 0, blocked = 0, read_bytes = 0, write_bytes = 0;
    int prefetched = 0, peak = 0, drain = 0, resets = 0, resumed = 0;
};

class Stream {
    struct Restart {};
    Problem p;
    OutputSink sink;
    int discarded = 0;
    const Config& cfg;
    std::vector<Tile> tiles;
    StreamStats s;
    std::vector<Sample> log;
    int payload = 0;
    Beat port;
    Panels staged;

    // Ordinals advance only on acceptance. A pending early beat keeps its
    // delay counter when the mesh stops and the port starts draining.
    std::size_t read_index = 0, write_index = 0;
    int held = 0;

    bool handshake() {
        if (!port.valid()) return false;
        if (cfg.scripted) {
            bool write = port.panel == 'C';
            auto& index = write ? write_index : read_index;
            const auto& waits = write ? cfg.write_waits : cfg.read_waits;
            if (held < waits.at(index)) {
                ++held;
                return false;
            }
            held = 0;
            ++index;
            return true;
        }
        const auto& pattern = port.panel == 'K' ? cfg.commit_ready :
                              port.panel == 'C' ? cfg.write_ready : cfg.read_ready;
        return pattern[s.cycles % pattern.size()] == '1';
    }

    void record(const char* phase, int id, int step, bool accepted) {
        if (cfg.trace) {
            payload += int(port.bytes.size());
            if (s.cycles >= 100000 || payload > 2000000)
                throw std::invalid_argument("stream trace limit exceeded");
            log.push_back({phase,id,step,staged.size(),accepted,port,s.resets,
                           sink.buffered(),sink.visible()});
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
        discarded += sink.abort(s.resets);
        record("reset",-1,-1,false);
        ++s.resets;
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
        port = {left ? 'A' : 'B', id, start, early, {}, s.resets};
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
    void write(int id, const Matrix& sums) {
        const auto& t = tiles[id];
        const int length = 4*t.h*t.w;
        int sent = 0;
        while (sent < length) {
            edge();
            if (!port.valid()) {
                int start = sent;
                port = {'C',id,start,false,{},s.resets};
                for (int x=start; x<std::min(start+cfg.bandwidth,length); ++x) {
                    std::uint32_t word = sums[t.i+(x/4)/t.w][t.j+(x/4)%t.w];
                    port.bytes.push_back((word >> (8*(x%4))) & 255u);
                }
            }
            bool fire = handshake();
            if (fire) {
                sink.accept(port.generation,port.tile,port.offset,port.bytes);
                sent += int(port.bytes.size());
                s.write_bytes += int(port.bytes.size());
            }
            record("store",id,-1,fire);
        }
    }

    // In replacement mode even a completed final beat is provisional.
    void publish() {
        if (!cfg.replace) {
            sink.commit(s.resets);
            return;
        }
        port = {'K',-1,0,false,{},s.resets};
        do {
            edge();
            bool fire = handshake();
            if (fire) sink.commit(port.generation);
            record("commit",-1,-1,fire);
        } while (port.valid());
    }

    Matrix attempt() {
        sink.begin(s.resets,p.m,p.n,tiles);
        Matrix sums(p.m, std::vector<int>(p.n));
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
            write(id,sums);
        }
        publish();
        return sink.snapshot();
    }

public:
    Stream(const Problem& problem, const Config& config, const Plan& plan)
        : p(problem), cfg(config), tiles(plan.tiles) {}

    const std::vector<Sample>& samples() const { return log; }
    const StreamStats& stats() const { return s; }

    Matrix run(const Problem* replacement) {
        if (cfg.replace != (replacement != nullptr))
            throw std::logic_error("missing or unexpected replacement");
        if (cfg.scripted) {
            if (replacement || cfg.reset_at >= 0)
                throw std::invalid_argument("delay replay requires a single uninterrupted job");
            Matrix result = attempt();
            if (read_index != cfg.read_waits.size() || write_index != cfg.write_waits.size())
                throw std::logic_error("unused beat delays");
            return result;
        }
        try { return attempt(); }
        catch (const Restart&) {
            if (replacement) {
                p = *replacement;
                Config cold = cfg;
                cold.stage = 0;
                cold.trace = false;
                tiles = schedule(p,cold).tiles;
            }
            return attempt();
        }
    }

    void report(std::ostream& o) const {
        o << std::boolalpha
          << R"({"policy":"resume","stage":)" << cfg.stage
          << R"(,"bandwidth":)" << cfg.bandwidth;
        if (cfg.scripted) {
            auto emit = [&](const std::vector<int>& waits) {
                o << '[';
                for (std::size_t i=0; i<waits.size(); ++i) o << (i ? "," : "") << waits[i];
                o << ']';
            };
            o << R"(,"read_waits":)";
            emit(cfg.read_waits);
            o << R"(,"write_waits":)";
            emit(cfg.write_waits);
        } else {
            o << R"(,"read_ready":")" << cfg.read_ready
              << R"(","write_ready":")" << cfg.write_ready << '"';
        }
        o << R"(,"reset_at":)" << cfg.reset_at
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
        o << ']';
        if (cfg.replace)
            o << R"(,"transaction":{"generation":)" << sink.visible()
              << R"(,"commit_ready":")" << cfg.commit_ready
              << R"(","commit_cycle":)" << s.cycles-1
              << R"(,"discarded_bytes":)" << discarded
              << R"(,"committed_bytes":)" << 4*p.m*p.n << '}';
        o << R"(,"trace":[)";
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
            o << '"';
            if (cfg.replace)
                o << R"(,"generation":)" << f.generation
                  << R"(,"pending":)" << f.pending
                  << R"(,"visible":)" << f.visible;
            o << '}';
        }
        o << ']';
    }
};
} // namespace arrayscope
