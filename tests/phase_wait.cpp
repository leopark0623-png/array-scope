// Batch probe for the signed 3x3 double-cancellation fixture.
#include "retry_pair.hpp"
#include <iostream>
#include <sstream>
using namespace arrayscope;

struct Timeline final : RetryObserver {
    std::vector<int> grants, replies, waits;
    void issued(int t) override { grants.push_back(t); }
    void accepted(int t) override { replies.push_back(t); }
    void deferred(int t) override { waits.push_back(t); }

    void write(int commit) const {
        if (grants.size()!=15 || replies.size()!=15)
            throw std::logic_error("incomplete live timeline");
        std::cout << commit;
        for (int t : grants) std::cout << ' ' << t;
        for (int t : replies) std::cout << ' ' << t;
        for (int t : waits) std::cout << ' ' << t;
        std::cout << '\n';
    }
};

int main() {
    std::string row;
    while (std::getline(std::cin,row)) {
        std::istringstream in(row);
        std::string ready, extra;
        int delay, phase, gate;
        if (!(in >> ready >> delay >> phase >> gate) || (in >> extra) ||
            ready.size()>64 || ready.find('1')==std::string::npos ||
            ready.find_first_not_of("01")!=std::string::npos ||
            delay<25 || delay>64 || phase<0 || phase>63 || gate< -1 || gate>63) {
            std::cerr << "expected READY, delay 25..64, phase 0..63, gate -1..63\n";
            return 2;
        }
        Timeline lanes[2];
        auto commits = retry_pair(delay,phase,[&](bool reg) -> Timeline& {
            return lanes[reg];
        },ready,gate);
        for (int i=0;i<2;++i) lanes[i].write(commits[i]);
    }
    return std::cin.bad() || !std::cout;
}
