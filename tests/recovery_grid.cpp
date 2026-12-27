// Exercise the production reader without launching a process per reset pair.
// Inputs are the enabled-edge installation stream from the split-K baseline.
#include "../src/trace_port.hpp"
#include <array>
#include <iostream>
#include <stdexcept>

using trace_port::Word;

struct Service {
    std::string request="101", response="0011";
    int phase=1;
    bool events=true;
    int pause=-1, duration=1, second=-1, repeat=0;
    trace_port::PeerConfig peer{};
};

struct PeerPeak {
    int end=0, first=-1, second=-1;
};

// Check round robin at open slots only. An unserved client must
// remain valid and win the next opening on that channel.
static void monitor(bool open, bool trace, bool peer, bool trace_win, bool peer_win, int& owed) {
    if ((owed==1 && !trace) || (owed==2 && !peer))
        throw std::logic_error("dropped demand");
    if (!open) {
        if (trace_win || peer_win) throw std::logic_error("closed port");
        return;
    }
    if ((trace_win && !trace) || (peer_win && !peer) ||
        int(trace_win)+int(peer_win)!=int(trace || peer) ||
        (owed==1 && !trace_win) || (owed==2 && !peer_win))
        throw std::logic_error("unfair grant");
    owed=trace && !trace_win ? 1 : peer && !peer_win ? 2 : 0;
}

static int replay(const std::array<Word,8>& words, int ids, int keep, int a, int b,
                  const Service& svc={}, PeerPeak* peak=nullptr) {
    trace_port::Reader port(6,2,"commit","reserve",ids,"eager",-1,-1,keep==2,svc.request,svc.response,svc.peer);
    int local=0, sent=0, publish=0;
    int req_owed=0, ret_owed=0, peer_sent=0, accepted=0, granted=0;
    int blocked=0, released=0;
    for (int t=0; t<1000; ++t) {
        int i=port.appended();
        const bool offer=i<8 && local==5+7*i;
        // Hold ready low for the selected word until its first offer.
        // Earlier idle edges have no observable transfer.
        const int wait=accepted==svc.pause ? svc.duration :
                       accepted==svc.second ? svc.repeat : 0;
        const bool ready=blocked==wait;
        auto row=port.step(t,t==a || t==b,t%5==svc.phase,offer ? words.at(i) : 0,12,32,keep>0,ready);
        if (peak) {
            const auto& ch=port.service();
            const auto& p=port.peer_sample();
            monitor(svc.request[t%3]=='1',ch[3]>0,p[0]>=0,ch[2],p[1],req_owed);
            monitor(svc.response[t%4]=='1',ch[4]>0,p[2]>=0,row[3]>=0,p[3],ret_owed);
            if (p[3]) {
                if (p[2]!=peer_sent) throw std::logic_error("peer order");
                ++peer_sent;
            }
            const auto& sink=port.peer_sink();
            if (p[1] && (granted-released>=svc.peer.depth || p[0]!=granted))
                throw std::logic_error("premature slot reuse");
            granted+=p[1];
            if (accepted<peer_sent) {
                const auto data=0xa5000000u | (unsigned(accepted)<<8) | unsigned(255-accepted);
                if (sink[0]!=accepted || sink[1]!=data || sink[2]!=ready)
                    throw std::logic_error("unstable sink");
                if (!ready) ++blocked;
                else {
                    blocked=0;
                    if (++accepted==svc.peer.count && t+1>peak->end) *peak={t+1,a,b};
                }
            } else if (sink[0]!=-1 || sink[2]) {
                throw std::logic_error("unexpected sink offer");
            }
            if (released<peer_sent && released<accepted+int(svc.peer.output_buffer))
                ++released;
        }
        if (row[11] || row[16]) throw std::logic_error("overflow or live alias");
        if (row[8]>sent) {
            if (sent>=8 || row[6]!=sent || row[7]!=words.at(sent))
                throw std::logic_error("delivery order or data");
            ++sent;
            if (svc.events) std::cout<<"D "<<t<<' ';
        }
        if (svc.events) {
            if (row[3]>=0)
                std::cout<<"R "<<t<<' '<<row[3]<<' '<<row[4]<<' '<<row[5]<<' ';
            if (row[12]>=0) std::cout<<"W "<<t<<' ';
            if (row[1]>=0) std::cout<<"I "<<t<<' '<<row[1]<<' '<<row[2]<<' ';
            if (port.service()[2]) std::cout<<"G "<<t<<' ';
        }
        if (local<92 && (!offer || row[12]>=0)) {
            ++local;
            if (local==92) publish=t+1;
        }
        if (publish && port.drained()) {
            if (req_owed || ret_owed || accepted!=svc.peer.count)
                throw std::logic_error("unfinished traffic");
            if (sent!=8) throw std::logic_error("incomplete delivery");
            if (svc.events) std::cout<<publish<<' '<<t+1<<'\n';
            return t+1;
        }
    }
    throw std::logic_error("reader did not drain");
}

// Enumerate only reset edges that can change the current execution.
// Emit joint clocks in prefix order, including the no-reset root.
static void window(const std::array<Word,8>& words, int ids, int keep, const Service& svc) {
    PeerPeak peak;
    auto run=[&](int a,int b) {
        return replay(words,ids,keep,a,b,svc,svc.peer.count ? &peak : nullptr);
    };
    const int base=run(-1,-1);
    std::cout<<base;
    for (int a=0; a<base; ++a) {
        const int first=run(a,-1);
        std::cout<<' '<<first;
        for (int b=a+1; b<first; ++b)
            std::cout<<' '<<run(a,b);
    }
    if (svc.peer.count) std::cout<<" | "<<peak.end<<' '<<peak.first<<' '<<peak.second;
    std::cout<<'\n';
}

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    std::array<Word,8> words{};
    for (auto& word:words) if (!(std::cin>>word) || !word) return 2;
    const bool split=argc==2 && std::string(argv[1])=="--split";
    const bool burst=split || (argc==2 && std::string(argv[1])=="--burst");
    const bool stall=burst || (argc==2 && std::string(argv[1])=="--stall");
    const bool jitter=stall || (argc==2 && std::string(argv[1])=="--jitter");
    const bool paired=jitter || (argc==2 && std::string(argv[1])=="--paired");
    const bool shared=paired || (argc==2 && std::string(argv[1])=="--shared");
    if (shared || (argc==2 && std::string(argv[1])=="--windows")) {
        int ids,keep;
        Service svc;
        svc.events=false;
        const auto valid=[](const std::string& mask,int size) {
            return int(mask.size())==size && mask.find_first_not_of("01")==std::string::npos
                && std::count(mask.begin(),mask.end(),'1')==2;
        };
        int count=0;
        while ((std::cin>>std::ws).peek()!=std::char_traits<char>::eof()) {
            if (!(std::cin>>ids>>keep>>svc.request>>svc.response>>svc.phase)
                || ids<2 || ids>3 || keep<1 || keep>2 || svc.phase<0 || svc.phase>4
                || !valid(svc.request,3) || !valid(svc.response,4)) return 2;
            if (shared) {
                if (!(std::cin>>svc.peer.start) || svc.peer.start<0 || svc.peer.start>512)
                    return 2;
                svc.peer.policy="rr";
                svc.peer.count=8;
                svc.peer.latency=5;
                if (paired) {
                    svc.peer.depth=2;
                    svc.peer.ready="1";
                    if (jitter) {
                        std::string latency;
                        if (!(std::cin>>latency) || latency.size()!=8 ||
                            latency.find_first_not_of("56")!=std::string::npos) return 2;
                        svc.peer.delays.clear();
                        for (char c:latency) svc.peer.delays.push_back(c-'0');
                        svc.peer.latency=svc.peer.delays.front();
                        if (stall && (!(std::cin>>svc.pause) || svc.pause< -1 || svc.pause>7))
                            return 2;
                        if (burst) {
                            int output;
                            if (!(std::cin>>svc.duration>>output) || svc.duration<1 ||
                                svc.duration>3 || output<0 || output>1) return 2;
                            svc.peer.output_buffer=output!=0;
                            if (split && (!(std::cin>>svc.second>>svc.repeat) ||
                                svc.pause<0 || svc.second<=svc.pause || svc.second>7 ||
                                svc.repeat<1 || svc.repeat>3-svc.duration)) return 2;
                        }
                    }
                }
            }
            window(words,ids,keep,svc);
            ++count;
        }
        return count && std::cout ? 0 : 2;
    }
    if (argc!=1) return 2;
    std::string extra;
    if (std::cin>>extra) return 2;
    for (int ids=2; ids<=4; ++ids) {
        for (int keep=0; keep<3; ++keep) {
            replay(words,ids,keep,-1,-1);
            for (int a=0; a<92; ++a) replay(words,ids,keep,a,-1);
            for (int a=0; a<92; ++a)
                for (int b=a+1; b<92; ++b) replay(words,ids,keep,a,b);
            for (int a=0; a<92; ++a)
                for (int b=92; b<127; ++b) replay(words,ids,keep,a,b);
        }
    }
    return std::cout ? 0 : 1;
} catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
