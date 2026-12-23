// Offline inverse of the two-copy first-offer contract. No change to the
// running receiver or its sequence reuse timer is made by this tool.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>

using Clock = std::int64_t;

// Times relative to the second original acceptance. The first original
// has already aged by gap clocks when the copy pair is armed.
static Clock lifetime(Clock first_age, Clock second_age, int first_lag,
                      int second_lag, int stalls, int resets) {
    const Clock start = std::max<Clock>(1, first_lag - first_age);
    const Clock follow = std::max(second_lag - second_age, start + stalls + 1);
    // A reset spent on one offer also shifts downstream work, but is
    // charged only once on a path. Maximize each offer age separately.
    return std::max(start + first_age, follow + second_age) + resets;
}

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        int gap, a, b, stalls, resets;
        std::istringstream in(line);
        if (line.find_first_not_of("0123456789 \t\r") != std::string::npos ||
            !(in >> gap >> a >> b >> stalls >> resets) || !(in >> std::ws).eof() ||
            gap < 1 || a < 1 || a > 64 || b < 1 || b > 64 ||
            stalls < 0 || stalls > 64 || resets < 0 || resets > 64) {
            std::cerr << "expected positive gap, lags 1..64, stall and reset bounds 0..64\n";
            return 2;
        }
        const Clock ab = lifetime(gap, 0, a, b, stalls, resets);
        const Clock ba = lifetime(0, gap, b, a, stalls, resets);
        std::cout << ab << ' ' << ba << ' ' << std::min(ab,ba) << '\n';
    }
    return std::cin.bad() || !std::cout ? 1 : 0;
}
