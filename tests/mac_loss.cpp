// Only the temporary build in examples/mac_loss.py injects a fault.
// Every trial runs the ordinary count checks through the next use or retirement.
#include <array>
#include <iostream>
#include <string>
static std::array<bool,256> omit{};
static bool sum_only = false;
#include "mesh_taps.hpp"
#include "mac_events.hpp"
#include "sum_moments.hpp"

using namespace arrayscope;

int read_int(int low,int high) {
    int n;
    if (!(std::cin>>n) || n<low || n>high) throw std::invalid_argument("bad test input");
    return n;
}

struct Monitor {
    Mesh mesh;
    TapActivity planned, fixed;
    MacEvents events;
    explicit Monitor(int p) : mesh(p,true), planned(p,false), fixed(p,true) {}
};

// Run four versions of the same clipped tile, including every held edge.
// A fourth-advance omission changes sums but keeps every event and count.
void cancellation() {
    Problem job{1,4,4,{{1,1,1,1}},{{0,0,0,-1},{0,0,1,0},{0,-2,0,0},{1,0,0,0}}};
    Tile tile{};
    tile.h=1;
    tile.w=4;
    sum_only=true;
    for (int bits : {0,2,9,7,15}) {
        Monitor test(4);
        int step=0;
        for (char control : std::string("R110110111")) {
            if (control=='1') {
                if (step==3)
                    for (int i=0;i<4;++i) omit.at(i)=(bits>>i)&1;
                test.mesh.tick(job,tile,step++,Panels{});
                omit.fill(false);
            }
            const auto m=sum_moments(test.mesh);
            std::cout << bits << ' ' << test.events.sample(test.mesh)
                      << ' ' << m.total << ' ' << m.weighted;
            for (int i=0;i<4;++i) std::cout << ' ' << test.mesh.cells()[i].sum;
            std::cout << '\n';
        }
        Matrix out(1,std::vector<int>(4));
        test.mesh.retire(tile,out,4);
    }
}

int main(int argc,char** argv) try {
    if (argc==2 && std::string(argv[1])=="--cancellation") {
        cancellation();
        return 0;
    }
    const int p=read_int(1,16), h=read_int(1,p), k=read_int(1,128), w=read_int(1,p);
    Problem job{h,k,w,Matrix(h,std::vector<int>(k)),Matrix(k,std::vector<int>(w))};
    for (auto* matrix : {&job.a,&job.b})
        for (auto& row : *matrix) for (auto& x : row) x=read_int(-128,127);
    std::string mask;
    if (!(std::cin>>mask) || mask.size()>512 || mask.find_first_not_of("01")!=std::string::npos ||
        std::count(mask.begin(),mask.end(),'1')!=h+w+k-2)
        throw std::invalid_argument("expected one complete tile");
    const std::vector<Token> empty(2*p);
    Tile tile{};
    tile.h=h;
    tile.w=w;
    const Panels inputs{};
    Matrix out(h,std::vector<int>(w));
    Monitor reference(p);
    std::vector<unsigned> prefix{0};
    int step=0;
    for (int clock=1; clock<=int(mask.size()); ++clock) {
        const bool go = mask[clock-1]=='1';
        const Monitor before = reference;
        if (go) reference.mesh.tick(job,tile,step,inputs);
        const auto& lanes = go ? reference.mesh.boundary() : empty;
        const auto& clean = reference.mesh.cells();
        if (reference.fixed.sample(reference.mesh,tile,lanes)!=go ||
            reference.planned.sample(reference.mesh,tile,lanes)!=go)
            throw std::logic_error("baseline activity");
        prefix.push_back(reference.events.sample(reference.mesh));
        const auto baseline=sum_moments(reference.mesh);
        std::cout << "base " << clock << ' ' << prefix.back() << ' '
                  << baseline.total << ' ' << baseline.weighted << '\n';
        if (!go) continue;

        auto trial = [&](int start,int length,bool arithmetic) {
            Monitor test = before;
            sum_only=arithmetic;
            for (int i=start;i<start+length;++i) omit.at(i)=true;
            test.mesh.tick(job,tile,step,inputs);
            omit.fill(false);
            const auto& ports = test.mesh.boundary();
            const bool planned = test.planned.sample(test.mesh,tile,ports);
            const bool fixed = test.fixed.sample(test.mesh,tile,ports);
            const auto word = test.events.sample(test.mesh);
            std::string changes;
            for (int i=0;i<p*p;++i) {
                const auto& pe=test.mesh.cells()[i];
                const auto& prior=before.mesh.cells()[i];
                const bool selected = i>=start && i<start+length;
                const bool lost = selected && !arithmetic;
                const auto& correct=clean[i];
                if (pe.east.q!=correct.east.q || pe.south.q!=correct.south.q ||
                    pe.east.value!=correct.east.value || pe.south.value!=correct.south.value ||
                    pe.count!=correct.count-int(lost) || pe.sum!=(selected?prior.sum:correct.sum))
                    throw std::logic_error("incorrect injection");
                changes += pe.count!=prior.count?'1':'0';
            }
            const auto snapshot=sum_moments(test.mesh);
            const int sum=test.mesh.cells()[start].sum;
            // Save a complete path through the last edge for the shallow example.
            const bool save = p==3 && h==3 && w==3 && k==1 && start==5 && !arithmetic;
            std::vector<unsigned> recording;
            if (save) {
                recording=prefix;
                recording.back()=word;
            }
            int failure=0, next=step+1;
            std::string guard="none";
            for (int t=clock+1; t<=int(mask.size()); ++t) {
                if (mask[t-1]=='0') {
                    if (save) recording.push_back(test.events.sample(test.mesh));
                    continue;
                }
                try {
                    test.mesh.tick(job,tile,next++,inputs);
                    if (save) recording.push_back(test.events.sample(test.mesh));
                } catch (const std::logic_error& e) {
                    if (std::string(e.what())!="skipped or replayed product") throw;
                    guard="next";
                    failure=t;
                    break;
                }
            }
            if (!failure) {
                try {
                    test.mesh.retire(tile,out,k);
                } catch (const std::logic_error& e) {
                    if (std::string(e.what())!="incomplete output") throw;
                    guard="retire";
                    failure=int(mask.size())+1;
                }
            }
            if (save) {
                std::cout << "trace " << clock;
                for (unsigned x : recording) std::cout << ' ' << x;
                std::cout << '\n';
            }
            if (arithmetic==bool(failure)) throw std::logic_error("unexpected guard outcome");
            std::cout << (arithmetic?"sum":"mac") << ' ' << clock << ' ' << start << ' '
                      << length << ' ' << planned << ' ' << fixed << ' ' << word << ' '
                      << changes << ' ' << sum << ' ' << guard << ' ' << failure << ' '
                      << snapshot.total << ' ' << snapshot.weighted << '\n';
        };
        for (int i=0;i<p*p;++i) if (clean[i].count!=before.mesh.cells()[i].count) {
            trial(i,1,false);
            trial(i,1,true);
        }
        // On the third advance, cells 0..3 are all active in this 2x2 job.
        if (p==2 && h==2 && w==2 && k==3 && step==2)
            for (int n=2;n<=4;++n) trial(0,n,false);
        ++step;
    }
    reference.mesh.retire(tile,out,k);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
