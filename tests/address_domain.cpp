// Compiled by variant(domain=True) with a redirected temporary sink.
#include "stream.hpp"
#include <iostream>

int main() {
    using namespace arrayscope;
    const Problem p{4,1,4,{{1},{2},{-1},{1}},{{4,5,6,7}}};
    Config cfg;
    cfg.resume = cfg.stalls = true;
    cfg.order = "snake";
    cfg.size = 2;
    cfg.bandwidth = 8;
    cfg.write_ready = "001";
    const auto plan = schedule(p,cfg);
    for (int a=0; a<64; ++a) {
        for (int b=a+1; b<64; ++b) {
            first_slot = a;
            second_slot = b;
            for (int mode=1; mode<=3; ++mode) {
                cfg.watch_address = mode;
                Stream stream(p,cfg,plan);
                auto result = stream.run(nullptr);
                stream.report(std::cout);
                std::cout << ",\"image\":[";
                bool comma = false;
                for (const auto& row : result) {
                    for (int word : row) {
                        if (comma) std::cout << ',';
                        std::cout << word;
                        comma = true;
                    }
                }
                std::cout << "]}\n";
            }
        }
    }
}
