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
};

static int replay(const std::array<Word,8>& words, int ids, int keep, int a, int b,
                  const Service& svc={}) {
    trace_port::Reader port(6,2,"commit","reserve",ids,"eager",-1,-1,keep==2,svc.request,svc.response);
    int local=0, sent=0, publish=0;
    for (int t=0; t<1000; ++t) {
        int i=port.appended();
        const bool offer=i<8 && local==5+7*i;
        auto row=port.step(t,t==a || t==b,t%5==svc.phase,offer ? words.at(i) : 0,12,32,keep>0);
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
    const int base=replay(words,ids,keep,-1,-1,svc);
    std::cout<<base;
    for (int a=0; a<base; ++a) {
        const int first=replay(words,ids,keep,a,-1,svc);
        std::cout<<' '<<first;
        for (int b=a+1; b<first; ++b)
            std::cout<<' '<<replay(words,ids,keep,a,b,svc);
    }
    std::cout<<'\n';
}

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    std::array<Word,8> words{};
    for (auto& word:words) if (!(std::cin>>word) || !word) return 2;
    if (argc==2 && std::string(argv[1])=="--windows") {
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
