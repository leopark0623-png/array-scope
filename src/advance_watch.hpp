#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {
// A single cold tile. Never consult the controller's phase, step, cache,
// mesh contents or flight history. Listen to the enable and bus separately.
class AdvanceWatch {
    const Config& cfg;
    const int a_bytes, b_bytes, c_bytes, advances;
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
        : cfg(c), a_bytes(p.m*p.k), b_bytes(p.k*p.n), c_bytes(4*p.m*p.n),
          advances(p.k+p.m+p.n-2) {
        if (c.check_advance && (p.m>c.size || p.n>c.size || c.stage || c.banks ||
            c.scripted || c.replace || c.retain || c.recycle || c.copy_width ||
            c.deny_read_at>=0 || c.split_words || c.align_reads || c.tags))
            throw std::invalid_argument("advance check needs one cold tile and simple ready masks");
    }

    void observe(bool advance) {
        observed = observed==Idle ? (advance ? Advance : Hold) : Duplicate;
    }

    void tick(int clock, char offer, int start, int bytes, bool accepted) {
        if (first.cycle>=0) return;
        if (!compare("clock",checked,clock)) return;
        const bool reset = clock==cfg.reset_at;
        const bool wave = !reset && panel=='M';
        // Every group of five advances occupies six slots. Slot two is
        // the bubble. The last group ends immediately after its last MAC.
        const Action due = !wave ? Idle : cfg.stalls && elapsed%6==2 ? Hold : Advance;
        if (!compare("action",due,observed)) return;
        observed = Idle;
        const char want = reset || wave ? '-' : panel;
        if (!compare("panel",want,offer)) return;
        if (reset || wave) {
            if (!compare("bytes",0,bytes) || !compare("accepted",0,accepted)) return;
            if (reset) {
                panel = 'A';
                offset = elapsed = issued = 0;
            } else {
                ++elapsed;
                if (due==Advance && ++issued==advances) panel = 'C';
            }
        } else {
            const int length = panel=='A' ? a_bytes : panel=='B' ? b_bytes : c_bytes;
            const auto& mask = panel=='C' ? cfg.write_ready : cfg.read_ready;
            if (!compare("offset",offset,start) ||
                !compare("bytes",std::min(length-offset,cfg.bandwidth),bytes) ||
                !compare("accepted",mask[clock%mask.size()]=='1',accepted)) return;
            if (accepted) {
                offset += bytes;
                if (offset==length) {
                    offset = 0;
                    panel = panel=='A' ? 'B' : panel=='B' ? 'M' : 'D';
                }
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
