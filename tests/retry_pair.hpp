#pragma once
#include "retry_fixture.hpp"
#include <array>

namespace arrayscope {
// Shared workload for the clean and fault-injected probes.
template<class Observe>
std::array<int,2> retry_pair(int delay, int phase, Observe observe, const std::string& ready = "1",
                             int avoid_phase = -1, const std::string& sensor = "",
                             bool delayed = false, int cut = -1, int shift = 0,
                             const std::string& recovery = "", int probe = 0, bool adaptive = false,
                             bool guarded = false) {
    Problem job{3,3,3,{{12,-8,34},{-128,3,2},{127,0,1}},{{1,0,3},{4,1,2},{0,1,-8}}};
    const Matrix expected{{-20,26,-252},{-116,5,-394},{127,1,373}};
    auto cfg = retry_fixture();
    cfg.response_ready = ready;
    cfg.avoid_phase = avoid_phase;
    cfg.learn_phase = sensor;
    cfg.learn_delay = delayed;
    cfg.latency_cut = cut;
    cfg.latency_shift = shift;
    cfg.phase_recovery = recovery;
    cfg.probe_wait = probe;
    cfg.adaptive_probe = adaptive;
    cfg.guarded_probe = guarded;
    cfg.launch_resets = {14,28};
    cfg.refill_after = "all";
    auto base = cfg;
    base.trace = false;
    const auto plan = schedule(job,base);
    cfg.latency.assign(64,24);
    cfg.latency.at(phase) = delay;
    std::array<int,2> commits{};
    for (bool registered : {false,true}) {
        cfg.register_free = registered;
        Stream engine(job,cfg,plan);
        engine.observe_retry(observe(registered));
        if (engine.run(&job) != expected) throw std::logic_error("wrong output");
        commits[registered] = engine.stats().cycles - 1;
    }
    return commits;
}
} // namespace arrayscope
