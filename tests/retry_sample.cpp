// Two independent runs. The sampler only sees a pulse and the model clock.
#include "retry_pair.hpp"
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
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream input(line);
            int delay,phase,width,mask;
            std::string extra;
            if (!(input >> delay >> phase >> width >> mask) || input >> extra ||
                delay < 25 || delay > 64 || phase < 0 || phase >= 64 ||
                width < 1 || width > 10 || mask < 1 || mask >= (1<<15))
                throw std::invalid_argument("expected delay, phase, width, selection mask");
            RetrySampler direct(mask,width), registered(mask,width);
            retry_pair(delay,phase,[&](bool reg) -> RetrySampler& {
                return reg ? registered : direct;
            });
            std::cout << direct.finish() << registered.finish() << '\n';
        }
        if (!std::cin.eof()) throw std::runtime_error("input failure");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
