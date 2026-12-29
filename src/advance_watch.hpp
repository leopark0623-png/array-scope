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

    void begin_tile() {
        offset = elapsed = issued = 0;
        if (tile==rows*cols) { panel='D'; return; }
        auto [a,b,h,w] = shape(tile);
        // Snapshot both hits before touching either operand.
        a_bytes = present(a) ? 0 : h*k;
        b_bytes = present(b) ? 0 : w*k;
        c_bytes = 4*h*w;
        advances = k+h+w-2;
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
        int expected = 0, actual = 0;
    } first;

    bool compare(const char* field, int expected, int actual) {
        if (expected==actual) return true;
        first = {checked,field,expected,actual};
        return false;
    }

public:
    AdvanceWatch(const Problem& p, const Config& c)
        : cfg(c), m(p.m), k(p.k), n(p.n), rows((m+c.size-1)/c.size),
          cols((n+c.size-1)/c.size) {
        if (c.check_advance==1 && rows*cols>1)
            throw std::invalid_argument("use --check-advance 2 for multiple tiles");
        if (c.check_advance && ((c.stage && c.check_advance<3) || c.banks ||
            c.scripted || c.replace || c.retain || c.recycle || c.copy_width ||
            c.deny_read_at>=0 || c.split_words || c.align_reads || c.tags))
            throw std::invalid_argument("advance check needs simple masks and unbanked reads. Staging requires mode 3");
        if (c.check_advance) begin_tile();
    }

    void observe(bool advance, int id=0) {
        sampled_tile = id;
        observed = observed==Idle ? (advance ? Advance : Hold) : Duplicate;
    }

    void tick(int clock, char offer, int start, int bytes, bool accepted,
              int target=-1, bool early=false) {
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
        const Action due = !wave ? Idle : cfg.stalls && elapsed%6==2 ? Hold : Advance;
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
