/* WhyDiscard.exe：安装包里的启动程序。
 *
 * 只做一件事：载入同一文件夹下 python\ 里的 Python 3.13，运行 app 模块，等于
 *     python\python.exe -X utf8 -B -m app <参数>
 * 但没有命令行窗口，任务管理器里显示的也是本软件自己的名字和图标。
 * 由 packaging/build.py 编译。
 */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <stdlib.h>
#include <wchar.h>

typedef int (*py_main_t)(int, wchar_t **);

static wchar_t dir[32768];

/* 三种语言都写上：这时界面还没起来，不知道使用者选的语言 */
static int fail(const wchar_t *what)
{
    static wchar_t text[34000];
    _snwprintf_s(text, _countof(text), _TRUNCATE,
        L"软件的文件不完整，请重新安装。\n"
        L"Some program files are missing. Please reinstall WhyDiscard.\n"
        L"ソフトのファイルが足りません。もう一度インストールしてください。\n\n%s (%lu)", what, GetLastError());
    MessageBoxW(NULL, text, L"为何切 / WhyDiscard / なぜ切る", MB_OK | MB_ICONERROR);
    return 1;
}

static HMODULE load(const wchar_t *name)
{
    static wchar_t path[32768];
    _snwprintf_s(path, _countof(path), _TRUNCATE, L"%s\\python\\%s", dir, name);
    return LoadLibraryExW(path, NULL, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR cmd, int show)
{
    static const wchar_t *const runtime[] = { L"vcruntime140.dll", L"vcruntime140_1.dll", L"msvcp140.dll", L"python3.dll", L"python313.dll" };
    static wchar_t *fixed[] = { NULL, L"-X", L"utf8", L"-B", L"-m", L"app" };
    HMODULE py = NULL;
    py_main_t py_main;
    wchar_t **argv, *cut;
    int i, n = _countof(fixed);

    (void)inst; (void)prev; (void)cmd; (void)show;
    if (!GetModuleFileNameW(NULL, dir, _countof(dir)) || !(cut = wcsrchr(dir, L'\\')))
        return fail(L"GetModuleFileName");
    *cut = 0;

    /* “正在运行”的标记，退出时系统自动收回。安装和卸载程序看到它会提示先关掉软件（installer.iss 的 AppMutex），
       否则软件开着时卸载，正在用的文件删不掉，会留下一大堆 */
    CreateMutexW(NULL, FALSE, L"WhyDiscardRunning");

    /* 先从自带的文件夹载入微软运行库：推理库要 msvcp140.dll，干净的电脑上不一定有。载入过的同名库，后面都会直接用它 */
    for (i = 0; i < (int)_countof(runtime); i++)
        if (!(py = load(runtime[i])))
            return fail(runtime[i]);
    py_main = (py_main_t)GetProcAddress(py, "Py_Main");
    if (!py_main)
        return fail(L"Py_Main");

    argv = calloc(n + __argc, sizeof *argv);
    if (!argv)
        return fail(L"calloc");
    fixed[0] = __wargv[0];
    for (i = 0; i < n; i++)
        argv[i] = fixed[i];
    for (i = 1; i < __argc; i++)
        argv[n++] = __wargv[i];
    return py_main(n, argv);
}
