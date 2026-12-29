#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {
// Reconstruct tile order and reuse without the controller's phase, step, cache,
// mesh contents or flight history. Listen to the enable and bus separately.
class AdvanceWatch {
    const Config& cfg;
    const int m, k, n, rows, cols;
    int tile = 0, sampled_tile = -1;
    int a_bytes = 0, b_bytes = 0, c_bytes = 0, advances = 0;
    // Each entry is a panel tag and its last logical use. Even stamps
    // name A, odd stamps name B. No timestamps depend on observed stalls.
    struct Entry { int tag, stamp; };
    std::vector<Entry> recent;

    bool present(int tag) const {
        return std::any_of(recent.begin(),recent.end(),
                           [tag](Entry x){ return x.tag==tag; });
    }

    void touch(int tag, int stamp) {
        for (auto& x : recent)
            if (x.tag==tag) { x.stamp=stamp; return; }
        recent.push_back({tag,stamp});
    }

    struct Shape { int a, b, h, w; };
    Shape shape(int visit) const {
        int index = cfg.order=="custom" ? cfg.path.at(visit) : visit;
        int r = index/cols, c = index%cols;
        if (cfg.order=="col") { r=visit%rows; c=visit/rows; }
        if (cfg.order=="snake" && r%2) c=cols-1-c;
        return {2*r,2*c+1,std::min(cfg.size,m-r*cfg.size),std::min(cfg.size,n-c*cfg.size)};
    }

    // The prefix is a count of accepted bytes in the next visit's
    // concatenated missing panels. It survives the current output writes.
    int prefix = 0, next_a = 0, next_b = 0;

    // Rank simultaneous operands by their position within each physical
    // bank queue. A and B have independent ports. Build one tile at a time.
    struct Turn { unsigned lanes; bool advance; };
    std::vector<Turn> turns;
    std::size_t cursor = 0;
    int sent = -1;
    void plan_banks(int h, int w) {
        turns.clear();
        cursor = 0;
        sent = -1;
        for (int d=0; d<advances; ++d) {
            if (cfg.stalls && d%5==2) turns.push_back({0,false});
            const auto start = turns.size();
            turns.push_back({0,false}); // empty tail diagonals still advance
            for (int side=0; side<2; ++side) {
                int depth[16] = {};
                const int skew = side ? cfg.skew_b : cfg.skew_a;
                for (int i=std::max(0,d-k+1); i<std::min(d+1,side ? w : h); ++i) {
                    const int addr = side ? d*w-i*(w-1) : i*(k-1)+d;
                    const int word = addr/cfg.banks;
                    const int bank = (addr%cfg.banks+word*skew)%cfg.banks;
                    const auto slot = start+depth[bank]++;
                    if (slot==turns.size()) turns.push_back({0,false});
                    turns[slot].lanes |= 1u<<(side*cfg.size+i);
                }
            }
            turns.back().advance = true;
        }
    }

    void begin_tile() {
        offset = elapsed = issued = 0;
        if (tile==rows*cols) { panel='D'; return; }
        auto [a,b,h,w] = shape(tile);
        // Snapshot both hits before touching either operand.
        a_bytes = present(a) ? 0 : h*k;
        b_bytes = present(b) ? 0 : w*k;
        c_bytes = 4*h*w;
        advances = k+h+w-2;
        if (cfg.check_advance>=4) plan_banks(h,w);
        touch(a,2*tile);
        touch(b,2*tile+1);
        while (int(recent.size())>cfg.cache)
            recent.erase(std::min_element(recent.begin(),recent.end(),
                         [](Entry x, Entry y){ return x.stamp<y.stamp; }));
        if (prefix<a_bytes) {
            panel='A';
            offset=prefix;
        } else if (prefix<a_bytes+b_bytes) {
            panel='B';
            offset=prefix-a_bytes;
        } else panel='M';
        prefix = next_a = next_b = 0;
        if (cfg.stage && tile+1<rows*cols) {
            const auto next = shape(tile+1);
            next_a = present(next.a) ? 0 : next.h*k;
            next_b = present(next.b) ? 0 : next.w*k;
        }
    }

    struct Offer { char name; int pos, count, owner; bool ahead; };

    bool outstanding = false;
    Offer predict(bool reset, bool final_advance) const {
        const Offer idle{'-',0,0,-1,false};
        if (reset || (cfg.skip_final_prefetch && final_advance && !outstanding))
            return idle;
        if (panel=='M' || panel=='R') {
            // R is the interval after the final advance while a refused
            // read still owns the shared port. It cannot issue a new beat.
            const bool left = prefix<next_a;
            const int pos = left ? prefix : prefix-next_a;
            const int count = std::min(cfg.bandwidth,(left ? next_a : next_b)-pos);
            if (!count || prefix+count>cfg.stage) return idle;
            return {left ? 'A' : 'B',pos,count,tile+1,true};
        }
        const int length = panel=='A' ? a_bytes : panel=='B' ? b_bytes : c_bytes;
        return {panel,offset,std::min(cfg.bandwidth,length-offset),tile,false};
    }

    char panel = 'A';
    int offset = 0, elapsed = 0, issued = 0, checked = 0;
    enum Action { Idle, Hold, Advance, Duplicate };
    Action observed = Idle;
    struct Fault {
        int cycle = -1;
        const char* field = "";
        long long expected = 0, actual = 0;
    } first;

    bool compare(const char* field, long long expected, long long actual) {
        if (expected==actual) return true;
        first = {checked,field,expected,actual};
        return false;
    }

public:
    struct Pins {
        unsigned grant = 0, reply = 0;
        int source = -1;
        bool ready = false;
        bool stale = false;
    };

private:
    // Only an external link can retain a pre-reset packet. Its source clock
    // and physical lane mask must survive a cold restart of the tile plan.
    int old = -1;
    unsigned old_lanes = 0;
    int arrival(int issue) const {
        if (cfg.latency.empty()) return issue+1;
        int period = int(cfg.latency.size());
        int phase = issue%period;
        if (cfg.latency_cut>=0 && cfg.latency_cut<=issue) {
            phase += cfg.latency_shift;
            if (phase>=period) phase -= period;
        }
        if (cfg.latency_cut2>=0 && cfg.latency_cut2<=issue) {
            phase += cfg.latency_shift2;
            if (phase>=period) phase -= period;
        }
        return issue + cfg.latency[phase];
    }

    void arbitrate(Pins& want, bool reset) {
        if (reset) {
            old = sent;
            if (old>=0) old_lanes = turns.at(cursor).lanes;
            return;
        }
        if (old<0 || arrival(old)>checked) return;
        // Rank by scheduled arrival and then by issue time. A held winner
        // keeps its rank, even if a second response becomes eligible.
        if (sent>=0 && arrival(sent)<arrival(old)) return;
        want.stale = true;
        want.reply = old_lanes;
        want.source = old;
        want.ready = cfg.response_ready[checked%cfg.response_ready.size()]=='1';
        if (want.ready) old = -1;
    }

    Action service(Pins& want) {
        const Turn t = turns.at(cursor);
        if (sent>=0) {
            if (want.stale || arrival(sent)>checked) return Hold;
            want.reply = t.lanes;
            want.source = sent;
            const auto& mask = cfg.response_ready;
            want.ready = mask[checked%mask.size()]=='1';
            if (!want.ready) return Hold;
            sent = -1;
            ++cursor;
            // A response can coincide with issue for a different diagonal.
            if (cfg.response=="elastic" && cursor<turns.size() && turns[cursor].lanes) {
                want.grant = turns[cursor].lanes;
                sent = checked;
            }
        } else {
            // Draining frees the slot on the acceptance edge itself.
            if (t.lanes && old>=0 && cfg.return_path=="drain") return Hold;
            want.grant = t.lanes;
            if (t.lanes && !cfg.response.empty()) {
                sent = checked;
                return Hold;
            }
            ++cursor;
        }
        return t.advance ? Advance : Hold;
    }

public:
    AdvanceWatch(const Problem& p, const Config& c)
        : cfg(c), m(p.m), k(p.k), n(p.n), rows((m+c.size-1)/c.size),
          cols((n+c.size-1)/c.size) {
        if (c.check_advance==1 && rows*cols>1)
            throw std::invalid_argument("use --check-advance 2 for multiple tiles");
        if (c.check_advance>=4 && (!c.banks || c.banks>16 || !c.copy_width ||
            c.stage || c.credits!=1 || c.size>16))
            throw std::invalid_argument("bank checks need an unstaged, single-credit configuration");
        if (c.check_advance==4 && !c.return_path.empty())
            throw std::invalid_argument("mode 4 needs local returns");
        if (c.check_advance==5 && (c.response.empty() || c.latency.empty() ||
            (c.return_path!="tagged" && c.return_path!="drain")))
            throw std::invalid_argument("mode 5 needs a registered drain or tagged link");
        if (c.check_advance && ((c.stage && c.check_advance<3) ||
            (c.check_advance<4 && (c.banks || c.copy_width)) ||
            c.scripted || c.replace || c.retain || c.recycle ||
            c.deny_read_at>=0 || c.split_words || c.align_reads || c.tags))
            throw std::invalid_argument("advance check needs simple masks. Use mode 3 for staging or 4/5 for banks");
        if (c.check_advance) begin_tile();
    }

    void observe(bool advance, int id=0) {
        sampled_tile = id;
        observed = observed==Idle ? (advance ? Advance : Hold) : Duplicate;
    }

    void tick(int clock, char offer, int start, int bytes, bool accepted,
              int target=-1, bool early=false) {
        tick(clock,offer,start,bytes,accepted,target,early,Pins{});
    }

    void tick(int clock, char offer, int start, int bytes, bool accepted,
              int target, bool early, Pins pins) {
        if (first.cycle>=0) return;
        if (!compare("clock",checked,clock)) return;
        if (panel=='D') {
            compare("extra_clock",0,1);
            return;
        }
        const bool reset = clock==cfg.reset_at;
        const bool wave = !reset && panel=='M';
        // Every group of five advances occupies six slots. Slot two is
        // the bubble. The last group ends immediately after its last MAC.
        Pins expected;
        if (cfg.check_advance==5) arbitrate(expected,reset);
        const Action due = !wave ? Idle : cfg.check_advance>=4 ? service(expected)
                         : cfg.stalls && elapsed%6==2 ? Hold : Advance;
        // Diagnose ownership before its downstream effect on refill.
        if (cfg.check_advance==5 && !compare("stale",expected.stale,pins.stale)) return;
        if (cfg.check_advance>=4 &&
            (!compare("grant",expected.grant,pins.grant) ||
             !compare("reply",expected.reply,pins.reply) ||
             !compare("source",expected.source,pins.source) ||
             !compare("ready",expected.ready,pins.ready))) return;
        if (!compare("action",due,observed)) return;
        if (cfg.check_advance>=2 && wave && !compare("tile",tile,sampled_tile)) return;
        observed = Idle;
        const Offer want = predict(reset,due==Advance && issued+1==advances);
        if (!compare("panel",want.name,offer)) return;
        if (cfg.check_advance>=2 &&
            (!compare("target",want.owner,target) || !compare("early",want.ahead,early))) return;
        const auto& mask = want.name=='C' ? cfg.write_ready : cfg.read_ready;
        const bool fire = want.count && mask[clock%mask.size()]=='1';
        if (!compare("offset",want.pos,start) || !compare("bytes",want.count,bytes) ||
            !compare("accepted",fire,accepted)) return;

        outstanding = want.ahead && !fire;
        if (reset) {
            recent.clear();
            tile = prefix = 0;
            begin_tile();
        } else if (wave || panel=='R') {
            if (fire) prefix += want.count;
            if (wave) {
                ++elapsed;
                if (due==Advance && ++issued==advances)
                    panel = outstanding ? 'R' : 'C';
            } else if (fire) panel='C';
        } else if (fire) {
            offset += want.count;
            const int length = panel=='A' ? a_bytes : panel=='B' ? b_bytes : c_bytes;
            if (offset==length) {
                offset = 0;
                if (panel=='C') {
                    ++tile;
                    begin_tile();
                } else panel = panel=='A' && b_bytes ? 'B' : 'M';
            }
        }
        ++checked;
    }

    void report(std::ostream& out) const {
        Fault f = first;
        if (f.cycle<0 && panel!='D') f = {checked,"complete",1,0};
        out << R"(,"advance_watch":{"matched":)" << checked << R"(,"first":)";
        if (f.cycle<0) out << "null";
        else out << R"({"cycle":)" << f.cycle << R"(,"field":")" << f.field
                 << R"(","expected":)" << f.expected << R"(,"actual":)" << f.actual << '}';
        out << '}';
    }
};
} // namespace arrayscope
