// Fan each live acceptance out to independent passive recording channels.
#include "retry_pair.hpp"
#include "retry_integrity.hpp"
#include <array>
#include <iostream>
#include <sstream>

using namespace arrayscope;

constexpr Code codes[] = {Code::Toggle,Code::Mod4,Code::SquareFree};
using Links = std::array<RetryEvent,3>;

struct Channel {
    int lost, replay, length; // zero-based source offsets
    std::array<Links,7> buffer{};
    RetryIntegrity sink[3]{RetryIntegrity(codes[0]),RetryIntegrity(codes[1]),RetryIntegrity(codes[2])};

    Channel(int a, int b, int n) : lost(a), replay(b), length(n) {}

    void deliver(const Links& events) {
        for (int k=0; k<3; ++k) sink[k].receive(events[k]);
    }

    // Pack three experimental rejection flags above a shared time payload.
    std::uint64_t report() const {
        std::uint64_t result = sink[0].samples();
        for (int k=0; k<3; ++k) {
            if (sink[k].samples()!=sink[0].samples()) throw std::logic_error("different payloads");
            result |= std::uint64_t(sink[k].rejected()) << (30+k);
        }
        return result;
    }

    void transfer(int i, const Links& event) {
        if (i >= lost && i < lost + length) return;
        deliver(event);
        if (i >= replay && i < replay + length) {
            buffer[i-replay] = event;
            if (i+1 == replay+length)
                for (int k=0; k<length; ++k) deliver(buffer[k]);
        }
    }
};

struct Source final : RetryObserver {
    int count = 0;
    std::array<int,15> clocks{}; // reference only
    std::vector<Channel> channels;

    Source() {
        channels.emplace_back(0,0,0);
        for (int n=1; n<=7; ++n)
            for (int a=0; a+n<=15; ++a)
                for (int b=0; b+n<=15; ++b)
                    if (a+n<=b || b+n<=a) channels.emplace_back(a,b,n);
    }

    void accepted(int clock) override {
        if (count == 15) throw std::logic_error("extra source event");
        Links event;
        for (int k=0; k<3; ++k) event[k] = {marker(codes[k],count),unsigned(clock) & 63u};
        for (auto& channel : channels) channel.transfer(count,event);
        clocks[count++] = clock;
    }
};

void check_boundaries() {
    for (Code code : codes) {
        RetryIntegrity sink(code);
        for (unsigned i=0; i<15; ++i) {
            if (!sink.rejected()) throw std::logic_error("accepted incomplete frame");
            sink.receive({marker(code,i),63});
        }
        if (sink.rejected() || sink.samples() != (1u<<30)-1)
            throw std::logic_error("clean wrap");
        for (RetryEvent invalid : {RetryEvent{4,0}, RetryEvent{0,64}}) {
            RetryIntegrity fresh(code);
            fresh.receive(invalid);
            for (unsigned i=1; i<15; ++i) fresh.receive({marker(code,i),0});
            if (!fresh.rejected()) throw std::logic_error("bad field");
        }
        sink.receive({0,0});
        if (!sink.rejected()) throw std::logic_error("accepted extra event");
    }
}

int main() {
    try {
        check_boundaries();
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream in(line);
            int delay,phase;
            std::string extra;
            if (!(in>>delay>>phase) || in>>extra || delay<25 || delay>64 || phase<0 || phase>63)
                throw std::invalid_argument("expected delay 25..64 and phase 0..63");
            Source sources[2];
            retry_pair(delay,phase,[&](bool reg) -> Source& {return sources[reg];});
            if (sources[0].count != 15 || sources[1].count != 15)
                throw std::logic_error("missing source event");
            int label = 0;
            for (int i=0; i<15; ++i)
                if (sources[1].clocks[i] < sources[0].clocks[i]) {
                    label = i+1;
                    break;
                }
            std::cout << label;
            for (const auto& source : sources)
                for (const auto& channel : source.channels)
                    std::cout << ' ' << channel.report();
            std::cout << '\n';
        }
        if (!std::cin.eof()) throw std::runtime_error("input failure");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
