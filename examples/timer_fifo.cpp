// One stream per line. Expand quiet edges inside the C++ model.
#include "../src/timer_fifo.hpp"
#include "../src/registered_timer.hpp"
#include <iostream>
#include <sstream>
#include <string>
#include <type_traits>

template<class Fifo>
int streams(bool move) {
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream in(line);
        int depth;
        if (!(in >> depth)) return 2;
        try {
            auto fifo = [=]() {
                if constexpr (std::is_same_v<Fifo,arrayscope::TimerFifo>) return Fifo(depth);
                else return Fifo(depth,move);
            }();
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
                    << ' ' << e.apply << ' ' << e.stored << ' ' << e.occupancy;
                if constexpr (std::is_same_v<Fifo,arrayscope::RegisteredTimer>)
                    out << ' ' << e.loaded;
                out << '\n';
            }
            if (!clock) return 2;
            std::cout << out.str() << "end\n";
        } catch (const std::invalid_argument &) {
            return 2;
        }
    }
    return std::cin.bad() ? 2 : 0;
}

int main(int argc,char **argv) {
    if (argc==1) return streams<arrayscope::TimerFifo>(false);
    if (argc!=2) return 2;
    std::string mode=argv[1];
    if (mode!="--move" && mode!="--reserve") return 2;
    return streams<arrayscope::RegisteredTimer>(mode=="--move");
}
