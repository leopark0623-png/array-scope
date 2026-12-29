// Signals outside the well-formed controller's normal output.
#include "input_watch.hpp"
#include <sstream>
using namespace arrayscope;

template<class F> void reject(F test) {
    try { test(); }
    catch (const std::logic_error&) { return; }
    throw std::runtime_error("accepted malformed lane history");
}

int main() {
    Config c;
    c.size=1;
    c.check_inputs=2;
    c.reset_at=5;
    Problem p{1,1,1,{{1}},{{1}}};
    InputWatch w;
    w.begin(c,p,nullptr);
    reject([&]{ w.accept(2,1,0); });
    w.grant(1,0);
    reject([&]{ w.grant(2,0); });
    reject([&]{ w.accept(1,1,0); });
    reject([&]{ w.accept(3,2,0); });
    reject([&]{ auto copy=w; copy.sample(3,{{0,1,1},{0,1,2}}); });
    w.accept(3,1,0);
    reject([&]{ w.accept(4,1,0); });
    w.grant(4,1);
    w.cancel();
    reject([&]{ w.accept(6,4,1); });
    w.grant(7,0);
    w.accept(8,7,0);
    w.grant(8,1);
    w.accept(10,8,1);
    w.sample(10,{{0,1,7},{0,1,8}});
    std::ostringstream report;
    w.report(report,11);
    if (report.str().find("\"bad_lanes\":0")==std::string::npos)
        throw std::runtime_error("reset left stale lanes");
    w.grant(11,0);
    reject([&]{ w.report(report,12); });
}
