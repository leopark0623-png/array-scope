// Two independent runs. The sampler only sees a pulse and the model clock.
#include "retry_fixture.hpp"
#include <iostream>
#include <sstream>

using namespace arrayscope;

class RetrySampler final : public RetryObserver {
    int count = 0;
    const unsigned selected;
    const int width;
    std::string bits;
public:
    RetrySampler(unsigned mask, int n) : selected(mask), width(n) {}

    void accepted(int clock) override {
        if (count == 15) throw std::logic_error("extra acceptance");
        if ((selected >> count) & 1u)
            for (int bit = width-1; bit >= 0; --bit)
                bits += ((clock >> bit) & 1) ? '1' : '0';
        ++count;
    }

    const std::string& finish() const {
        if (count != 15) throw std::logic_error("missing acceptance");
        return bits;
    }
};

int main() {
    try {
        Problem job{3,3,3,{{12,-8,34},{-128,3,2},{127,0,1}},{{1,0,3},{4,1,2},{0,1,-8}}};
        const Matrix expected{{-20,26,-252},{-116,5,-394},{127,1,373}};
        auto cfg = retry_fixture();
        cfg.response_ready = "1";
        cfg.launch_resets = {14,28};
        cfg.refill_after = "all";
        auto base = cfg;
        base.trace = false;
        const auto plan = schedule(job,base);
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream input(line);
            int delay,phase,width,mask;
            std::string extra;
            if (!(input >> delay >> phase >> width >> mask) || input >> extra ||
                delay < 25 || delay > 64 || phase < 0 || phase >= 64 ||
                width < 1 || width > 10 || mask < 1 || mask >= (1<<15))
                throw std::invalid_argument("expected delay, phase, width, selection mask");
            cfg.latency.assign(64,24);
            cfg.latency[phase] = delay;
            std::string paired;
            for (bool registered : {false,true}) {
                cfg.register_free = registered;
                RetrySampler capture(mask,width);
                Stream engine(job,cfg,plan);
                engine.observe_retry(capture);
                if (engine.run(&job) != expected) throw std::logic_error("wrong output");
                paired += capture.finish();
            }
            std::cout << paired << '\n';
        }
        if (!std::cin.eof()) throw std::runtime_error("input failure");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
