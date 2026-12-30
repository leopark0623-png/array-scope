// Run the same Stream model in process for every row of a timing sweep.
#include "../src/stream.hpp"
#include <iostream>

using namespace arrayscope;

static Config workload() {
    Config c;
    c.trace = c.resume = c.replace = c.panel_resets = c.response_reset = c.trace_retirement = true;
    c.reset_at = 0;
    c.start_mask = 3;
    c.decision_delay = 2;
    c.lookup_gaps[0] = 1;
    c.read_bypass = c.register_read = true;
    c.order = "snake";
    c.response = "elastic";
    c.return_path = "tagged";
    c.bandwidth = c.banks = 4;
    c.size = c.cache = c.copy_width = 2;
    c.check_inputs = 3;
    c.sum_guard = 13;
    c.read_ready = "10";
    c.write_ready = "001";
    c.commit_ready = "01";
    return c;
}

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
        auto cfg = workload();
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
