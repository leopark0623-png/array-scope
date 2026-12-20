// Protocol tests at the consumer boundary, independent of the producer.
#include "../src/sink.hpp"
#include <iostream>
using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::runtime_error("output isolation failed");
}
template<class F> static void rejects(F f) {
    try { f(); }
    catch (const std::logic_error&) { return; }
    throw std::runtime_error("accepted illegal transition");
}

int main() {
    OutputSink sink;
    Tile a{}, b{};
    a.h = a.w = 1;
    b = a;
    b.j = 1;
    check(sink.visible() == -1 && sink.snapshot().empty());
    rejects([&]{ sink.begin(0,1,2,{a}); });
    rejects([&]{ sink.begin(0,1,2,{a,a}); });
    rejects([&]{ sink.begin(0,1,1,{b}); });
    sink.begin(0,1,1,{a});
    sink.accept(0,0,0,{7,0,0,0});
    check(sink.snapshot().empty());
    sink.commit(0);
    const Matrix original{{7}};
    check(sink.snapshot()==original);
    rejects([&]{ sink.commit(0); });

    // Cancel every possible prefix, including a complete pending bank.
    for (int n=0; n<=8; ++n) {
        int g = n+1;
        sink.begin(g,1,2,{b,a});
        for (int i=0;i<n;++i) {
            sink.accept(g,i/4,i%4,{255});
            check(sink.snapshot()==original && sink.visible()==0);
        }
        check(sink.abort(g)==n);
        check(sink.buffered()==0 && sink.snapshot()==original);
        rejects([&]{ sink.begin(g,1,2,{a,b}); });
        rejects([&]{ sink.commit(g); });
    }

    sink.begin(10,1,2,{b,a});
    rejects([&]{ sink.begin(11,1,2,{a,b}); });
    rejects([&]{ sink.accept(9,0,0,{1}); });
    rejects([&]{ sink.accept(10,1,0,{1}); });
    rejects([&]{ sink.accept(10,0,0,{}); });
    rejects([&]{ sink.accept(10,0,0,{1,2,256}); });
    rejects([&]{ sink.abort(9); });
    check(sink.buffered()==0);
    sink.accept(10,0,0,{255,255,255});
    rejects([&]{ sink.accept(10,0,0,{255}); });
    rejects([&]{ sink.accept(10,0,3,{255,0}); });
    rejects([&]{ sink.commit(10); });
    check(sink.buffered()==3);
    sink.accept(10,0,3,{255});
    sink.accept(10,1,0,{0,0,0,128});
    rejects([&]{ sink.commit(9); });
    check(sink.snapshot()==original);
    sink.commit(10);
    check(sink.snapshot()==Matrix{{INT32_MIN,-1}} && sink.visible()==10);
    std::cout << "Verified atomic publication, 9 abort prefixes and invalid transitions\n";
}
