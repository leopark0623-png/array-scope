#include "../src/pulse_phase.hpp"
#include "../src/pulse_port.hpp"
#include <iostream>
#include <string>

using namespace arrayscope;

// Compare offers to a speculative copy of the existing functional model.
// Only a successful transfer can replace the committed reference.
static void run(int period,int phase,int lanes,bool reuse,int clocks) {
    PulsePort port(period,phase,lanes,reuse);
    PulsePhase committed, candidate;
    int expected=0;
    bool fault=false, pending=false;
    for (int t=0; t<clocks; ++t) {
        PulsePort::Inputs x{};
        if (!(std::cin>>x.reset>>x.cancel>>x.valid>>x.start>>x.count>>x.ready))
            throw std::invalid_argument("short trace");
        auto y=port.tick(x);
        if (x.reset || x.cancel) {
            pending=false;
            if (x.reset) committed=PulsePhase{};
        }
        if (x.valid && y.ready) {
            if (pending) throw std::logic_error("duplicate acceptance");
            pending=true;
            candidate=committed;
            PulsePhase::Counts stats{};
            fault=false;
            try {
                expected=candidate.nth(x.start,x.count,period,phase,lanes,reuse,stats,[]{});
            } catch (const std::overflow_error&) {
                fault=true;
                expected=0;
            }
        }
        if (y.valid) {
            if (!pending || fault!=y.overflow || expected!=y.grant)
                throw std::logic_error("offer mismatch at edge "+std::to_string(t));
            if (x.ready) {
                pending=false;
                if (!fault) committed=candidate;
            }
        }
        std::cout<<y.stage<<' '<<y.anchor<<' '<<y.bits_left<<' '<<y.remainder<<' '
                 <<y.ready<<' '<<y.valid<<' '<<y.overflow<<' '<<y.grant<<'\n';
    }
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        int p,f,l,n;
        bool reuse;
        while (std::cin>>std::ws && !std::cin.eof()) {
            if (!(std::cin>>p>>f>>l>>reuse>>n) || n<0)
                throw std::invalid_argument("bad header");
            run(p,f,l,reuse,n);
        }
    } catch (const std::exception& err) {
        std::cerr<<err.what()<<'\n';
        return 1;
    }
}
