// Read an append-only installation log. The memory return port cannot stall.
#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Word = std::uint32_t;
struct Row { int edge; Word data; };
struct Request { int seq=-1, due=0; bool killed=false; };
struct Slot { int seq=-1; Word data=0; };

int number(std::istringstream& input, int lo, int hi) {
    int x;
    if (!(input>>x) || x<lo || x>hi) throw std::invalid_argument("invalid number");
    return x;
}

void simulate(const std::string& line) {
    std::istringstream input(line);
    const int depth=number(input,1,32);
    std::string mode,ready;
    input>>mode>>ready;
    if ((mode!="reserve" && mode!="serial" && mode!="blind") ||
        ready.size()>64 || ready.find('1')==std::string::npos ||
        ready.find_first_not_of("01")!=std::string::npos)
        throw std::invalid_argument("invalid policy or ready pattern");
    std::vector<int> resets(number(input,0,64));
    int previous=-1;
    for (int& x:resets) {
        x=number(input,previous+1,65535);
        previous=x;
    }
    const int n=number(input,1,256);
    std::vector<Row> log(n);
    std::vector<int> delay(n), retry(n);
    int frontier=0;
    previous=-1;
    for (int i=0;i<n;++i) {
        const int edge=number(input,previous+1,65535);
        previous=edge;
        const Word m=number(input,1,16), k=number(input,1,4096);
        const Word cols=number(input,1,16), d=number(input,1,128);
        if (d>k) throw std::invalid_argument("pass exceeds K");
        delay[i]=number(input,1,256);
        retry[i]=number(input,1,256);
        log[i]={edge,m | (k<<5) | (cols<<18) | (d<<23) | (Word(i==n-1)<<31)};
    }
    std::string extra;
    if (input>>extra) throw std::invalid_argument("trailing data");

    std::array<Request,2> tags{};
    std::vector<Slot> slots(depth);
    int sent=0,next=0,buffered=0;
    std::size_t cursor=0;
    std::cout << '[';
    for (int t=0;sent<n || tags[0].seq>=0 || tags[1].seq>=0;++t) {
        const bool reset=cursor<resets.size() && resets[cursor]==t;
        int grant=-1,reply=-1;
        for (int j=0;j<2;++j) {
            if (tags[j].seq<0) {
                if (grant<0) grant=j;
            } else if (tags[j].due<=t && (reply<0 || tags[j].due<tags[reply].due))
                reply=j;
        }
        const bool idle=tags[0].seq<0 && tags[1].seq<0;
        if (reset) {
            ++cursor;
            for (auto& tag:tags) if (tag.seq>=0) tag.killed=true;
            for (auto& s:slots) s=Slot{};
            next=sent;
            buffered=0;
        }
        // Sample the registered head before consuming this edge's reply.
        int offer=-1;
        Word word=0;
        for (auto& slot:slots) if (slot.seq==sent) {
            offer=sent;
            word=slot.data;
            if (ready[t%ready.size()]=='1') {
                slot=Slot{};
                ++sent;
                --buffered;
            }
            break;
        }
        int returned=-1,stale=0,overflow=0;
        if (reply>=0) {
            auto& req=tags[reply];
            returned=req.seq;
            stale=req.killed;
            if (!stale) {
                if (buffered==depth) overflow=1;
                else {
                    for (auto& slot:slots) if (slot.seq<0) {
                        slot={returned,log[returned].data};
                        ++buffered;
                        break;
                    }
                }
            }
            req=Request{};
        }
        // Only the negative control forgets requests that have not returned yet.
        int issue=-1;
        const int claimed=mode=="blind" ? buffered : next-sent;
        if (!reset && !overflow && grant>=0 && claimed<depth &&
            (mode!="serial" || idle) && next<n && log[next].edge<=t) {
            issue=next++;
            const int latency=issue<frontier ? retry[issue] : delay[issue];
            if (issue==frontier) ++frontier;
            tags[grant]={issue,t+latency,false};
        }
        if (overflow && mode!="blind") throw std::logic_error("reservation failed");
        if (t) std::cout << ',';
        std::cout << '[' << reset << ',' << issue << ',' << (issue<0?-1:grant)
                  << ',' << returned << ',' << reply << ',' << stale << ','
                  << offer << ',' << word << ',' << sent << ',' << buffered
                  << ',' << next-sent << ',' << overflow << ']';
        // A younger reply can strand the head even before the missing reply arrives.
        if (overflow) break;
    }
    std::cout << "]\n";
}
}

int main() try {
    std::string line;
    while (std::getline(std::cin,line)) simulate(line);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
