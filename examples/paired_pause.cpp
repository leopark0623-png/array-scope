#include "../src/paired_pause.hpp"
#include <iostream>
#include <sstream>
#include <string>

using Controller = arrayscope::PairedPause;
using Input = Controller::Input;

int main(int argc, char **argv) try {
    if (argc == 2 && std::string(argv[1]) == "--decode") {
        int code;
        while (std::cin >> std::ws && !std::cin.eof()) {
            if (!(std::cin >> code)) return 2;
            auto [a,b,c] = Controller::decode(code);
            std::cout << +a << ' ' << +b << ' ' << +c << '\n';
        }
        return 0;
    }
    const bool compare = argc == 2 && std::string(argv[1]) == "--compare";
    if (!compare && argc != 1) return 2;
    const std::array<Input,3> original{Input::first, Input::second, Input::both};
    const std::array<Input,3> transfer{Input::both, Input::compact, Input::guarded};
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream request(line);
        int t, u;
        std::string extra;
        if (!(request >> t >> u) || request >> extra) return 2;
        for (auto input : (compare ? transfer : original)) {
            Controller controller(input,t,u);
            for (int job = 3; job <= 64; ++job) {
                int gap = controller.commit();
                if (gap == 2) std::cout << job << ' ';
                else if (gap) return 1;
            }
        }
        std::cout << '\n';
    }
    return 0;
} catch (const std::exception &err) {
    std::cerr << err.what() << '\n';
    return 2;
}
