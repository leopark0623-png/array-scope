// Produce a bitmap of pauses after jobs 1 through 63 for each observation.
#include "../src/pause_feedback.hpp"
#include <iostream>
#include <sstream>
#include <string>

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        int bound, duration;
        std::istringstream in(line);
        std::string extra;
        if (!(in >> bound >> duration) || in >> extra) return 2;
        try {
            arrayscope::PauseFeedback controller(duration, bound);
            std::uint64_t mask = 0;
            for (int j = 2; j <= 64; ++j) {
                int idle = controller.commit();
                if (idle == 2 && j < 64) mask |= std::uint64_t{1} << (j-1);
                else if (idle != 0) return 3;
            }
            std::cout << mask << '\n';
        } catch (const std::invalid_argument &) {
            return 2;
        }
    }
    return 0;
}
