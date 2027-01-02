// Gate-only screening. Replay accepted retries with the real matrix driver.
#include "../src/stream.hpp"
#include <iostream>
#include <random>
using namespace arrayscope;

static int gap(const std::string& mask) {
    int period=int(mask.size()), last=-period, best=period;
    for (int i=0;i<2*period;++i) {
        if (mask[i%period]=='1') {
            best=std::min(best,i-last);
            last=i;
        }
    }
    return best;
}

static int steps(const TailGate& gate) {
    int sum=0;
    for (auto t:gate.trials()) sum+=t.probes+t.events;
    return sum;
}

int main() {
    std::mt19937 gen(324);
    auto draw=[&](int n){ return int(gen()%n); };
    auto mask=[&](int period){
        std::string bits(period,'0');
        const int count=1+draw(1+draw(period));
        for (int j=0;j<count;++j) bits[draw(period)]='1';
        return bits;
    };
    constexpr int arms[]={390,430,487,492,532,566,620,660,723,299};
    int removed=0, retries=0, slower=0, lost=0, advanced=0, byte_plans=0;
    long long full_work=0, pruned_work=0;
    for (int i=0;i<1000000;++i) {
        const int arm=arms[draw(10)];
        const int pause=draw(24), m=1+draw(2), n=1+draw(2), k=1+draw(5);
        const auto r=mask(2+draw(15)), w=mask(2+draw(23)), u=mask(1+draw(32));
        TailGate::Shape a{1+draw(3),1+draw(4),1+draw(3)};
        TailGate::Shape b{1+draw(3),1+draw(3),1+draw(3)};
        const int release=draw(4);
        const int cap=TailGate::matrix_limit(pause,m,k,n,gap(r),gap(w));
        auto run=[&](int mode,bool prune){
            TailGate g(0,cap);
            g.align_suffix(pause,m,k,n,r,w,u,true);
            g.look_ahead(a,b,true);
            // One probe after an identical warm-up context.
            g.prepare_window(512,16,57,2,8,1,"1000",arm,release+1,5,0,mode,prune);
            return g;
        };
        const auto bytes=run(0,false),full=run(2,false),pruned=run(2,true);
        const auto& x=bytes.timing();
        const auto& y=full.timing();
        const auto& z=pruned.timing();
        if (x.target>=0) {
            ++byte_plans;
            lost+=x.target!=y.target;
            slower+=x.ready<y.ready;
        }
        if (z.target>=0 && (z.target!=y.target || z.ready!=y.ready))
            throw std::logic_error("pruning changed an accepted prefix");
        if (steps(pruned)>steps(full)) throw std::logic_error("extra work");
        full_work+=steps(full);
        pruned_work+=steps(pruned);
        removed+=full.trials().size()>pruned.trials().size();
        if (y.target<0 || full.trials().size()<2) continue;
        ++retries;
        advanced+=z.target>=0;
        std::cout << i << ' ' << arm << ' ' << pause << ' ' << m << ' ' << k << ' ' << n
                  << ' ' << r << ' ' << w << ' ' << u << ' ' << a.m << ' ' << a.k << ' ' << a.n
                  << ' ' << b.m << ' ' << b.k << ' ' << b.n << ' ' << release
                  << ' ' << y.target << ' ' << y.ready << ' ' << z.target << '\n';
    }
    std::cout << "total " << byte_plans << ' ' << lost << ' ' << slower << ' ' << retries
              << ' ' << advanced << ' ' << removed << ' ' << full_work << ' ' << pruned_work << '\n';
}
