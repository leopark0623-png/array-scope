// Enumerate both control bits on each of eight edges. Keep data unique
// even after the same physical ring address has been reused twice.
#include "../src/trace_port.hpp"
#include <iostream>

namespace {
constexpr int count = 6;
constexpr int edges = 8;

trace_port::Word data(int seq) {
    return 0x91420001u + 0x01010101u * unsigned(seq);
}

bool replay(unsigned mask, int ids, const std::string& guard) {
    trace_port::Reader reader(2, 2, "commit", "reserve", ids, guard, -1, -1, true);
    int appended = 0, sent = 0, held = -1;
    bool gap = false;
    for (int t=0; t<edges+128; ++t) {
        const bool reset = t<edges && (mask & (1u << (2*t)));
        const bool ready = t>=edges || (mask & (2u << (2*t)));
        auto r = reader.step(t, reset, ready, appended<count ? data(appended) : 0,
                             1, 5, true);
        auto check = [&](bool ok) {
            if (!ok) throw std::logic_error("clock " + std::to_string(t));
        };
        if (held>=0) check(r[6]==held);
        if (r[6]>=0) {
            check(sent<appended && r[6]==sent && r[7]==data(sent));
            if (ready) ++sent;
        }
        held = ready ? -1 : int(r[6]);
        const bool room = appended<count && appended-sent<2;
        check(r[12]==(room ? appended : -1));
        if (room) ++appended;
        check(r[8]==sent && r[13]==appended && !r[11] && !r[16]);
        check(0<=r[9] && r[9]<=r[10] && r[10]<=2);
        if (reset) check(r[1]==-1);
        // One registered word, no pending read and no head on the reset
        // edge implies that the younger word survived cancellation alone.
        if (reset && r[6]<0 && r[9]==1 && r[10]==1) {
            check(reader.candidate()==sent);
            gap = true;
        }
        if (appended==count && reader.drained()) {
            check(sent==count);
            return gap;
        }
    }
    throw std::logic_error("drain timeout");
}
}

int main() {
    unsigned runs = 0, holes = 0;
    for (const char* guard : {"eager", "head", "spare", "cooldown"}) {
        for (int ids : {2, 3, 4}) {
            for (unsigned mask=0; mask<(1u << (2*edges)); ++mask) {
                try {
                    holes += replay(mask, ids, guard);
                    ++runs;
                } catch (const std::exception& e) {
                    std::cerr << guard << " IDs=" << ids << " mask=" << mask
                              << " " << e.what() << '\n';
                    return 1;
                }
            }
        }
    }
    std::cout << runs << " prefixes, " << holes << " with a retained younger word alone\n";
    return holes ? 0 : 1;
}
