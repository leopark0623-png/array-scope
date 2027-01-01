// Exhaust the product of both production arbiters with held-offer monitors.
// The environment may stall any client on any edge. VALID persists to grant.
#include "../src/stream_pins.hpp"
#include "../src/sink.hpp"
#include <array>
#include <iostream>
#include <set>
#include <vector>

using namespace arrayscope;
using State = std::array<int,5>; // input debt, reader debt, input, reader, store

static void require(bool ok, const char* message) {
    if (!ok) throw std::logic_error(message);
}

// 0 means absent or accepted. Otherwise the state is 1 + eligible losses.
static int track(int old, bool valid, bool eligible, bool accepted, int bound) {
    require(!accepted || eligible,"unqualified grant");
    if (!valid || accepted) return 0;
    int next = std::max(old,1) + int(eligible);
    require(next<=bound+1,"loss bound exceeded");
    return next;
}

int main() {
    Config cfg;
    cfg.output_port = Config::OutputPort::Fair;
    std::vector<State> work{{0,0,0,0,0}};
    std::set<State> seen{work.front()};
    int edges=0, tight=0;
    for (std::size_t j=0; j<work.size(); ++j) {
        const auto [a,b,i,r,c] = work[j];
        require(a==(i==2) && b==(r==2),"protection disagrees with history");
        for (int bits=0; bits<64; ++bits) {
            const bool iv=bits&1, rv=bits&2, cv=bits&4;
            if ((i && !iv) || (r && !rv) || (c && !cv)) continue;
            const bool is=bits&8, rs=bits&16, cs=bits&32;
            const bool in=iv && is, read=rv && rs, write=cv && cs;
            FairBus bus{bool(a)};
            OutputGrant output{bool(b)};
            bool store = bus.grant_write(is,write) && output.grant_store(read);
            bool input = in && !store;
            bool reader = output.read(read,store,cfg);
            bus.advance(in,store);

            // Independent contract from the two clients' loss histories.
            const bool protected_input = in && i==2;
            const bool protected_reader = read && r==2;
            require(store==(write && !protected_input && !protected_reader),
                    "store priority mismatch");
            require(input==(in && !store) && reader==(read && !store),
                    "idle or conflicting port");
            State next{bus.owed,output.reader_owed,
                       track(i,iv,in,input,1),track(r,rv,read,reader,1),
                       track(c,cv,write,store,2)};
            if (write && !store) {
                require(next[0]+next[1]<a+b,"denial did not consume protection");
            }
            if (c==3 && store) ++tight;
            if (seen.insert(next).second) work.push_back(next);
            ++edges;
        }
    }
    require(tight>0,"two losses unreachable");
    std::cout << seen.size() << " states, " << edges << " transitions, "
              << tight << " grants after two eligible denials\n";
}
