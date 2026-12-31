// One stream per line. Expand quiet edges inside the C++ model.
#include "../src/timer_fifo.hpp"
#include <iostream>
#include <sstream>
#include <string>

int main() {
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream in(line);
        int depth;
        if (!(in >> depth)) return 2;
        try {
            arrayscope::TimerFifo fifo(depth);
            std::ostringstream out;
            int clock = 0;
            while (!(in >> std::ws).eof()) {
                int skip,reset,ready,sample,deadline;
                if (!(in >> skip >> reset >> ready >> sample >> deadline)
                    || skip < 0 || skip >= 1000000-clock
                    || reset < 0 || reset > 1 || ready < 0 || ready > 1
                    || deadline < 0 || deadline > 1) return 2;
                for (int n=0; n<skip; ++n) fifo.tick(false,false,-1,false);
                clock += skip;
                auto e = fifo.tick(reset,ready,sample,deadline);
                out << clock++ << ' ' << e.tag << ' ' << e.value << ' ' << e.take
                    << ' ' << e.apply << ' ' << e.stored << ' ' << e.occupancy << '\n';
            }
            if (!clock) return 2;
            std::cout << out.str() << "end\n";
        } catch (const std::invalid_argument &) {
            return 2;
        }
    }
    return std::cin.bad() ? 2 : 0;
}
