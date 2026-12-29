#include "../src/launch_dag.hpp"
#include <iostream>

int main() {
    std::string bits;
    while (std::cin >> bits) {
        try {
            const arrayscope::LaunchDag initial(bits);
            for (int history=0; history<8; ++history) {
                auto dag=initial;
                int t=0;
                char result;
                for (;;) {
                    try { result=dag.action(); }
                    catch (const std::invalid_argument&) { result='!'; }
                    if (result) break;
                    if (t==3) return 1;
                    dag.observe((history & (4>>t)) ? '1' : '0');
                    ++t;
                }
                std::cout << t << result;
            }
            std::cout << '\n';
        } catch (const std::invalid_argument&) {
            std::cout << "invalid\n";
        }
    }
}
