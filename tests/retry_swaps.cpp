// Swap complete tagged observations downstream of the source. The test
// harness buffers frames for replay. Each receiver still runs online.
#include "retry_integrity.hpp"
#include "retry_pair.hpp"
#include <array>
#include <iostream>
#include <sstream>

using namespace arrayscope;

namespace {
constexpr Code policies[] = {Code::SquareFree, Code::AlwaysReady, Code::Joint,
                             Code::Samples, Code::Identity};
using Bundle = std::array<RetryEvent,5>;

struct Source final : RetryObserver {
    unsigned count = 0;
    std::array<Bundle,15> frame{};
    std::array<int,15> clocks{};

    void accepted(int clock) override {
        if (count==frame.size()) throw std::logic_error("source overflow");
        clocks[count] = clock;
        for (unsigned k=0; k<frame[count].size(); ++k)
            frame[count][k] = {marker(policies[k],count),unsigned(clock)&63u};
        ++count;
    }

    // Verification bus only. In a single experiment the receiver exports
    // one sticky error bit above its 30-bit time sample.
    std::uint64_t report() const {
        std::uint64_t errors = 0;
        std::uint32_t payload = 0;
        for (unsigned k=0; k<frame.front().size(); ++k) {
            RetryIntegrity sink(policies[k]);
            for (const auto& event : frame) sink.receive(event[k]);
            if (k && sink.samples()!=payload) throw std::logic_error("payload mismatch");
            payload = sink.samples();
            errors |= std::uint64_t(sink.rejected()) << (30+k);
        }
        return errors | payload;
    }

    void emit() {
        if (count!=frame.size()) throw std::logic_error("source underflow");
        for (int clock : clocks) std::cout << clock << ' ';
        std::cout << report();
        for (unsigned a=0; a<14; ++a)
            for (unsigned b=a+1; b<15; ++b) {
                std::swap(frame[a],frame[b]);
                std::cout << ' ' << report();
                std::swap(frame[a],frame[b]);
            }
    }
};

// Test preservation of the replay guarantee with identical timestamps.
// Detection is data independent, so one frame covers every placement.
void check_replays() {
    for (Code code : policies)
        for (int n=1; n<=7; ++n)
            for (int a=0; a+n<=15; ++a)
                for (int b=0; b+n<=15; ++b) {
                    if (a+n>b && b+n>a) continue;
                    RetryIntegrity sink(code);
                    for (int i=0; i<15; ++i) {
                        if (i>=a && i<a+n) continue;
                        sink.receive({marker(code,i),0});
                        if (i==b+n-1)
                            for (int j=b; j<b+n; ++j) sink.receive({marker(code,j),0});
                    }
                    if (!sink.rejected()) throw std::logic_error("undetected replay");
                }
}
} // namespace

int main() {
    try {
        check_replays();
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream in(line);
            std::string ready,extra;
            int delay,phase;
            if (!(in>>ready>>delay>>phase) || in>>extra || (ready!="1" && ready!="10")
                || delay<25 || delay>64 || phase<0 || phase>63)
                throw std::invalid_argument("expected READY 1 or 10, delay 25..64, phase 0..63");
            Source runs[2];
            retry_pair(delay,phase,[&](bool side)->Source& {return runs[side];},ready);
            runs[0].emit();
            std::cout << ' ';
            runs[1].emit();
            std::cout << '\n';
        }
        if (!std::cin.eof()) throw std::runtime_error("input failure");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
