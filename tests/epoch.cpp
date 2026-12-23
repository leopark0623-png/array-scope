#include "../src/phase_epoch.hpp"
#include "phase_fixture.hpp"

using Action=PhaseEpoch::Action;

template<class F> static void rejects(F f) {
    try { f(); }
    catch (const std::logic_error&) { return; }
    throw std::runtime_error("accepted invalid observation sequence");
}

static void protocol() {
    PhaseEpoch gate;
    PhaseFilter empty;
    rejects([&]{ gate.complete(empty); });
    check(gate.begin(false,true)==Action::observe);
    rejects([&]{ gate.complete(empty); });
    rejects([&]{ gate.begin(); });
    PhaseFilter good;
    run(fixture("414","1"),false,&good);
    gate.complete(good);
    check(gate.begin(true)==Action::pause);
    rejects([&]{ gate.complete(good); });
    check(gate.begin()==Action::bypass);
    check(gate.begin(true,true)==Action::observe);
}

// Each line is an independent stream of (continuity, observe enable,
// synthetic pattern, READY prefix). The gate sees only the first two flags.
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        protocol();
        std::string line;
        while (std::getline(std::cin,line)) {
            PhaseEpoch gate;
            std::istringstream in(line);
            std::string keep,watch,phase,word;
            bool first=true;
            while (in>>keep) {
                check(bool(in>>watch>>phase>>word));
                check((keep=="0" || keep=="1") && (watch=="0" || watch=="1"));
                auto action=gate.begin(keep=="1",watch=="1");
                auto config=fixture(phase,word);
                LivePhase observer;
                bool sample=action==Action::observe;
                int actual=run(config,action==Action::pause,nullptr,sample?&observer:nullptr);
                if (sample) gate.complete(observer.result());
                if (!first) std::cout<<' ';
                first=false;
                std::cout<<(sample?'O':action==Action::pause?'P':'B')<<' '
                         <<(sample?observer.result().finish(true):0)<<' '
                         <<run(config,false)<<' '<<actual;
            }
            check(!first);
            std::cout<<'\n';
        }
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
