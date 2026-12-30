// Export the reachable Mealy machine for each request, eight edges per row.
#include "../src/launch_gate.hpp"
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

using Gate = arrayscope::LaunchGate;

static char symbol(const Gate::Edge& e) {
    using P = Gate::Phase;
    if (e.read_sample) {
        if (e.phase==P::read) return 'R';
        if (e.phase==P::sample) return 's';
        if (e.phase==P::decide) return 'd';
    } else {
        if (e.phase==P::reset) return 'X';
        if (e.phase==P::sample) return 'S';
        if (e.phase==P::lookup) return 'W';
        if (e.phase==P::decide) return 'D';
        if (e.phase==P::load) return 'L';
    }
    throw std::logic_error("invalid observation");
}

static void dump(const Gate& gate) {
    std::vector<Gate::State> states{gate.initial()};
    std::map<Gate::State, size_t> index{{states.front(),0}};
    for (size_t i=0; i<states.size(); ++i) {
        for (int pins=0; pins<8; ++pins) {
            auto e = gate.step(states[i],pins&4,pins&2,pins&1);
            auto entry = index.emplace(e.next,states.size());
            if (entry.second) states.push_back(e.next);
            if (i || pins) std::cout << ' ';
            std::cout << symbol(e) << entry.first->second;
        }
    }
    std::cout << '\n';
}

int main() try {
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream in(line);
        int mask,delay,a,b,mode;
        std::string extra;
        if (!(in>>mask>>delay>>a>>b>>mode) || in>>extra || mode<0 || mode>2)
            throw std::invalid_argument("expected mask delay gap1 gap2 mode");
        dump(Gate(mask,delay,a,b,mode!=0,mode==2));
    }
    return std::cin.eof() && std::cout ? 0 : 1;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 2;
}
