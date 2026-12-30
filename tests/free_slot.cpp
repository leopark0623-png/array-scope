// Run the same Stream model in process for every row of a timing sweep.
#include "retry_fixture.hpp"
#include <iostream>

using namespace arrayscope;

int main(int argc, char** argv) {
    const bool fixed = argc == 2 && std::string(argv[1]) == "--fixed";
    if (argc != 1 && !fixed) {
        std::cerr << "usage: free-slot [--fixed]\n";
        return 2;
    }
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        Problem job{1,1,1,{{-128}},{{127}}};
        auto cfg = retry_fixture();
        auto base = cfg;
        base.trace = false;
        const auto plan = schedule(job,base);
        int lag, first, second;
        while (std::cin >> cfg.response_ready) {
            const auto& mask = cfg.response_ready;
            if (!(std::cin >> lag >> first >> second) || mask.size()>64 ||
                mask.find('1')==std::string::npos || mask.find_first_not_of("01")!=std::string::npos ||
                lag<1 || lag>64 || first<1 || first>=second || second>100)
                throw std::invalid_argument("expected READY, lag and two increasing grant clocks");
            if (fixed) {
                cfg.latency.assign(1,lag);
            } else {
                cfg.latency.assign(64,1);
                cfg.latency[first%64] = lag;
            }
            cfg.launch_resets = {first+1,second+1};
            for (auto rule : {"first","all"}) {
                cfg.refill_after = rule;
                for (bool registered : {false,true}) {
                    cfg.register_free = registered;
                    Stream engine(job,cfg,plan);
                    const auto result = engine.run(&job);
                    if (result!=Matrix{{-16256}}) throw std::logic_error("wrong signed result");
                    const auto t = engine.retry_timing();
                    std::cout << t.eligible << ' ' << t.grant << ' ' << t.accepted << ' '
                              << t.commit << ' ' << t.quiet << ' ' << t.peak;
                    for (auto [owner,clock] : t.discarded)
                        std::cout << ' ' << owner << ' ' << clock;
                    std::cout << '\n';
                }
            }
        }
        if (!std::cin.eof()) throw std::runtime_error("input failure");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
