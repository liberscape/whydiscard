// 为何切调用 Akochan 的宿主程序（AGPL-3.0-or-later，属于为何切）。
//
// 只调用 Akochan 的 ai.dll 导出的 set_tactics_one 和 ai_review，不改 Akochan 的任何代码。
// Akochan 自带的 system.exe 里有一个连对局服务器的客户端，用到新版 Boost 已删除的接口，编不过，
// 而复盘用不到它，所以另写这个宿主。
//
// 用法：akochan_host.exe <setup_mjai.json>   （工作目录要是 Akochan 的文件夹，它按相对路径读 params/）
// 标准输入每行一个请求：{"pid": 0..3, "events": [从 start_game 开始到要评估的那一刻为止的 mjai 事件]}
// 标准输出每行一个回答：{"ok": ai_review 的结果} 或 {"error": "..."}
// Akochan 内部用 assert 检查，遇到它不认的局面会直接退出；调用方要能重启这个程序。
#include "share/include.hpp"
#include "share/types.hpp"
#include "import.hpp"

#include <iostream>
#include <string>

int main(int argc, char* argv[]) {
    if (argc != 2) {
        std::cerr << "usage: akochan_host.exe <setup_mjai.json>" << std::endl;
        return 2;
    }
    set_tactics_one(load_json_from_file(argv[1]));
    std::ios::sync_with_stdio(false);
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::string err;
        const json11::Json req = json11::Json::parse(line, err);
        json11::Json out;
        if (!err.empty() || !req["events"].is_array() || !req["pid"].is_number()) {
            out = json11::Json::object{{"error", "bad request: " + err}};
        } else {
            const int pid = req["pid"].int_value();
            const Moves record = req["events"].array_items();
            if (pid < 0 || pid > 3 || record.empty() || record[0]["type"].string_value() != "start_game") {
                out = json11::Json::object{{"error", "bad request: pid or events"}};
            } else {
                out = json11::Json::object{{"ok", ai_review(record, pid)}};
            }
        }
        std::cout << out.dump() << "\n" << std::flush;
    }
    return 0;
}
