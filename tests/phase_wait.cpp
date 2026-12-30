// Batch probe for the signed 3x3 double-cancellation fixture.
#include "retry_pair.hpp"
#include <iostream>
#include <sstream>
using namespace arrayscope;

struct Timeline final : RetryObserver {
    std::vector<int> grants, replies, waits, masks, conflicts;
    int probe = -1;
    std::vector<int> first;
    void probed(int t) override {
        if (probe!=-1) throw std::logic_error("repeated probe");
        probe = t;
    }
    void offered_at(int t) override {
        if (first.size()==replies.size()) first.push_back(t);
    }
    void conflict(int t) override { conflicts.push_back(t); }
    void learned(int m) override { masks.push_back(m); }
    void issued(int t) override { grants.push_back(t); }
    void accepted(int t) override { replies.push_back(t); }
    void deferred(int t) override { waits.push_back(t); }

    void write(int commit, bool moving, bool inspect) const {
        if (grants.size()!=15 || replies.size()!=15)
            throw std::logic_error("incomplete live timeline");
        std::cout << commit;
        for (int t : grants) std::cout << ' ' << t;
        for (int t : replies) std::cout << ' ' << t;
        for (int m : masks) std::cout << ' ' << m;
        if (moving) {
            std::cout << ' ' << conflicts.size();
            for (int t : conflicts) std::cout << ' ' << t;
        }
        if (inspect) {
            if (first.size()!=15) throw std::logic_error("missing VALID edge");
            std::cout << ' ' << probe;
            for (int t : first) std::cout << ' ' << t;
        }
        for (int t : waits) std::cout << ' ' << t;
        std::cout << '\n';
    }
};

int main(int argc, char** argv) {
    std::string sensor, recovery;
    bool delayed = false;
    bool adaptive = false, guarded = false;
    int probe = 0;
    if (argc!=1) {
        if (argc<3 || argc>5) return 2;
        if (argc==5) {
            std::string which = argv[4];
            if (std::string(argv[3])!="restart") return 2;
            if ((which=="adaptive" || which=="guarded") && std::string(argv[1])=="accept") {
                adaptive = true;
                guarded = which=="guarded";
            }
            else if (which=="0" || which=="1" || which=="2") probe = which[0]-'0';
            else return 2;
        }
        if (argc>=4) {
            recovery = argv[3];
            if ((recovery!="restart" && recovery!="disable") || std::string(argv[1])=="naive") return 2;
        }
        sensor = argv[1];
        std::string lag = argv[2];
        if ((sensor!="accept" && sensor!="valid" && sensor!="naive") ||
            (lag!="0" && lag!="1")) return 2;
        delayed = lag=="1";
    }
    std::string row;
    while (std::getline(std::cin,row)) {
        std::istringstream in(row);
        std::string ready, extra;
        int delay, phase, gate, cut = -1, delta = 0;
        if (!(in >> ready >> delay >> phase >> gate) ||
            (!recovery.empty() && (!(in >> cut >> delta) || cut<=28 || cut>1000000000 ||
                                    (delta!=1 && delta!=-1))) || (in >> extra) ||
            ready.size()>64 || ready.find('1')==std::string::npos ||
            ready.find_first_not_of("01")!=std::string::npos ||
            delay<25 || delay>64 || phase<0 || phase>63 || gate<(sensor.empty() ? -1 : 0) || gate>63) {
            std::cerr << "expected READY, delay 25..64, phase 0..63, gate -1..63 (0..63 for learning), append cut >28 and delta +/-1 for recovery\n";
            return 2;
        }
        Timeline lanes[2];
        auto commits = retry_pair(delay,phase,[&](bool reg) -> Timeline& {
            return lanes[reg];
        },ready,gate,sensor,delayed,cut,(64-delta)%64,recovery,probe,adaptive,guarded);
        for (int i=0;i<2;++i) lanes[i].write(commits[i],!recovery.empty(),argc==5);
    }
    return std::cin.bad() || !std::cout;
}
