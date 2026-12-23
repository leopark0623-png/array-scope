#include "../src/wire.hpp"
#include <iostream>
#include <sstream>

// One result per line. Bit 0 permits A first, bit 1 permits B first.
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string line;
    try {
        while (std::getline(std::cin,line)) {
            std::istringstream in(line);
            int gap,h,a,b,s,r;
            if (!(in>>gap>>h>>a>>b>>s>>r) || !(in>>std::ws).eof())
                throw std::invalid_argument("expected six integers");
            std::cout<<arrayscope::guaranteed_orders(gap,h,a,b,s,r)<<'\n';
        }
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        return 2;
    }
}
