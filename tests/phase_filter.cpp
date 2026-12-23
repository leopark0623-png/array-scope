#include "phase_fixture.hpp"

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream input(line);
            std::string p,a,q,b,trust,extra;
            check(bool(input>>p>>a>>q>>b>>trust) && !(input>>extra));
            check(trust=="0" || trust=="1");
            PhaseFilter filter;
            int training=run(fixture(p,a),false,&filter);
            auto target=fixture(q,b);
            int base=run(target,false);
            int early=run(target,filter.pause(false,trust=="1"));
            int full=run(target,filter.pause(true,trust=="1"));
            std::cout<<filter.finish(false)<<' '<<filter.finish(true)<<' '
                     <<training<<' '<<base<<' '<<early<<' '<<full<<' '<<PhaseFilter::safe<<'\n';
        }
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
