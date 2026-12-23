#include "phase_fixture.hpp"

// Retain the two-bit observation for differential tests only.
struct Capture final : ReturnMonitor {
    LivePhase live;
    std::string beats;
    void edge(int clock, bool reset, ReturnBeat beat) override {
        live.edge(clock,reset,beat);
        beats.push_back("0123"[static_cast<int>(beat)]);
    }
};

template<class F> static void rejects(F f) {
    try { f(); }
    catch (const std::logic_error&) { return; }
    throw std::runtime_error("expected rejected return capture");
}

static void protocol() {
    using B=ReturnBeat;
    LivePhase fresh;
    rejects([&]{ fresh.result(); });
    auto fault=[&](int t, bool reset, B beat) {
        auto copy=fresh;
        rejects([&]{ copy.edge(t,reset,beat); });
        rejects([&]{ copy.result(); });
    };
    fault(0,false,B::idle);
    fault(1,false,B::idle);
    for (int i=0;i<=7;++i) {
        if (i==5) fault(i,false,B::idle);
        fresh.edge(i,i==0 || i==4,i==5 ? B::take0 : B::idle);
    }
    fault(7,false,B::idle);
    fault(8,true,B::idle);
    fault(8,false,B::take0);
    fault(8,false,static_cast<B>(4));
    fresh.edge(8,false,B::held);
    fault(9,false,B::idle);
    fresh.edge(9,false,B::take1);
    fault(10,false,B::take1);

    const auto first=dot(0);
    auto cfg=fixture("414","1");
    const auto route=schedule(first,cfg);
    for (int k=0;k<4;++k) {
        auto bad=cfg;
        if (k==0) bad.tags=2;
        if (k==1) bad.credits=1;
        if (k==2) bad.echo=1;
        if (k==3) bad.wire=false;
        Stream stream(first,bad,route);
        rejects([&]{ stream.listen(fresh); });
    }
    Stream stream(first,cfg,route);
    LivePhase listener;
    stream.listen(listener);
    rejects([&]{ stream.listen(fresh); });
    check(stream.series({dot(1),dot(2)}).at(0).at(0)==-31826);
    check(listener.result().finish(true)==(1u<<20));
    rejects([&]{ stream.listen(fresh); });
    rejects([&]{ listener.edge(stream.stats().cycles,false,B::take1); });
    rejects([&]{ listener.result(); });
}

// Replays complete clock frames. A count error must block publication of
// the decision, even if the fourth apparent transfer came too early.
static void faults(std::string beats) {
    for (int i=0;i<int(beats.size());++i) {
        for (int bit : {1,2}) {
            beats[i]=char('0'+((beats[i]-'0')^bit));
            rejects([&]{
                LivePhase copy;
                for (int t=0;t<int(beats.size());++t)
                    copy.edge(t,t==0 || t==4,static_cast<ReturnBeat>(beats[t]-'0'));
                copy.result();
            });
            beats[i]=char('0'+((beats[i]-'0')^bit));
        }
    }
}

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        check(argc==1 || (argc==2 && std::string_view(argv[1])=="--faults"));
        protocol();
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream input(line);
            std::string phase,word,extra;
            check(bool(input>>phase>>word) && !(input>>extra));
            auto cfg=fixture(phase,word);
            Capture capture;
            int live=run(cfg,false,nullptr,&capture);
            PhaseFilter recorded;
            int traced=run(cfg,false,&recorded);
            cfg.audit_issue=false;
            int bare=run(cfg,false);
            check(live==traced && live==bare && live==int(capture.beats.size()));
            if (argc==2) faults(capture.beats);
            auto mask=capture.live.result().finish(true);
            check(mask==recorded.finish(true));
            std::cout<<live<<' '<<mask<<' '<<capture.beats<<'\n';
        }
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
