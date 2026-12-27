#include "phase_admission.hpp"
#include <iostream>
#include <string>

int main(int argc, char** argv) {
    const bool slip = argc == 2 && std::string(argv[1]) == "--slip";
    const bool unknown = argc == 2 && std::string(argv[1]) == "--unknown";
    const bool sampled = argc == 2 && std::string(argv[1]) == "--sample38";
    if (!slip && !unknown && !sampled && argc != 1) return 2;
    int arrival, count = 0;
    std::string ready;
    while ((std::cin >> std::ws).peek() != std::char_traits<char>::eof()) {
        if (!(std::cin >> arrival >> ready) || arrival < 0 || ready.size() != 61 ||
            ready.find_first_not_of("01") != std::string::npos) return 2;
        using trace_port::Timing;
        trace_port::PhaseAdmission controller(sampled ? Timing::UnknownGap149 :
                                              slip ? Timing::GapAt41 : Timing::Periodic);
        trace_port::UnknownSlipAdmission robust;
        int start = -1;
        try {
            for (int t = 0; t <= 60; ++t) {
                const bool launch = unknown ? robust.step(t == arrival)
                                            : controller.step(t == arrival, ready[t] == '1');
                if (!launch) continue;
                if (start != -1 || t < arrival) return 1;
                start = t;
            }
        } catch (const std::logic_error&) {
            return 2;
        }
        if (start < 0) return 2;
        std::cout << start << '\n';
        ++count;
    }
    return count && std::cout ? 0 : 2;
}
