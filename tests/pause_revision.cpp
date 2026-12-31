#include "../src/pause_revision.hpp"
#include <stdexcept>
#include <vector>

using Controller = arrayscope::PauseRevision;
using Policy = Controller::Policy;

template<class F> void rejects(F f) {
    try { f(); } catch (const std::invalid_argument &) { return; }
    throw std::runtime_error("accepted invalid input");
}

int main() {
    const Policy policy{15,16,16,{5,16,47},{{59,{5,16,22}}}};
    for (auto p : {Policy{15,14,16,{5,16,47},{}},Policy{15,16,0,{5,16,47},{}},
                   Policy{15,16,16,{5,5,47},{}},Policy{15,16,16,{2,16,47},{}},
                   Policy{15,16,16,{5,16,64},{}},Policy{15,16,16,{5,16,47},{{59,{5,17,22}}}},
                   Policy{15,16,16,{5,16,47},{{59,{6,16,22}}}},
                   Policy{15,16,16,{5,16,47},{{4096,{5,16,22}}}}})
        rejects([&] { Controller invalid(p); });
    for (int report : {-1,1,943,944,959,960,65535}) {
        Controller c(policy);
        std::vector<int> gaps;
        for (int j = 3; j <= 64; ++j) {
            if (j == 15) {
                rejects([&] { c.commit(0); });
                rejects([&] { c.commit(65536); });
                rejects([&] { c.commit(-2); });
            } else rejects([&] { c.commit(944); });
            int pause = c.commit(j == 15 ? report : -1);
            if (pause == 2) gaps.push_back(j);
            else if (pause) return 1;
        }
        if (gaps != std::vector<int>{5,16,report/16 == 59 ? 22 : 47}) return 1;
        try { c.commit(); return 1; } catch (const std::logic_error &) {}
    }
}
