// Replay the same two-tag gate used in split_k.cpp, one row per clock.
#include "tagged_fetch.hpp"
#include <sstream>

int main(int argc, char** argv) try {
    const bool batch=argc==2 && std::string(argv[1])=="--batch";
    if (argc!=1 && !batch) throw std::invalid_argument("usage: receiver [--batch]");
    arrayscope::TagReceiver gate;
    std::string line;
    long long clock=0;
    while (std::getline(std::cin,line)) {
        std::istringstream row(line);
        int t,reset,req,word,send,rsp,take;
        std::string extra;
        if (!(row>>t>>reset>>req>>word>>send>>rsp>>take) || row>>extra ||
            (reset!=0 && reset!=1) || (send!=0 && send!=1) || (take!=0 && take!=1) ||
            (reset && (req!=-1 || word || send || rsp!=-1 || take)))
            throw std::invalid_argument("bad input row");
        if (batch && !t) {
            clock=0;
            gate={};
        }
        if (t!=clock++) throw std::invalid_argument("missing or repeated clock");
        const auto write=gate.edge(reset,req,word,send,rsp,take);
        std::cout<<t<<' '<<gate.occupied()<<' '<<gate.cancelled()<<' '
                 <<gate.upper()<<' '<<write<<'\n';
    }
    if (!clock || !std::cin.eof()) throw std::invalid_argument("incomplete input");
} catch (const std::exception& error) {
    std::cerr<<error.what()<<'\n';
    return 2;
}
